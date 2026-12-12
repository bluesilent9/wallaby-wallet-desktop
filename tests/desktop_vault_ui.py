"""Run the packaged launcher and Qt viewer against private draft and vault fixtures."""
import copy
import io
import json
import os
import sys
import threading
import tempfile
import time
import traceback
from contextlib import ExitStack
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(os.environ.get('WALLABY_TEST_INSTALLED_ROOT', Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT/'src'))
from test_desktop_vault import Device, INITIAL, CHANGED, RESET, WRONG, USER, SERVER, NAME
from fixture_template_vault_server import Opaque
from fixture_desktop_draft_server import (
    DraftFixture, TEMPLATE_DIAGRAM, SOURCE, DESTINATION, ADDRESS, WEB,
    CATALOGUE_EXPECTED, DUPLICATE, resource
)
from desktop_broker import Broker
from desktop_drafts import PATH as DRAFT_PATH, seal_draft
from desktop_workflow import PATH as WORKFLOW_PATH
from desktop_transaction_preview import PREVIEW_PATH
from test_desktop_workflow import WorkflowTests, A as FLOW_A, B as FLOW_B, ROUTES, BROADCAST
from test_desktop_workflow_proofs import KEYS

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QLabel, QLineEdit, QMainWindow
from PyQt6.QtWebEngineWidgets import QWebEngineView


STATE = '[aria-label="Account password and recovery"]'


def main():
    report_path = Path(sys.argv[1])
    results = {}
    failures = []
    with ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='wallaby-vault-ui-')))
        opaque = Opaque(root, ROOT/'wallet')
        stack.callback(opaque.close)
        fixture = DraftFixture(opaque, INITIAL)
        stack.callback(fixture.close)
        context = SimpleNamespace(opaque=opaque, addCleanup=stack.callback)
        seed = Device(context)
        viewer = Device(context)
        viewer.owner.configure = lambda data: None
        viewer.owner.lock = __import__('threading').RLock()
        viewer.owner.state = lambda: {'pending': [], 'sidebar_counts': {}}
        local_rows = [{'id': 'd'*32, 'name': 'Local payday fixture', 'revision': 1,
                       'updated_utc': '2026-12-03T00:00:00+00:00'}]
        credentials = None
        forward={'color':'green'}
        draft_route='/desktop/api/transaction-draft'
        draft_broker=Broker()

        def credential(_state, action, data):
            nonlocal credentials
            if action == 'forget':
                credentials = None
                return {'forgotten': True}
            if action == 'status':
                return {'user_id': USER if credentials else None}
            if action == 'save':
                credentials = {'password': data['password']}
                return {'saved': True}
            assert action == 'read'
            return credentials or {'password': None}

        def broker(action, data=None):
            if action == 'health':
                from desktop_broker import VERSION
                return {'version': VERSION}
            if action == 'settings':
                return {'config': {'hostname': 'fixture.invalid', 'enabled': {'dashboard': True}},
                        'status': {'dashboard': dict(forward)}, 'core_enabled': False,
                        'server_enabled': True, 'core_service': {'active': False, 'state': 'inactive'}}
            if action == 'templates.list':
                return {'templates': local_rows}
            if action == 'session.shutdown-progress':
                return {}
            if action == 'session.finalize-shutdown':
                return {'closed': True}
            if action == 'session.shutdown':
                assert draft_broker.dispatch('draft.read',{'scope':SERVER+'/'+USER})['draft'] is None
                results['normal_shutdown_discards_unsaved_edits']=True
                return {'closed':True}
            if action.startswith(('draft.','workflow.','mempool.')):
                return draft_broker.dispatch(action,data)
            if action in ('report.read', 'session.open'):
                return None
            raise AssertionError(action)

        fixture_server = fixture.server.server_port
        stack.enter_context(patch('desktop_http.DASHBOARD_PORT', fixture_server))
        def fixture_tunnel():
            if forward.get('code')=='fixture_link_lost':
                raise ValueError('Isolated Wallet Server forward is unreachable.')
        stack.enter_context(patch('desktop_http.require_tunnel',side_effect=fixture_tunnel))
        stack.enter_context(patch('desktop_http.broker', side_effect=broker))
        stack.enter_context(patch('desktop_broker.data_root', return_value=root/'desktop-data'))
        stack.enter_context(patch('desktop_fx.quote', return_value={'aud':'100000','utc':'2026-12-03T00:00:00Z'}))
        stack.enter_context(patch('desktop_http.DesktopState.credentials', new=credential))
        stack.enter_context(patch('configuration.Config', return_value=SimpleNamespace(values={'enabled': {'dashboard': True}})))
        stack.enter_context(patch('protected_viewer.enforce'))
        stack.enter_context(patch('protected_viewer.root', return_value=root))
        stack.enter_context(patch('worker_upgrade.inspect_request', return_value=False))
        stack.enter_context(patch.dict(os.environ))
        assert seed.login(INITIAL)['mode']=='empty'
        template = seed.save(diagram=TEMPLATE_DIAGRAM)
        original = fixture.snapshot['envelope']['data']
        previous_draft={'draftId':'older-desktop-checkpoint',**TEMPLATE_DIAGRAM,
                        'template':{k:template[k] for k in ('id','name','revision')}}
        fixture.drafts[USER]={'revision':1,'draft':seal_draft(
            SERVER+'/'+USER,'server',1,previous_draft,seed.state.vault.draft_master())}
        checkpoint=copy.deepcopy(fixture.drafts[USER])

        real_exec = QApplication.exec

        def fail(error):
            failures.append(str(error))
            print(f'{error}; phases reached: {list(results)}',flush=True)
            QApplication.exit(1)

        def safe(callback):
            def run(*args):
                try:
                    callback(*args)
                except Exception:
                    fail(traceback.format_exc())
            return run

        def drive():
            window = next(w for w in QApplication.topLevelWidgets() if isinstance(w, QMainWindow))
            assert window.isMaximized() and not window.isFullScreen()
            results["main_window_maximised_without_fullscreen"]=True
            view = window.findChild(QWebEngineView)
            page = view.page()

            def js(code, done=None):
                page.runJavaScript(code, safe(done) if done else lambda _: None)

            def wait_js(expression, done, title):
                deadline = time.monotonic()+16
                def poll():
                    js(expression, examine)
                def examine(value):
                    if value:
                        done(value)
                    elif time.monotonic()<deadline:
                        QTimer.singleShot(100, safe(poll))
                    else:
                        raise AssertionError('Timed out waiting for '+title)
                poll()

            def go_admin():
                js("location.hash='/admin';setTimeout(()=>[...document.querySelectorAll('dialog[open] button')].find(b=>b.textContent==='Discard and leave')?.click(),150)")

            def login(password,on_done):
                def fill(_):
                    js("(()=>{const f=document.querySelector('dialog.password-dialog form');f.querySelector('input').value="+json.dumps(password)+";f.requestSubmit();})()")
                    wait_js("document.querySelector('#current-profile')?.textContent.includes('Fixture User')", on_done, 'authenticated profile')
                def open_login(_):
                    js("Array.from(document.querySelectorAll('#main button')).find(b=>b.textContent==='Log in').click()")
                    wait_js("!!document.querySelector('dialog.password-dialog input')", fill, 'login dialog')
                wait_js("!!Array.from(document.querySelectorAll('#main button')).find(b=>b.textContent==='Log in')", open_login, 'account chooser')

            def status(text, on_done):
                expression = "document.querySelector("+json.dumps(STATE)+")?.textContent.includes("+json.dumps(text)+")"
                wait_js(expression,on_done,text)

            def password_button_ready(done):
                wait_js("[...document.querySelectorAll('.profile-chooser .family-actions button')].some(b=>b.textContent==='Change password'&&!b.hidden) "
                        "&& !document.querySelector('#main').textContent.includes('Changing your password preserves')",
                        done,'password action beside the current account switcher')

            def auth_ready(_):
                js("location.hash='/builder'")
                wait_js("document.querySelector('#builder-template-stage-label')?.textContent==='Stage 1 of 3' "
                        "&& !!document.querySelector('.template-list .template-row') && !document.querySelector('#builder-plan') && !!document.querySelector('#desktop-pending-transactions')", load_draft, 'Desktop template list')

            def load_draft(_):
                assert fixture.web==WEB and fixture.drafts[USER]==checkpoint
                js("Array.from(document.querySelectorAll('.template-row')).find(row=>row.textContent.includes("+json.dumps(NAME)+")).querySelector('button').click()")
                wait_js("!!document.querySelector('#builder-wallet option[value]')", inspect_catalogue, 'Desktop wallet picker')

            def inspect_catalogue(_):
                wait_js("document.querySelector('#builder-stage-one-label')?.textContent==='Stage 2 of 3' "
                        "&& !document.querySelector('.template-list,#builder-template-stage-label,.desktop-workflow-details') && !!document.querySelector('#desktop-pending-transactions') "
                        "&& !/Save Desktop draft|Resume saved Desktop draft|Payment details and fee limits/.test(document.querySelector('#main').textContent)",
                        inspect_stage_two,'stage two replaces the template chooser and has no draft or payment options')

            def inspect_stage_two(_):
                results['chooser_replaced_by_stage_two_without_checkpoint_or_payment_section']=True
                js("""JSON.stringify([...document.querySelectorAll('#builder-wallet option')].map(option=>
                   [option.getAttribute('value'),option.textContent,option.disabled]))""", catalogue_options)

            def catalogue_options(value):
                options=json.loads(value)
                assert all(list(option) in options for option in CATALOGUE_EXPECTED),options
                assert not any(row[0]==resource('descriptor',DUPLICATE) for row in options)
                assert any(row[0] is None and 'duplicate routing IDs' in row[1] for row in options)
                results['catalogue_names_and_stable_ids']=True
                results['missing_or_ambiguous_catalogue_labels_disabled']=True
                inspect_draft(None)

            def click_text(text, selector='button'):
                js("Array.from(document.querySelectorAll("+json.dumps(selector)+")).find(b=>b.textContent==="+json.dumps(text)+").click()")

            def edit_payment():
                js("document.querySelector('[aria-label^=\"Edit Bitcoin amount\"]').dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:190,clientY:180}))")

            def inspect_draft(_):
                assert fixture.web==WEB and fixture.drafts[USER]==checkpoint
                results['web_payday_never_loaded']=True
                edit_payment()
                wait_js("!!document.querySelector('input[name=amount-aud]')", change_draft_amount, 'private amount editor')

            def change_draft_amount(_):
                js("""(()=>{const a=document.querySelector('input[name=amount-aud]');a.focus();a.value='56.78';
                    a.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('input[name=amount-tail]').focus();})()""")
                wait_js("document.querySelector('input[name=amount-tail]')?.value==='56,780'", check_staged_amount, 'local AUD conversion')

            def check_staged_amount(_):
                js("""JSON.stringify({button:!!document.querySelector('.builder-edge-editor button[type=submit]'),
                    rows:[...document.querySelectorAll('.builder-edge-label')].map(n=>n.textContent)})""", initial_label)

            def initial_label(value):
                before=json.loads(value)
                assert not before['button']
                assert any('234,567' in row for row in before['rows']),before
                assert not any('56,780' in row for row in before['rows']),before
                assert fixture.drafts[USER]==checkpoint
                results['popup_focus_changes_do_not_update_diagram']=True
                js("document.querySelector('#builder-plan h2').click()")
                wait_js("!document.querySelector('.builder-edge-editor') && [...document.querySelectorAll('.builder-edge-label')].some(n=>n.textContent.includes('56,780'))",
                        check_single_update,'outside click commits the entered amount')

            def check_single_update(_):
                assert fixture.drafts[USER]==checkpoint
                results['outside_click_commits_edit']=True
                js("document.querySelector('[data-route=admin]').click()")
                wait_js("document.querySelector('#discard-changes-title')?.textContent==='Discard Changes?' "
                        "&& location.hash==='#/builder'", keep_editing,'dirty diagram blocks navigation')

            def keep_editing(_):
                click_text('Keep editing','dialog[open] button')
                wait_js("!document.querySelector('dialog[open]')&&location.hash==='#/builder'&&"
                        "[...document.querySelectorAll('.builder-edge-label')].some(n=>n.textContent.includes('56,780'))",
                        after_keep_editing,'keep editing retains the dirty diagram')

            def after_keep_editing(_):
                results['dirty_navigation_confirmation_preserves_editor']=True
                edit_payment()
                wait_js("!!document.querySelector('input[name=send-maximum]')", set_maximum, 'maximum checkbox')

            def set_maximum(_):
                js("document.querySelector('input[name=send-maximum]').click()")
                wait_js("[...document.querySelectorAll('.builder-edge-editor p')].some(n=>!n.hidden&&n.textContent.includes('Exact maximum unavailable'))",
                        max_staged,'unavailable exact maximum')

            def max_staged(_):
                wait_js("[...document.querySelectorAll('.builder-edge-label')].some(n=>n.textContent.includes('56,780'))",
                        commit_maximum,'maximum staging leaves diagram intact')

            def commit_maximum(_):
                assert fixture.drafts[USER]==checkpoint
                js("document.querySelector('#builder-plan h2').click()")
                wait_js("!document.querySelector('.builder-edge-editor') && [...document.querySelectorAll('.builder-edge-label')].some(n=>n.textContent==='Maximum')",
                        verify_no_checkpoint,'maximum intent committed without an invented amount')

            def verify_no_checkpoint(_):
                assert fixture.drafts[USER]==checkpoint
                assert not any(path==DRAFT_PATH for path,_ in fixture.wire)
                results['maximum_unavailable_and_staged_until_outside_click']=True
                edit_payment()
                wait_js("!!document.querySelector('input[name=send-maximum]:checked')", unsaved_edit, 'session edit')

            def unsaved_edit(_):
                js("""(()=>{document.querySelector('input[name=send-maximum]').click();
                    const a=document.querySelector('input[name=amount-aud]');a.value='56.78';a.dispatchEvent(new Event('input',{bubbles:true}));
                    document.querySelector('#builder-plan h2').click();})()""")
                wait_js("[...document.querySelectorAll('.builder-edge-label')].some(n=>n.textContent.includes('56,780'))", restart_window,'unsaved session edit')

            def restart_window(_):
                assert fixture.web==WEB and fixture.snapshot['envelope']['data']==original
                assert fixture.drafts[USER]==checkpoint
                assert not any(path.startswith(('/api/builder','/api/transaction')) for path,_ in fixture.wire)
                for path,body in fixture.wire:
                    assert path!=DRAFT_PATH
                    assert not any(item.encode() in body for item in (
                        NAME,template['id'],SOURCE,DESTINATION,ADDRESS,'1234567','56780','56.78','2.45'))
                results['desktop_edit_never_sends_or_saves_draft']=True
                results['prepare_disabled']=True
                new_web=copy.deepcopy(WEB)
                new_web['workspace']['draft']['draftId']='web-edited-while-desktop-closed'
                fixture.web=new_web
                forward.update(color='red',code='port_busy',message='Local SSH forward is busy. Retrying automatically.')
                fresh_window('draft-restart',show_forward_problem,keep_credentials=True,route='connectivity')

            def show_forward_problem():
                wait_js("document.querySelector('[data-connection=server]')?.classList.contains('connection-red')",
                        release_forward,'genuine local forward failure')

            def release_forward(_):
                assert viewer.state.user is None
                before=time.monotonic()
                forward.clear()
                forward['color']='green'
                def authenticated(_):
                    assert time.monotonic()-before<10
                    results['server_only_remembered_login_after_forward_recovery']=True
                    verify_draft_restart()
                wait_js("document.querySelector('#current-profile')?.textContent.includes('Fixture User') && !document.querySelector('dialog.password-dialog')",
                        authenticated,'remembered server-only sign-in once SSH is ready')

            def verify_draft_restart():
                js("location.hash='/builder'")
                wait_js("!!document.querySelector('.template-list .template-row') && !document.querySelector('#builder-plan')",
                        verify_template_load,'main template chooser after relaunch')

            def verify_template_load(_):
                assert fixture.web['workspace']['draft']['draftId']=='web-edited-while-desktop-closed'
                assert fixture.drafts[USER]==checkpoint
                results['relaunch_opens_main_template_chooser']=True
                js("Array.from(document.querySelectorAll('.template-row')).find(row=>row.textContent.includes("+json.dumps(NAME)+")).querySelector('button').click()")
                wait_js("[...document.querySelectorAll('.builder-edge-label')].some(n=>n.textContent.includes('234,567'))",
                        go_to_password_change,'explicit template load restored the original saved amount')

            def go_to_password_change(_):
                assert fixture.drafts[USER]==checkpoint
                assert fixture.snapshot['envelope']['data']==original
                results['relaunch_discards_edits_and_preserves_saved_templates_and_old_checkpoints']=True
                go_admin()
                password_button_ready(change)

            def change(_):
                results['new_desktop_unlocked']=viewer.state.vault.mode=='ready'
                assert NAME in [row['name'] for row in viewer.state.vault.listing()]
                js("Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Change password'&&!b.hidden).click()")
                wait_js("!!document.querySelector('dialog.password-dialog input[autocomplete=new-password]')", wrong_old_password, 'password change dialog')

            def submit_password_change(old):
                js("(()=>{const f=document.querySelector('dialog.password-dialog form');"
                   "f.querySelector('[autocomplete=current-password]').value="+json.dumps(old)+";"
                   "for(const i of f.querySelectorAll('[autocomplete=new-password]'))i.value="+json.dumps(CHANGED)+";"
                   "f.requestSubmit();})()")

            def wrong_old_password(_):
                submit_password_change(WRONG)
                wait_js("document.querySelector('dialog.password-dialog .error-banner')?.textContent.includes('password is incorrect')",
                        fill_change,'wrong current password refused')

            def fill_change(_):
                assert fixture.snapshot['envelope']['data']==original
                results['wrong_current_password_preserves_vault']=True
                submit_password_change(INITIAL)
                wait_js("document.querySelector('#toast')?.textContent.includes('Account password changed')", reset_password, 'atomic password change')

            def reset_password(_):
                assert original==fixture.snapshot['envelope']['data']
                results['normal_password_change']=True
                results['change_did_not_reencrypt']=True
                fixture.reset(RESET)
                fresh_window('reset',reset_login)

            def fresh_window(mode, done, keep_credentials=False, route='admin'):
                viewer.state.user=None
                viewer.state.scope=None
                viewer.state.token=None
                viewer.state.clear_vault()
                if not keep_credentials:credential(None,'forget',None)
                target='/?fixture='+mode+'#/'+route
                js("sessionStorage.clear();location.replace("+json.dumps(target)+")",
                   lambda _:QTimer.singleShot(600,safe(done)))

            def reset_login():
                login(RESET, show_recovery)

            def show_recovery(_):
                go_admin()
                status('An encrypted vault already exists', open_recovery)

            recovery_deadline=0
            def open_recovery(_):
                nonlocal recovery_deadline
                results['reset_locked_existing_vault']=viewer.state.vault.mode=='locked'
                recovery_deadline=time.monotonic()+10
                expression="""(()=>{const a=document.querySelector('a[href="/desktop/recover-templates"]');a.scrollIntoView({block:'center'});const r=a.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2];})()"""
                def click(coords):
                    from PyQt6.QtCore import QPoint,Qt
                    from PyQt6.QtTest import QTest
                    QTest.mouseClick(view.focusProxy() or view,Qt.MouseButton.LeftButton,pos=QPoint(*map(round,coords)))
                    QTimer.singleShot(200,safe(wrong_password))
                js(expression,click)

            def dialog():
                result = next((w for w in QApplication.topLevelWidgets() if isinstance(w,QDialog) and
                               w.isVisible() and w.windowTitle()=='Recover encrypted transaction templates'), None)
                return result

            def input_native(box, password):
                field=box.findChild(QLineEdit)
                assert field.echoMode()==QLineEdit.EchoMode.Password
                field.setText(password)
                box.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()
                assert not field.text()

            def wrong_password():
                box = dialog()
                if box is None:
                    assert time.monotonic()<recovery_deadline, 'Native dialog did not open'
                    QTimer.singleShot(120,safe(wrong_password))
                    return
                input_native(box, WRONG)
                QTimer.singleShot(250,safe(check_wrong))

            def check_wrong():
                box = dialog()
                assert box is not None
                texts=[w.text() for w in box.findChildren(QLabel)]
                if not any('did not unlock' in text for text in texts):
                    assert time.monotonic()<recovery_deadline, ('Native wrong-password state', texts)
                    QTimer.singleShot(120,safe(check_wrong))
                    return
                assert original==fixture.snapshot['envelope']['data'] and viewer.state.vault.mode=='locked'
                results['wrong_previous_password_preserves_vault']=True
                input_native(box, CHANGED)
                password_button_ready(finish)

            def finish(_):
                assert dialog() is None
                assert original==fixture.snapshot['envelope']['data']
                assert NAME in [row['name'] for row in viewer.state.vault.listing()]
                wire=b' '.join(data for _,data in fixture.wire)
                assert all(secret.encode() not in wire for secret in (INITIAL,CHANGED,RESET,WRONG,NAME))
                results['native_recovery']=True
                results['recovery_did_not_reencrypt']=True
                results['remote_requests_contain_no_plaintext_secrets']=True
                fixture.workflow_fixture=WorkflowTests()
                fixture.workflow_fixture.setUp()
                fresh_window('workflow',lambda:login(RESET,workflow_template))

            expected_legacy_cipher=original

            def workflow_template(_):
                nonlocal expected_legacy_cipher
                workflow=fixture.workflow_fixture
                diagram={'nodes':[{'id':id,'x':50+i*160,'y':70+i*45} for i,id in enumerate(
                    (FLOW_A,FLOW_B,DESTINATION,'network-fee'))],
                    'edges':[{'from':FLOW_A,'to':DESTINATION,'amount_sats':'143000','fee_rate':'0'},
                             {'from':FLOW_B,'to':DESTINATION,'amount_sats':'0','fee_rate':'0','max':True},
                             {'from':FLOW_A,'to':'network-fee','amount_sats':'0','fee_rate':workflow.review['fees'][0]['rate']}]}
                viewer.state.vault.save({'name':'Multi-wallet payday fixture','diagram':diagram})
                expected_legacy_cipher=fixture.snapshot['envelope']['data']
                js("location.hash='/builder'")
                wait_js("Array.from(document.querySelectorAll('.template-row')).some(r=>r.textContent.includes('Multi-wallet payday fixture'))",
                        load_workflow,'multi-wallet fixture template')

            def load_workflow(_):
                js("Array.from(document.querySelectorAll('.template-row')).find(r=>r.textContent.includes('Multi-wallet payday fixture')).querySelector('button').click()")
                wait_js("document.querySelector('#builder-next')?.disabled===false",check_initial_preview,'multi-owner Next without local Core')

            def check_initial_preview(_):
                wait_js("document.querySelector('.builder-status')?.textContent.includes('Provisional estimate') "
                        "&& document.querySelector('.builder-status')?.textContent.includes('Change')",
                        open_estimated_payment,'initial private preview for fixed and maximum payments')

            def open_estimated_payment(_):
                js("""document.querySelector('[aria-label^="Edit Bitcoin amount from Payday wallet A"]').dispatchEvent(
                    new MouseEvent('click',{bubbles:true,clientX:190,clientY:180}))""")
                wait_js("document.querySelector('.builder-editor-estimate')?.textContent.includes('172,000 sats available') "
                        "&& document.querySelector('.builder-editor-estimate')?.textContent.includes('Change')",
                        edit_estimated_payment,'popup shows available funds, fee and change before Next')

            def edit_estimated_payment(_):
                js("""(()=>{
                  const i=document.querySelector('input[name=amount-tail]');i.value='999,999';
                  i.dispatchEvent(new Event('input',{bubbles:true}));})()""")
                wait_js("document.querySelector('.builder-editor-estimate')?.textContent.includes('Insufficient funds') "
                        "&& [...document.querySelectorAll('.builder-edge-label')].some(x=>x.textContent.includes('143,000'))",
                        select_estimated_maximum,'fixed amount recomputes but leaves the diagram untouched')

            def select_estimated_maximum(_):
                js("document.querySelector('input[name=send-maximum]').click()")
                wait_js("document.querySelector('.builder-editor-estimate')?.textContent.includes('Maximum ') "
                        "&& document.querySelector('.builder-editor-estimate')?.textContent.includes('Fee ') "
                        "&& [...document.querySelectorAll('.builder-edge-label')].some(x=>x.textContent.includes('143,000'))",
                        discard_estimated_edit,'maximum resolves inside the popup without changing the diagram')

            def discard_estimated_edit(_):
                assert fixture.workflow_fixture.calls==[]
                assert any(path==PREVIEW_PATH for path,_ in fixture.wire)
                assert all(not body for path,body in fixture.wire if path==PREVIEW_PATH)
                assert not any(path.startswith(('/api/builder','/api/transaction')) or
                               b'999999' in body or b'143000' in body or b'Multi-wallet payday fixture' in body
                               for path,body in fixture.wire)
                results['fixed_and_maximum_preview_change_available_funds_and_insufficiency_stay_local']=True
                js("document.querySelector('.builder-edge-editor').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))")
                wait_js("!document.querySelector('.builder-edge-editor')",edit_preview_fee,'discard staged maximum')

            def edit_preview_fee(_):
                js("""document.querySelector('[aria-label^="Edit fee contribution from Payday wallet A"]').dispatchEvent(
                    new MouseEvent('click',{bubbles:true,clientX:220,clientY:190}))""")
                wait_js("!!document.querySelector('input[name=fee-rate]')", set_preview_fee, 'fee contribution editor')

            def set_preview_fee(_):
                js("""(()=>{const input=document.querySelector('input[name=fee-rate]');
                    input.value='25';input.dispatchEvent(new Event('input',{bubbles:true}));})()""")
                wait_js("document.querySelector('.builder-editor-estimate')?.textContent.includes('Fee 8,650 sats') "
                        "&& document.querySelector('.builder-editor-estimate')?.textContent.includes('Change 2,350 sats') "
                        "&& !document.querySelector('.builder-status')?.textContent.includes('Fee 8,650 sats')",
                        discard_preview_fee,'fee estimate and change update inside the popup only')

            def discard_preview_fee(_):
                results['edited_fee_recalculates_preview_without_mutating_diagram']=True
                js("document.querySelector('.builder-edge-editor').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))")
                wait_js("!document.querySelector('.builder-edge-editor')",review_workflow,'discard staged fee before preparing')

            def review_workflow(_):
                assert not viewer.state.core_connected
                assert fixture.workflow_fixture.calls==[]
                wait_js("document.querySelector('.builder-next-actions')?.textContent.includes('Next shares')"
                        " && !document.querySelector('.desktop-workflow-details')",
                        prepare_unsigned_for_cancel,'visible disclosure without the previous payment section')

            def prepare_unsigned_for_cancel(_):
                js("document.querySelector('#builder-next').click()")
                wait_js("!![...document.querySelectorAll('#desktop-workflow-stage button')].find(b=>b.textContent==='Cancel transaction')",
                        pending_stage_three,'unsigned review can be cancelled')

            def status_dot(label, colour):
                palette={'amber':'rgb(211, 151, 44)','green':'rgb(39, 132, 78)','red':'rgb(187, 66, 62)'}
                return """Array.from(document.querySelectorAll('#desktop-pending-transactions .pending-transaction-status')).some(row=>{
                  const dot=row.querySelector('.connection-dot');
                  if(!dot)return false;
                  const bounds=dot.getBoundingClientRect(),text=document.createRange();
                  text.setStart(row.lastChild,0);text.setEnd(row.lastChild,1);
                  return row.textContent.trim()===%s && dot.classList.contains(%s) &&
                    dot.getAttribute('aria-hidden')==='true' && bounds.width>0 && bounds.height>0 &&
                    bounds.right<text.getBoundingClientRect().left && getComputedStyle(dot).backgroundColor===%s;
                })""" % (json.dumps(label),json.dumps(colour),json.dumps(palette[colour]))

            def pending_stage_three(_):
                wait_js("document.querySelector('#desktop-pending-transactions')?.textContent.includes('#1 · Multi-wallet payday fixture') "
                        "&& "+status_dot('Generated','amber'),
                        leave_unsigned,'Stage 3 pending table shows the verified unchanged template label')

            def leave_unsigned(_):
                assert not any(path.endswith('/cancel') for path,_ in fixture.workflow_fixture.calls)
                click_text('Leave review','#desktop-workflow-stage button')
                wait_js("!!document.querySelector('.template-list .template-row') && document.querySelector('#desktop-pending-transactions')?.textContent.includes('#1 · Multi-wallet payday fixture')", reopen_for_conflict, 'leaving a review returns to templates')

            def reopen_for_conflict(_):
                assert fixture.workflow_fixture.remote['state']=='prepared'
                assert not any(path.endswith('/cancel') for path,_ in fixture.workflow_fixture.calls)
                results['leaving_review_keeps_reservation_without_cancelling']=True
                js("Array.from(document.querySelectorAll('.template-row')).find(r=>r.textContent.includes('Multi-wallet payday fixture')).querySelector('button').click()")
                wait_js("document.querySelector('#builder-next')?.disabled===false", reject_conflicting_workflow, 'same template reopens')

            def reject_conflicting_workflow(_):
                fixture.workflow_conflict={'code':'inputs_reserved','error':'Synthetic diagnostic is never rendered'}
                js("document.querySelector('#builder-next').click()")
                wait_js("document.querySelector('#desktop-workflow-stage')?.textContent.includes('already reserves a selected input') "
                        "&& !document.querySelector('#builder-plan,.template-list,dialog[open],.desktop-signing-requirement')",
                        verify_conflict,'typed and actionable Stage 3 refusal')

            def verify_conflict(_):
                fixture.workflow_conflict=None
                results['typed_prepare_conflict_blocks_signing_without_leaving_stage_three']=True
                click_text('Go to Pending Transaction Requests','#desktop-workflow-stage button')
                wait_js("[...document.querySelectorAll('#desktop-pending-transactions button')].some(b=>b.textContent==='Open review')",
                        choose_earlier,'conflict links directly to earlier submitted reviews')

            def choose_earlier(_):
                click_text('Open review','#desktop-pending-transactions button')
                wait_js("[...document.querySelectorAll('#desktop-workflow-stage button')].some(b=>b.textContent==='Cancel transaction')",
                        show_cancel_confirmation,'earlier review reopens through a status read')

            def show_cancel_confirmation(_):
                assert not any(path.endswith('/cancel') for path,_ in fixture.workflow_fixture.calls)
                click_text('Cancel transaction','#desktop-workflow-stage button')
                wait_js("[...document.querySelectorAll('#desktop-workflow-stage button')].some(b=>b.textContent==='Confirm cancellation')",
                        lose_cancel_confirmation,'cancellation requires a separate confirmation')

            def lose_cancel_confirmation(_):
                assert not any(path.endswith('/cancel') for path,_ in fixture.workflow_fixture.calls)
                fixture.lose_cancel_reply=True
                click_text('Confirm cancellation','#desktop-workflow-stage button')
                wait_js("document.querySelector('#desktop-workflow-stage')?.textContent.includes('Cancellation is unconfirmed')",
                        refresh_cancel_status,'uncertain cancellation keeps the original review')

            def refresh_cancel_status(_):
                click_text('Refresh signing status','#desktop-workflow-stage button')
                wait_js("document.querySelector('#desktop-workflow-stage')?.textContent.includes('Wallet Server confirmed cancellation')",
                        finish_cancel_status,'read-only cancellation reconciliation')

            def finish_cancel_status(_):
                assert len([path for path,_ in fixture.workflow_fixture.calls if path.endswith('/cancel')])==1
                results['earlier_review_cancels_with_one_request_and_status_reconciles_lost_reply']=True
                fixture.workflow_fixture=WorkflowTests()
                fixture.workflow_fixture.setUp()
                click_text('Return to templates','#desktop-workflow-stage button')
                wait_js("!!document.querySelector('.template-list .template-row')",reprepare_template,'return to the saved template')

            def reprepare_template(_):
                js("Array.from(document.querySelectorAll('.template-row')).find(r=>r.textContent.includes('Multi-wallet payday fixture')).querySelector('button').click()")
                wait_js("document.querySelector('#builder-next')?.disabled===false",
                        start_workflow,'the same saved template is ready after cancellation')

            delayed_prepare=threading.Event()
            release_prepare=threading.Event()
            stack.callback(release_prepare.set)
            prepare_posts=[]
            def delay_workflow(path,method,token):
                if path==WORKFLOW_PATH and method=='POST':
                    prepare_posts.append(path)
                    delayed_prepare.set()
                    release_prepare.wait(12)

            def start_workflow(_):
                assert fixture.workflow_fixture.calls==[]
                fixture.before_dispatch=delay_workflow
                stack.enter_context(patch('desktop_http.WORKFLOW_TIMEOUT',1.6))
                js("document.querySelector('#builder-next').click()")
                wait_js("!!document.querySelector('#desktop-workflow-stage') && document.querySelector('#desktop-workflow-stage')?.textContent.includes('Check preparation status')",
                        check_slow_workflow,'slow Prepare surfaces explicit status reconciliation')

            def check_slow_workflow(_):
                assert delayed_prepare.is_set() and len(prepare_posts)==1
                assert not release_prepare.is_set()
                assert viewer.state.online and viewer.state.workflow_ready
                viewer.token=viewer.state.token
                assert viewer.get('/wallet-api/client/v1/capabilities')['node_ready_for_builders']
                wait_js("document.querySelector('#desktop-workflow-stage')?.textContent.includes('did not confirm')"
                        "&& !document.querySelector('#desktop-workflow-stage')?.textContent.includes('unreachable')"
                        "&& document.querySelector('#current-profile')?.textContent.includes('Fixture User')",
                        find_pending_prepare,'healthy capability probe and stage preserved through timeout')

            def find_pending_prepare(_):
                assert len(prepare_posts)==1
                click_text('Check preparation status','#desktop-workflow-stage button')
                wait_js("document.querySelector('#desktop-workflow-stage')?.textContent.includes('retry the same reviewed payment')",
                        finish_delayed_prepare,'read-only status checks a reply that has not completed')

            def finish_delayed_prepare(_):
                assert len(prepare_posts)==1
                results['v2_prepare_timeout_keeps_session_and_never_replays']=True
                release_prepare.set()
                def observe_prepared():
                    if fixture.workflow_fixture.remote is None:
                        QTimer.singleShot(75,safe(observe_prepared))
                        return
                    click_text('Check preparation status','#desktop-workflow-stage button')
                    wait_js("!!document.querySelector('#main #desktop-workflow-stage') && !document.querySelector('dialog[open]') "
                            "&& document.querySelectorAll('#desktop-workflow-stage .desktop-signing-requirement').length===2",
                            route_workflow,'recover the original preparation without a second POST')
                observe_prepared()

            def route_workflow(_):
                workbook=fixture.workflow_fixture
                assert workbook.calls[0][0]==WORKFLOW_PATH
                assert len(prepare_posts)==1
                fixture.before_dispatch=None
                results['v2_explicit_status_recovers_original_preparation']=True
                body=workbook.calls[0][1]
                assert set(body)=={'request_id','network','edges','max_fee_sats'}
                assert {edge['from'] for edge in body['edges']}=={FLOW_A,FLOW_B}
                assert not any(b'Multi-wallet payday fixture' in payload for _,payload in fixture.wire)
                assert not any(uri.endswith(('/sign','/send','/send-automatic')) for uri,_ in workbook.calls)
                results['v2_loaded_template_no_node_two_owner_maximum_and_explicit_disclosure']=True
                wait_js("(()=>{const s=document.querySelector('#desktop-workflow-stage');"
                        "return s.querySelector('h2').textContent.includes('each signing node')"
                        "&& s.querySelector('details summary').textContent.includes('Transaction details')"
                        "&& !s.textContent.includes('Payment reference')"
                        "&& Array.from(s.querySelectorAll('details')).every(d=>!d.open)"
                        "&& s.querySelector('[aria-label=\"Request signature for Payday wallet A\"]').textContent.includes('Payday wallet A')"
                        "&& s.querySelector('[aria-label=\"Signing node for Payday wallet A\"] option:checked').textContent.includes('Fixture node')"
                        "&& document.querySelector('#desktop-workflow-send').disabled;})()",
                        back_from_prepared_stage,'wallet and signer names are shown while technical detail is collapsed')

            def back_from_prepared_stage(_):
                click_text('Back to diagram','#desktop-workflow-stage button')
                wait_js("document.querySelector('#builder-stage-one-label')?.textContent==='Stage 2 of 3' "
                        "&& document.querySelector('.builder-scroll')?.inert && !document.querySelector('#desktop-workflow-stage,.template-list')",
                        reopen_prepared_stage,'back shows a pinned, read-only diagram')

            def reopen_prepared_stage(_):
                js("document.querySelector('#builder-next').click()")
                wait_js("document.querySelector('#desktop-workflow-stage .builder-stage strong')?.textContent==='Stage 3 of 3' "
                        "&& document.querySelectorAll('.desktop-signing-requirement').length===2 && !document.querySelector('#builder-plan')",
                        disconnect_workflow_node,'Next reopens the same prepared review')

            def disconnect_workflow_node(_):
                assert len(prepare_posts)==1
                results['back_reopens_same_stage_without_preparing_again']=True
                fixture.workflow_node_ready=False
                fixture.workflow_node_connected=False
                wait_js("document.querySelector('#desktop-workflow-stage')?.textContent.includes('Signing node disconnected')"
                        "&& Array.from(document.querySelectorAll('.desktop-signing-requirement')).every(card=>card.disabled)",
                        reconnect_workflow_node,'transient node outage retains and locks the signing stage')

            def reconnect_workflow_node(_):
                assert not any(uri.endswith(('/sign','/send','/send-automatic')) for uri,_ in fixture.workflow_fixture.calls)
                results['v2_node_unready_keeps_stage_and_disables_routing']=True
                fixture.workflow_node_ready=True
                fixture.workflow_node_connected=True
                wait_js("document.querySelector('[aria-label=\"Request signature for Payday wallet A\"]')?.disabled===false",
                        disconnect_workflow_server,'signing picker recovers while the same stage stays open')

            def disconnect_workflow_server(_):
                forward.update(color='red',code='fixture_link_lost',message='Fixture forward interrupted')
                wait_js("document.querySelector('#desktop-workflow-stage')?.textContent.includes('Wallet Server is unreachable')"
                        "&& Array.from(document.querySelectorAll('.desktop-signing-requirement')).every(card=>card.disabled)",
                        reconnect_workflow_server,'server outage is distinct from a signing-node disconnect')

            def reconnect_workflow_server(_):
                results['v2_server_link_loss_keeps_authenticated_stage_and_disables_routing']=True
                assert not any(uri.endswith(('/sign','/send','/send-automatic')) for uri,_ in fixture.workflow_fixture.calls)
                forward.clear()
                forward['color']='green'
                wait_js("document.querySelector('[aria-label=\"Request signature for Payday wallet A\"]')?.disabled===false",
                        sign_first_wallet,'the same stage can sign after the server link recovers')

            def sign_first_wallet(_):
                js("document.querySelector('[aria-label=\"Request signature for Payday wallet A\"]').click()")
                wait_js("document.querySelector('[aria-label=\"Request signature for Payday wallet A\"]')?.textContent.includes('Awaiting local approval')",
                        mark_signer_unreachable,'explicit first card click reaches pending local approval')

            def mark_signer_unreachable(_):
                assert [params['wallet_id'] for path,params in fixture.workflow_fixture.calls if path.endswith('/sign')]==[FLOW_A]
                forward.update(color='red',code='fixture_link_lost',message='Fixture forward interrupted')
                js('WallabyDesktop.poll(true)')
                wait_js(status_dot('Signing node unreachable','red'),restore_pending_signer,'visible red dot for unreachable delivery')

            def restore_pending_signer(_):
                results['pending_unreachable_shows_red_dot_without_clearing_request']=True
                forward.clear()
                forward['color']='green'
                js('WallabyDesktop.poll(true)')
                wait_js(status_dot('Awaiting signature','amber')+
                        " && WallabyDesktop.workflowReady()",choose_second_wallet,'queued request returns to amber after recovery')

            def choose_second_wallet(_):
                script="""(()=>{const picker=document.querySelector('[aria-label="Signing node for Payday wallet B"]');
                    const card=document.querySelector('[aria-label="Request signature for Payday wallet B"]');
                    if(!card.disabled||picker.options.length!==3)return false;
                    picker.value=picker.options[2].value;picker.dispatchEvent(new Event('change',{bubbles:true}));
                    return !card.disabled;})()"""
                wait_js(script,second_wallet_selected,'select the second eligible signing node')

            def second_wallet_selected(_):
                prior=[args['wallet_id'] for uri,args in fixture.workflow_fixture.calls if uri.endswith('/sign')]
                assert prior==[FLOW_A]
                js("document.querySelector('[aria-label=\"Request signature for Payday wallet B\"]').click()")
                second_wallet_pending(None)

            def second_wallet_pending(_):
                wait_js("document.querySelector('[aria-label=\"Request signature for Payday wallet B\"]')?.textContent.includes('Awaiting local approval')",
                        partial_workflow,'second signer request pending')

            def partial_workflow(_):
                workbook=fixture.workflow_fixture
                assert workbook.calls[-1][1]['signer_id']==ROUTES[2]['signer_id']
                workbook.sign_fixture(0,KEYS[0]);workbook.sign_fixture(1,KEYS[2]);workbook.apply_proofs()
                wait_js("document.querySelectorAll('.verified-signing').length===1 && document.querySelector('#desktop-workflow-send').disabled",
                        restart_workflow,'automatic refresh displays verified partial progress and disabled Send')

            def restart_workflow(_):
                results['v2_inline_signing_stage_pickers_pending_and_automatic_progress']=True
                fresh_window('resume-workflow',lambda:login(RESET,reopen_submitted))

            def reopen_submitted(_):
                js("location.hash='/builder'")
                wait_js("!document.querySelector('#desktop-workflow-stage') && !!document.querySelector('#desktop-pending-transactions button') && !Array.from(document.querySelectorAll('#main button')).some(b=>b.textContent.includes('Resume submitted Desktop transaction'))",
                        open_submitted,'resume submitted transaction from template chooser')

            def open_submitted(_):
                assert not any(path.endswith(('/send','/send-automatic')) for path,_ in fixture.workflow_fixture.calls)
                click_text('Open review','#desktop-pending-transactions button')
                wait_js("document.querySelectorAll('#desktop-workflow-stage .verified-signing').length===1 && !document.querySelector('dialog[open]')"
                        " && document.querySelector('[aria-label=\"Request signature for Payday wallet B\"]')?.disabled===false",
                        leave_by_navigation,'resumed encrypted transaction and verified partial progress')

            review_mutations=[]
            def mutations():
                return [(path,body) for path,body in fixture.workflow_fixture.calls
                        if path.endswith(('/sign','/send','/send-automatic','/cancel')) or
                        path=='/api/client/v2/transaction-workflow']

            def leave_by_navigation(_):
                review_mutations[:]=mutations()
                js("location.hash='/admin'")
                wait_js("location.hash==='#/admin' && !document.querySelector('#desktop-workflow-stage')",
                        return_to_review,'other page leaves Stage 3')

            def exact_stage():
                ident=fixture.workflow_fixture.remote['request_id']
                return ("document.querySelector('#desktop-workflow-stage')?.dataset.workflowId==="+json.dumps(ident)
                        +" && document.querySelectorAll('#desktop-workflow-stage .verified-signing').length===1")

            def return_to_review(_):
                js("location.hash='/builder'")
                wait_js(exact_stage(),leave_explicitly,'returning opens the same Stage 3 from its ID')

            def leave_explicitly(_):
                assert mutations()==review_mutations
                results['navigation_reopens_exact_review_without_mutations']=True
                click_text('Leave review','#desktop-workflow-stage button')
                wait_js("!document.querySelector('#desktop-workflow-stage') && !!document.querySelector('#desktop-pending-transactions button')",
                        after_explicit_leave,'explicit Leave review returns to chooser and keeps pending request')

            def after_explicit_leave(_):
                js("location.hash='/admin'")
                wait_js("location.hash==='#/admin' && !document.querySelector('#desktop-transaction-draft')",
                        return_after_leave,'navigate away from chooser')

            def return_after_leave(_):
                js("location.hash='/builder'")
                wait_js("!!document.querySelector('#desktop-pending-transactions button') && !document.querySelector('#desktop-workflow-stage')",
                        reopen_after_leave,'explicit Leave prevents automatic return')

            def reopen_after_leave(_):
                assert mutations()==review_mutations
                results['explicit_leave_clears_session_review_but_preserves_open_review']=True
                click_text('Open review','#desktop-pending-transactions button')
                wait_js(exact_stage(),logout_review,'same review remains reachable from the pending table')

            def logout_review(_):
                js("location.hash='/admin'")
                wait_js("[...document.querySelectorAll('#main button')].some(b=>b.textContent==='Log out')",
                        confirm_logout,'authenticated Administration')

            def confirm_logout(_):
                click_text('Log out','#main button')
                wait_js("[...document.querySelectorAll('#main button')].some(b=>b.textContent==='Log in')",
                        lambda _:login(RESET,relogin_builder),'logout clears the unlocked review')

            def relogin_builder(_):
                js("location.hash='/builder'")
                wait_js("!!document.querySelector('#desktop-pending-transactions button') && !document.querySelector('#desktop-workflow-stage')",
                        relogin_chooser,'new authenticated session opens the chooser rather than restoring Stage 3')

            def relogin_chooser(_):
                assert mutations()==review_mutations
                results['review_memory_cleared_on_logout_and_relogin']=True
                click_text('Open review','#desktop-pending-transactions button')
                wait_js(exact_stage(),final_workflow,'authenticated pending review can still be opened explicitly')

            def final_workflow(_):
                results['v2_encrypted_resume_preserves_pinned_routing']=True
                wait_js(status_dot('Signature verified','green')+
                        " && document.querySelectorAll('#desktop-pending-transactions tbody tr').length===2"
                        " && new Set([...document.querySelectorAll('#desktop-pending-transactions tbody tr')].map(row=>row.dataset.transactionNumber)).size===1",
                        ask_delete_routed,'signing request rows retain their shared transaction number')

            def ask_delete_routed(_):
                click_text('Delete Transaction','#desktop-pending-transactions button')
                wait_js("document.querySelector('#desktop-pending-transactions')?.textContent.includes('may have reached a device') "
                        "&& ![...document.querySelectorAll('dialog[open] button')].some(x=>x.textContent==='Confirm Delete Transaction')",
                        keep_routed,'confirmation is unavailable after signing has been routed')

            def keep_routed(_):
                results['pending_three_stages_signed_rows_and_routed_delete_gate']=True
                wait_js("WallabyDesktop.workflowReady() && "
                        "document.querySelector('[aria-label=\"Request signature for Payday wallet B\"]')?.disabled===false",
                        request_remaining_signer,'fresh session confirms signing node readiness')

            def request_remaining_signer(_):
                js("document.querySelector('[aria-label=\"Request signature for Payday wallet B\"]').click()")
                wait_js("""(()=>{const stage=document.querySelector('#desktop-workflow-stage'),
                           message=stage?.querySelector('.signing-error')?.textContent;
                    return stage?.querySelector('[aria-label="Request signature for Payday wallet B"]')?.textContent.includes('Awaiting local approval')
                      || (message && message!=='Checking…');})()""",
                        lambda _:check_remaining_signer(),'remaining multisig signer routed')

            def check_remaining_signer():
                js("""(()=>{const stage=document.querySelector('#desktop-workflow-stage'),error=stage?.querySelector('.signing-error');
                    const card=stage?.querySelector('[aria-label="Request signature for Payday wallet B"]');
                    return {feedback:error?.textContent,buttonDisabled:card?.disabled,pending:card?.textContent.includes('Awaiting local approval')};})()""",
                   review_signer_result)

            def review_signer_result(result):
                assert result and result['pending'], (result, [path.rsplit('/',1)[-1] for path,_ in mutations()])
                complete_workflow(None)

            def complete_workflow(_):
                workbook=fixture.workflow_fixture
                assert not any(uri.endswith(('/send','/send-automatic')) for uri,_ in workbook.calls)
                workbook.sign_fixture(1,KEYS[1]);workbook.apply_proofs('signed')
                wait_js("document.querySelectorAll('.verified-signing').length===2 && document.querySelector('#desktop-workflow-send').disabled===true",
                        wait_ready_to_send_dot,'all signatures verified before Send')

            def wait_ready_to_send_dot(_):
                wait_js(status_dot('Ready to send','amber')+
                        " && [...document.querySelectorAll('#desktop-pending-transactions tbody tr')].every(row=>"
                        "row.querySelectorAll('td .connection-dot').length===1 && !row.querySelector('th .connection-dot')"
                        " && [...row.querySelectorAll('td')].some(cell=>cell.textContent.trim()==='Ready to send'))"
                        " && !document.querySelector('#desktop-workflow-stage').textContent.includes('null')"
                        " && !document.querySelector('#desktop-workflow-stage .desktop-workflow-details')"
                        " && !document.querySelector('#desktop-workflow-stage').textContent.includes('No eligible signing node')"
                        " && document.querySelector('[aria-label=\"Broadcast node\"]').options[1]?.textContent==='Fixture broadcaster' && "+pending_alignment(),
                        send_workflow,'exactly one amber ready-to-send status per row in Status; clean Stage 3')

            def pending_alignment():
                return """(()=> {
                  const table=document.querySelector('.desktop-pending-table');
                  const cells=[...table.querySelectorAll('tbody th, tbody td')];
                  const center=rect=>(rect.top+rect.bottom)/2;
                  return cells.length>0 && !!table.querySelector('.pending-transaction-status') &&
                    cells.every(cell=>{
                      const contents=document.createRange();
                      contents.selectNodeContents(cell);
                      return getComputedStyle(cell).verticalAlign==='middle' &&
                        Math.abs(center(cell.getBoundingClientRect())-center(contents.getBoundingClientRect()))<2;
                    }) &&
                    [...table.querySelectorAll('.pending-transaction-status')].every(status=>{
                      const dot=status.querySelector('.connection-dot');
                      return dot && Math.abs(center(status.getBoundingClientRect())-center(dot.getBoundingClientRect()))<2;
                    });
                })()"""

            def send_workflow(_):
                workbook=fixture.workflow_fixture
                assert not any(uri.endswith(('/send','/send-automatic')) for uri,_ in workbook.calls)
                js("const picker=document.querySelector('[aria-label=\"Broadcast node\"]');"
                   "picker.selectedIndex=1;picker.dispatchEvent(new Event('change'));"
                   "const send=document.querySelector('#desktop-workflow-send');send.click();send.click();")
                wait_js("location.hash==='#/builder' && document.querySelector('#desktop-workflow-stage')?.textContent.includes('Waiting for verified broadcast')",
                        await_pending_broadcast_row,'one explicit Send queues the selected node')

            def await_pending_broadcast_row(_):
                wait_js(status_dot('Awaiting verified broadcast','amber'),
                        leave_while_broadcast_pending,'amber broadcast-waiting dot')

            def leave_while_broadcast_pending(_):
                js("location.hash='/admin'")
                wait_js("location.hash==='#/admin' && !document.querySelector('#desktop-workflow-stage')",
                        return_while_broadcast_pending,'navigation while the selected node is processing Send')

            def return_while_broadcast_pending(_):
                js("location.hash='/builder'")
                wait_js("document.querySelector('#desktop-workflow-stage')?.textContent.includes('Waiting for verified broadcast')",
                        fixture_receipt,'the same pending Send is restored by status only')

            def fixture_receipt(_):
                workbook=fixture.workflow_fixture
                assert len([path for path,_ in workbook.calls if path.endswith('/send-automatic')])==1
                assert fixture.explorer_queries==[]
                results['pending_send_is_read_only_after_returning_to_review']=True
                workbook.remote.update(state='broadcast',broadcast={'node_id':BROADCAST['node_id'],'state':'complete',
                   'txid':'f'*64})
                wait_js("location.hash==='#/builder' && document.querySelector('#desktop-workflow-stage')?.textContent.includes('receipt does not match')",
                        matched_fixture_receipt,'mismatched receipt keeps the review open')

            def matched_fixture_receipt(_):
                workbook=fixture.workflow_fixture
                assert fixture.explorer_queries==[]
                workbook.remote['broadcast']['txid']=workbook.proof.tx.txid().hex()
                fixture.explorer_delay_count=2

                txid=workbook.proof.tx.txid().hex()
                wait_js("location.hash==='#/fees' && document.querySelector('#track-txid')?.value==="+json.dumps(txid)+
                        " && document.querySelector('.node-explorer .explorer-query')?.textContent==="+json.dumps(txid)+
                        " && document.querySelector('.confirmation-clock')?.classList.contains('clock-unconfirmed')",
                        finish_workflow,'verified broadcast opens the built-in Mempool with exact ID')

            def finish_workflow(_):
                expected=fixture.workflow_fixture.proof.tx.txid().hex()
                assert fixture.explorer_queries==[expected]*3
                assert draft_broker.dispatch('mempool.read',{'scope':SERVER+'/'+USER})=={'txid':expected}
                results['v2_verified_partial_and_final_progress_explicit_send_receipt']=True
                results['only_verified_broadcast_removes_pending_group']=True
                results['verified_receipt_only_opens_internal_mempool_once_with_exact_id']=True
                results['broadcast_lookup_retries_without_click_after_two_indexing_misses']=True
                results['ready_status_single_dot_in_status_column_and_no_optional_null_text']=True
                results['pending_table_centres_grouped_cells_status_dot_and_actions']=True
                results['pending_colors_are_visible_to_the_left_of_accessible_status_text']=True
                fixture.salary_record={'version':1,'server_id':SERVER,'revision':0,'legacy_revision':None,
                                       'envelope':None,'recovery_required':False}
                fresh_window('mempool-relaunch',lambda:login(RESET,check_reopened_mempool))

            def check_reopened_mempool(_):
                expected=fixture.workflow_fixture.proof.tx.txid().hex()
                js("location.hash='/fees'")
                wait_js("document.querySelector('#track-txid')?.value==="+json.dumps(expected)+
                        " && !!document.querySelector('.node-explorer')",
                        confirm_reopened_mempool,'pending transaction reopens after relaunch and is looked up again')

            def confirm_reopened_mempool(_):
                results['mempool_relaunch_rechecks_pending_txid']=True
                fixture.explorer_confirmed=True
                js("document.querySelector('.node-track-form button').click()")
                wait_js("document.querySelector('.node-explorer .explorer-stats')?.textContent.includes('Confirmed')",
                        visit_salary,'confirmed transaction remains visible before relaunch')

            def visit_salary(_):
                assert draft_broker.dispatch('mempool.read',{'scope':SERVER+'/'+USER})=={'txid':None}
                results['observed_confirmation_clears_restore_record_only']=True
                js("location.hash='/salary'")
                wait_js("[...document.querySelectorAll('.salary-page button')].some(b=>b.textContent==='Start Building Your Salary')",
                        start_salary,'local salary view loads on the packaged entry point')

            def start_salary(_):
                click_text('Start Building Your Salary','.salary-page button')
                wait_js("!!document.querySelector('.salary-page [aria-label=\"Scenario BTC/AUD\"]')",
                        edit_salary,'encrypted plan opens the salary editor')

            def edit_salary(_):
                js("""(()=>{const field=document.querySelector('.salary-page [aria-label="Scenario BTC/AUD"]');
                    field.value='123456.78';field.dispatchEvent(new Event('input',{bubbles:true}));
                    [...document.querySelectorAll('.salary-page button')].find(b=>b.textContent==='Use this pay schedule').click();
                })()""")
                wait_js("document.querySelector('.salary-page .salary-save-state')?.textContent.includes('Saved encrypted') "
                        "&& !!document.querySelector('.salary-page .salary-metrics')",
                        finish_salary,'salary estimates and encrypted editor save')

            def finish_salary(_):
                assert fixture.salary_record['revision']>=2
                assert not any(b'123456.78' in body for _,body in fixture.wire)
                assert not any(path.startswith('/api/salary/') and body for path,body in fixture.wire)
                results['salary_calculation_local_and_network_writes_encrypted']=True
                fresh_window('mempool-after-confirmation',lambda:login(RESET,check_confirmed_not_restored))

            def check_confirmed_not_restored(_):
                js("location.hash='/fees'")
                wait_js("document.querySelector('#track-txid')?.value===''",finish_mempool,
                        'confirmed transaction is absent after relaunch')

            def finish_mempool(_):
                results['confirmed_txid_is_not_restored']=True
                fixture.workflow_fixture=None
                fixture.supported=False
                fixture.draft_supported=False
                fixture.salary_record=None
                fresh_window('legacy',lambda:login(RESET,legacy_mode))

            def legacy_mode(_):
                go_admin()
                status('Templates remain on this desktop', verify_legacy)

            def verify_legacy(_):
                assert viewer.state.vault.mode=='local'
                assert expected_legacy_cipher==fixture.snapshot['envelope']['data']
                results['incompatible_server_preserves_encrypted_vault']=True
                js("location.hash='/builder'")
                wait_js("document.querySelector('#builder-template-stage-label')?.textContent==='Stage 1 of 3' && !document.querySelector('#builder-plan')",
                        start_legacy_draft,'older server local draft')

            def start_legacy_draft(_):
                js("Array.from(document.querySelectorAll('#main button')).find(b=>b.textContent==='Create a new transaction').click()")
                wait_js("document.querySelector('#builder-stage-one-label')?.textContent==='Stage 2 of 3' && !document.querySelector('#builder-template-stage-label,.template-list')",
                        restore_server_for_native_close,'older-server session editor')

            safe_delete_complete=False
            def restore_server_for_native_close(_):
                results['older_server_never_writes_unsaved_session']=True
                fixture.supported=True
                fixture.hard_delete_supported=True
                fixture.workflow_fixture=WorkflowTests()
                fixture.workflow_fixture.setUp()
                wallet=fixture.preview_data['wallets'][0]
                wallet['available_sats']+=1_910_000
                wallet['coins'][0]['sats']=2_000_000
                fresh_window('native-unsigned-close',lambda:login(RESET,load_close_template))

            def load_close_template(_):
                js("location.hash='/builder'")
                wait_js("[...document.querySelectorAll('.template-row')].some(r=>r.textContent.includes('Multi-wallet payday fixture'))",
                        choose_close_template,'find the saved template after relaunch')

            def choose_close_template(_):
                js("[...document.querySelectorAll('.template-row')].find(r=>r.textContent.includes('Multi-wallet payday fixture')).querySelector('button').click()")
                wait_js("document.querySelector('#builder-next')?.disabled===false "
                        "&& document.querySelector('article[aria-label^=\"Payday wallet A\"] .builder-amount')?.textContent.startsWith('₿1.24 | ') "
                        "&& document.querySelector('article[aria-label^=\"Payday wallet A\"] .builder-before')?.textContent.includes('₿1.24 | 516,685')",
                        prepare_close_review,'provisional wallet amount keeps standard BTC pipe formatting')

            def prepare_close_review(_):
                js("document.querySelector('#builder-next').click()")
                if safe_delete_complete:
                    wait_js("document.querySelector('#desktop-workflow-stage')?.textContent.includes('retains that wallet transaction') "
                            "&& !document.querySelector('.desktop-signing-requirement,.pending-transaction-status') "
                            "&& !document.querySelector('#desktop-workflow-stage')?.textContent.includes('Private server diagnostic') "
                            "&& document.querySelector('#desktop-workflow-stage').dataset.workflowId",
                            correct_funding_refusal,'typed funding refusal after one-click deletion')
                    return
                wait_js("[...document.querySelectorAll('#desktop-workflow-stage button')].some(b=>b.textContent==='Cancel transaction')",
                        close_or_delete_review,'close or delete an untouched signing review')

            def close_or_delete_review(_):
                results['provisional_funding_wallet_uses_standard_pipe_format']=True
                if safe_delete_complete:
                    window.close()
                    return
                js("document.querySelector('[aria-label=\"Request signature for Payday wallet A\"]').click()")
                wait_js("""document.querySelector('[aria-label="Request signature for Payday wallet A"]')?.textContent.includes('Awaiting local approval')""",
                        mark_legacy_denied,'legacy signing request was handed off')

            def mark_legacy_denied(_):
                old=fixture.workflow_fixture.remote
                old['requirements'][0]['requests'][0]['state']='denied'
                fixture.hard_delete_refused=True
                wait_js("[...document.querySelectorAll('#desktop-pending-transactions .pending-transaction-status')].some(n=>n.textContent==='Declined')",
                        reject_delete,'legacy denial visible before removal')

            def reject_delete(_):
                click_text('Delete Transaction','#desktop-pending-transactions button')
                wait_js("document.querySelector('#desktop-pending-transactions [role=status]').textContent.includes('refused deletion') "
                        "&& document.querySelectorAll('#desktop-pending-transactions tbody tr').length===1 "
                        "&& !!document.querySelector('#desktop-workflow-stage')",
                        add_other_pending,'server refusal keeps the pending attempt')

            def add_other_pending(_):
                session=viewer.state.workflow
                with session.lock:
                    original=fixture.workflow_fixture.remote['request_id']
                    other='e'*32
                    checkpoint=copy.deepcopy(session.saved[original])
                    checkpoint['intent']['request_id']=other
                    checkpoint.update(routes=[],requests=[],number=2,saved_state='prepared',label='Another fixture')
                    saved={**session.saved,other:checkpoint}
                    session.revision=session.journal.write(session.revision,saved)
                    session.saved=saved
                fixture.untouched_checkpoints={key:value for key,value in saved.items() if key not in (original,other)}
                fixture.hard_delete_ids.add(other)
                fixture.hard_delete_refused=False
                wait_js("document.querySelectorAll('#desktop-pending-transactions button.small.danger').length===2",
                        delete_legacy,'a second attempt remains available')

            def delete_legacy(_):
                click_text('Delete Transaction','#desktop-pending-transactions button')
                wait_js("document.querySelector('#desktop-pending-transactions tbody tr')?.dataset.transactionNumber==='2' "
                        "&& document.querySelectorAll('#desktop-pending-transactions tbody tr').length===1 "
                        "&& document.querySelector('#desktop-workflow-stage h2')?.textContent==='Transaction deleted' "
                        "&& !document.querySelector('dialog[open]')",
                        delete_last,'only the acknowledged legacy attempt is removed')

            def delete_last(_):
                original=fixture.hard_delete_calls[0]
                assert fixture.hard_delete_calls==[original,original]
                remaining=viewer.state.workflow.journal.read()[1]
                assert original not in remaining and 'e'*32 in remaining
                assert {key:value for key,value in remaining.items() if key!='e'*32}==fixture.untouched_checkpoints
                results['terminal_legacy_denial_removed_other_attempt_kept']=True
                click_text('Delete Transaction','#desktop-pending-transactions button')
                wait_js("!document.querySelector('#desktop-pending-transactions tbody tr') "
                        "&& document.querySelector('#builder-template-stage-label')?.textContent==='Stage 1 of 3' "
                        "&& !document.querySelector('dialog[open]')",
                        load_again_after_delete,'deleting the final attempt returns to the saved template chooser')

            def load_again_after_delete(_):
                nonlocal safe_delete_complete
                assert fixture.hard_delete_calls[-1]=='e'*32
                assert viewer.state.workflow.journal.read()[1]==fixture.untouched_checkpoints
                assert not any(path.endswith('/cancel') for path,_ in fixture.workflow_fixture.calls)
                safe_delete_complete=True
                results['explicit_table_delete_removes_only_after_server_ack']=True
                fixture.workflow_fixture=WorkflowTests()
                fixture.workflow_fixture.setUp()
                fixture.workflow_conflict={'code':'funding_parent_unavailable','error':'Private server diagnostic'}
                load_close_template(None)

            def correct_funding_refusal(refused_id):
                assert refused_id
                assert fixture.workflow_fixture.remote is None
                assert refused_id not in {row['id'] for row in viewer.state.workflow.dispatch('pending',{})['groups']}
                fixture.workflow_conflict=None
                click_text('Review payment again','#desktop-workflow-stage button')
                wait_js("document.querySelector('#builder-next')?.disabled===false "
                        "&& document.querySelector('#builder-plan')?.textContent.includes('Payday wallet A')",
                        lambda _: retry_review(refused_id),'refused payment returns to the same diagram')

            def retry_review(refused_id):
                js("document.querySelector('#builder-next').click()")
                wait_js("!!document.querySelector('.desktop-signing-requirement') "
                        "&& document.querySelector('#desktop-workflow-stage')?.dataset.workflowId!=="+json.dumps(refused_id),
                        finish_retry,'explicit Next prepares a fresh review')

            def finish_retry(_):
                results['typed_funding_refusal_requires_fresh_explicit_next']=True
                window.close()

            go_admin()
            login(INITIAL, auth_ready)

        def exec_with_tests():
            QTimer.singleShot(700, safe(drive))
            QTimer.singleShot(170000, lambda:fail('Timed out during the packaged native UI test'))
            return real_exec()

        stack.enter_context(patch('PyQt6.QtWidgets.QApplication.exec', side_effect=exec_with_tests))
        stack.enter_context(patch('runtime.ensure_current_monitor'))
        stack.enter_context(patch('subprocess.run'))
        stack.enter_context(patch('desktop_broker.call', side_effect=broker))
        stack.enter_context(patch('secure_bridge.start'))
        startup = stack.enter_context(patch('secure_bridge.call'))
        with patch.object(sys,'argv',['wallaby-wallet-desktop']):
            run_path(str(ROOT/'src/desktop_start.py'),run_name='__main__')
        startup.assert_called_once_with('ui.open','desktop')
        startup.side_effect=lambda *args, **kwargs: {'pairs': [], 'pending': [], 'connecting': []}
        results['packaged_entry_point']=True
        settings={'origin':viewer.viewer_origin,'page':'desktop','token':viewer.owner.view_token,
                  'native_token':viewer.owner.view_native_token}
        stream=SimpleNamespace(buffer=io.BytesIO(json.dumps(settings).encode()+b'\n'))
        import protected_viewer
        with patch.object(sys,'stdin',stream),patch.object(sys,'argv',['wallaby-wallet-desktop']):
            protected_viewer.main()
        if failures:
            raise AssertionError(failures)
        assert viewer.request(draft_route)[0]==404
        assert not any(path==DRAFT_PATH for path,_ in fixture.wire)
        assert fixture.drafts[USER]==checkpoint
        assert not any(path.startswith(('/api/builder','/api/transaction')) for path,_ in fixture.wire)
        assert fixture.workflow_fixture.remote['state']=='cancelled'
        assert len([path for path,_ in fixture.workflow_fixture.calls if path.endswith('/cancel')])==1
        assert not any(path.endswith(('/sign','/send','/send-automatic')) for path,_ in fixture.workflow_fixture.calls)
        assert viewer.request('/desktop/api/close-unsigned-review',{})[0]==403
        results['native_window_close_releases_unsigned_review_exactly_once']=True
        assert results['normal_shutdown_discards_unsaved_edits']
        assert results.get('native_recovery')
    report_path.write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps(results))


if __name__=='__main__':
    main()
