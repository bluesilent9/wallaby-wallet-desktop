"""Headless Qt smoke test with fake public data; never starts a real service."""
import json,os,sys,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(os.environ.get('WALLABY_TEST_INSTALLED_ROOT',Path(__file__).resolve().parents[1]))
SAVES=[]
BITAROO_CALLS=[]
BITAROO_KEYS={}
BITAROO_ROWS={
 'personal':{'status':'red','message':'Add a read-only Bitaroo API key.', 'configured':False,'ready':True,'enabled':True},
 'smsf':{'status':'disabled','message':'Not applicable', 'configured':False,'ready':False,'enabled':False},
}
BITAROO_ACTIVITY={'active':False,'phase':'','lines':[]}
def bitaroo_snapshot():
 return {'accounts':BITAROO_ROWS,'activity':BITAROO_ACTIVITY,'key_controls_version':1}

SIGN_ATTEMPTS=[]
GENERATIONS=[]
MODE={'core':False,'server':False};ERRORS=[];DOWNLOADS=[]
USER={'id':'a'*32,'name':'Alice','date_of_birth':'03/03/1993'}
USERS=[{'id':'c'*32,'name':'Zara','date_of_birth':'01/01/1991'},
       {'id':'b'*32,'name':'Ben','date_of_birth':'02/02/1992'},USER]

class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  path=urlsplit(self.path).path
  if path=='/desktop/api/state':data={**MODE,'logged_in':MODE.get('signed_in',False),'core_starting':MODE.get('core_starting',False),'scope':('a'*64+'/'+USER['id']) if MODE.get('signed_in') else None,'server_release':{'major':'1','build':None if MODE.get('stable_version') else '48'} if MODE['server'] else None,'chain':{'blocks':MODE.get('blocks',99 if MODE.get('catching_up') else 95),'headers':100,'remaining':100-MODE.get('blocks',99 if MODE.get('catching_up') else 95),'updating':MODE.get('updating',False),'catching_up':MODE.get('catching_up',False),'pruned':True,'pruneheight':123,'prune_target_size':734003200},'settings':{'core_enabled':MODE.get('core_desired',MODE['core']),'server_enabled':MODE.get('server_desired',MODE['server']),'config':{'hostname':'wallet.example','ssh_user':'tester','ssh_port':22,'rpc_port':8332,'enabled':{'node':False,'dashboard':False}},'core_settings':{'executable':'/usr/bin/bitcoind','datadir':'/tmp/test-data'},'core_service':{'active':MODE.get('core_running',MODE['core']),'state':'active' if MODE.get('core_running',MODE['core']) else 'inactive'}}}
  elif path=='/desktop/api/bitaroo.sync':data=bitaroo_snapshot()
  elif path=='/desktop/api/credentials':data={'user_id':None}
  elif path=='/desktop/api/report':
   rows={str(year):{'financial_year':str(year)+'-'+str(year+1)[-2:],'taxpayer':'Example user','owner_id':'a'*32,'totals':[],'events':[]} for year in (2024,2025)}
   data={**rows['2025'],'annual_reports':rows,'minimum_year':2024,'maximum_year':2025,'selected_year':2025} if MODE.get('cached') else None
  elif path=='/desktop/api/fx':data={'aud':'100000','source':'Test quote','utc':'2026-11-21T01:00:00Z'}
  elif path=='/desktop/api/notices':data={'sidebar_counts':{'authorise':1},'pending':[{'id':'test-request','kind':'archive_wallet','wallet_name':'Example wallet'}],'transfer':{'recovery':{'status':'Requires Rescan','message':'History check found a gap.','blocks':95,'headers':100,'can_refresh':True,'job':{'message':'A recovery review is available.'}}}}
  elif path=='/api/session':data={'token':'agent-fixture'}
  elif path=='/api/state':data={'config':{'hostname':'','ssh_user':'tester','ssh_port':22,'identity_file':'','cookie':'','rpc_port':8332,'enabled':{'node':False,'dashboard':False,'ddns':False}},'status':{k:{'color':'red','message':'Off'} for k in ('node','server','dashboard','ddns')},'workspace':{'protected':{'running':True,'viewer':True},'connected':not MODE.get('approval_status_pending',False),'status_pending':MODE.get('approval_status_pending',False),'pending':[{'id':MODE.get('sign_fixture_id','fixture-sign'),'kind':'sign_psbt_partial','state':'pending'}] if MODE.get('sign_fixture') and not MODE.get('approval_status_pending') else [],'denied':[],'setups':[],'sync':'Local Core available','outbox_count':0,'transfer':{},'burn':{},'archives':{},'sidebar_counts':{}}}
  elif path=='/wallet-api/session':data={'token':'fixture-token'}
  elif path=='/wallet-api/family':data={'loaded':True,'user':USER if MODE.get('signed_in') else None,'users':USERS,'ownership':[],'node_ready':True,'descriptors_ready':True}
  elif path=='/wallet-api/state':data={'status':'idle','events':[],'user':USER,'node_ready':True,'descriptors_ready':True}
  elif path=='/wallet-api/presence':data={'users':USERS}
  elif path=='/wallet-api/client/v1/capabilities':data={'version':1,'node_connected':True,'node_ready_for_builders':True,**({} if MODE.get('legacy_inventory') else {'clients_inventory_version':1,'remote_client_logs_version':1,'remote_client_logs_policy':'authenticated_peers'})}
  elif path=='/wallet-api/client/v1/clients':
   if MODE.get('inventory_error'):return self.json({'error':'Synthetic read failure'},503)
   data={'version':1,'clients':[
    {'id':'node-fixture','kind':'node','node_id':'ready','node_rpc_verified':True,'node_ready':True,
     'desktop_signed_in':not MODE.get('node_signed_out'),'hostname':'Wallet Laptop','client_version':'1.0.0~dev35','mac':'02:00:00:00:00:04',
     'last_seen_utc':'2026-11-21T01:02:'+('35' if MODE.get('new_last_seen') else '34')+'Z'},
    {'id':'mobile-fixture','kind':'mobile','hostname':'Demo Mobile',
     'client_version':'1.0.5','last_seen_utc':'2026-11-21T01:02:34Z'},
    {'id':'desktop-fixture','kind':'desktop','hostname':'Dave Laptop','client_version':'1.0.0~dev32',
     'mac':'02:00:00:00:00:04','last_seen_utc':'2026-11-21T01:02:34Z'},
    {'id':'distinct-fixture','kind':'desktop','hostname':'Dave Laptop',
     'mac':'02:00:00:00:00:04','last_seen_utc':'2026-11-21T01:02:34Z'}]}
  elif path=='/wallet-api/nodes':data={'nodes':[{'id':'ready','hostname':'Fixture node','connected':True,'blockchain':{'state':'ready','label':'Connected'}},{'id':'syncing','hostname':'Syncing node','connected':True,'blockchain':{'state':'downloading','label':'Downloading Blockchain'}},{'id':'offline','hostname':'Offline node','connected':False,'last_seen_utc':'2026-11-21T01:01:09Z'}]}
  elif path=='/wallet-api/fees':
   if MODE.get('loading_fees'):
    threading.Event().wait(1.2)
    return self.json({'loading':True,'rates':[]})
   return self.json({'mempool_transactions':0,'rates':[],'recent_blocks':[],'projected_blocks':[]})
  elif path=='/wallet-api/notifications':
   query=parse_qs(urlsplit(self.path).query)
   if query.get('timezone')!=['Australia/Sydney'] or query.get('local_date')!=[datetime.now(ZoneInfo('Australia/Sydney')).date().isoformat()]:
    return self.json({'error':'Invalid local date or timezone.'},400)
   if MODE.get('notices')=='error':return self.json({'error':'Fixture notification service error.'},400)
   data={'notifications':[{'id':'test-notice','text':'Sydney fixture notice','target':'nodes'}] if MODE.get('notices')=='list' else [],'unread_count':0}
  elif path in ('/desktop/api/client-logs','/desktop/api/server-logs'):
   self.send_response(200);self.send_header('Content-Type','text/plain')
   if path=='/desktop/api/client-logs':self.send_header('Content-Disposition','attachment; filename="fixture-laptop_client.log"')
   self.end_headers();self.wfile.write(b'Fixture diagnostics');return
  else:
   file=ROOT/('web' if path=='/agent' or not path.startswith('/assets/') and path!='/' else 'wallet')/('index.html' if path in ('/','/agent') else path.lstrip('/'))
   if not file.is_file():self.send_error(404);return
   raw=file.read_bytes();self.send_response(200);self.send_header('Content-Type','text/javascript' if file.suffix=='.js' else 'text/css' if file.suffix=='.css' else 'image/svg+xml' if file.suffix=='.svg' else 'image/webp' if file.suffix=='.webp' else 'text/html');self.send_header('Content-Length',str(len(raw)));self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'");self.end_headers();self.wfile.write(raw);return
  if path=='/api/state' and MODE.get('layout_fixture'):
   data['workspace']['pending']=[{'id':f'layout-{i}', 'kind':'sign_psbt_partial','wallet_name':'WideName'*20,'state':'pending'} for i in range(30)]
  self.json(data)
 def do_POST(self):
  length=int(self.headers.get('Content-Length','0'));body=json.loads(self.rfile.read(length) or b'{}')
  if self.path=='/api/authorise/review' and MODE.get('sign_fixture') and (body=={'id':MODE.get('sign_fixture_id','fixture-sign')} or MODE.get('layout_fixture')):
   return self.json({'kind':'sign_psbt_partial','id':body['id'],'desktop_verified':True,
    'wallet_projection':{'Fixture wallet':{'current_sats':'124516685','projected_sats':'120309790'}},
    'review_seconds_remaining':600,'review':{'wallet':'Fixture wallet','locktime':0,
    'inputs':[{'wallets':['Fixture wallet'],'sats':'12000','address':'synthetic input'}],
    'outputs':[{'wallets':[],'sats':'11000','address':'synthetic output'}],'fee_sats':'1000','fee_review':{'requires_ack':False}}})
  if self.path=='/api/authorise/sign' and MODE.get('sign_fixture'):
   SIGN_ATTEMPTS.append(body)
   if MODE.get('approval_outcome')=='success':
    return self.json({'queued':True,'request_hash':body['id'],'delivery':'queued'})
   if MODE.get('approval_outcome')=='timeout':
    return self.json({'error':'Fixture approval timed out.'},504)
   return self.json({'error':'Fixture temporary approval failure.'},400)
  if self.path=='/api/authorise/deny' and MODE.get('sign_fixture'):
   assert body=={'id':'fixture-denied'}
   MODE['sign_fixture']=False
   return self.json({'ok':True})
  if self.path=='/desktop/api/bitaroo.sync':
   assert self.headers['X-Session-Token']=='fixture-token'
   BITAROO_CALLS.append(body)
   row=BITAROO_ROWS[body['kind']]
   if body.get('reveal_key'):
    return self.json({'api_key':BITAROO_KEYS.get(body['kind'])})
   if 'enabled' in body:
    row['enabled']=body['enabled'];row['status']='red' if row['enabled'] else 'disabled'
   if 'api_key' in body:
    if body['api_key']:
     BITAROO_KEYS[body['kind']]=body['api_key']
     row.update(status='green',configured=True,verified=True,key_health='working',ready=True,message='')
    else:
     BITAROO_KEYS.pop(body['kind'],None)
     row.update(status='red',configured=False,verified=False,key_health='missing',message='Add an API key.')
   if 'files' in body:
    BITAROO_ACTIVITY.update(active=True,phase='Checking Bitaroo history',lines=['Checking Bitaroo history'])
   return self.json(bitaroo_snapshot())
  if self.path=='/desktop/api/core.settings':SAVES.append(body);return self.json({})
  if self.path=='/desktop/api/peer':return self.json({'pairs':[{'id':'d'*64,'name':'Laptop','role':'agent','ready':True,'direct':{'state':'ready'}},{'id':'e'*64,'name':'Mobile','role':'mobile','ready':False,'direct':{'state':'waiting'}}],'pending':[],'connecting':[]})
  if self.path=='/wallet-api/session':return self.json({'token':'fixture-token'})
  if self.path=='/desktop/api/local':
   if body['action']=='password.test':return self.json({'result':MODE.get('wallet_password','incorrect')})
   if body['action']=='wallets':return self.json({'wallets':[{'wallet':'Example 3-of-5','descriptor_id':'d'*64,'sats':'12500000','private_keys_enabled':True,'password_test_supported':True,'multisig':[{'required':3,'total':5}]}]})
   if body['action']=='addresses':return self.json({'entries':[{'id':'one','name':'Daily','kind':'descriptor','addresses':[{'address':'latest-address'}],'address_history':[{'address':'older-address'}],'can_generate':True},{'id':'two','name':'Vault','kind':'descriptor','addresses':[],'has_vault':True,'can_generate':False},{'id':'three','name':'Watch only','kind':'descriptor','addresses':[{'address':'watch-address'}],'watch_only':True,'can_generate':True}],'errors':[]})
   if body['action']=='addresses.generate':
    GENERATIONS.append(body['data']['wallet']);return self.json({'address':'new-address'})
  self.json({})
 def json(self,data,status=200):
  raw=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)

def main():
 import time
 os.environ['TZ']='Australia/Sydney';time.tzset()
 os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
 os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS','--disable-gpu --disable-dev-shm-usage')
 from PyQt6.QtCore import QTimer,QUrl
 from PyQt6.QtWidgets import QApplication
 from PyQt6.QtWebEngineCore import QWebEnginePage
 from PyQt6.QtWebEngineWidgets import QWebEngineView
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start();app=QApplication(['wallaby-desktop-smoke'])
 class Page(QWebEnginePage):
  def javaScriptConsoleMessage(self,level,message,line,source):
   if level==QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:ERRORS.append({'message':message,'line':line,'source':source})
 view=QWebEngineView();page=Page(view);view.setPage(page);view.resize(1240,850);view.show()
 def download(request):
  DOWNLOADS.append(request.suggestedFileName())
  request.cancel()
 page.profile().downloadRequested.connect(download)
 authorise_only='--authorise-only' in sys.argv
 layout_only='--layout-only' in sys.argv
 results={};output=Path(sys.argv[1]);output.mkdir(parents=True,exist_ok=True)
 # Run the packaged desktop entry point with the system manager and protected
 # worker replaced by fixture boundaries. The worker's UI request opens Qt.
 from runpy import run_path
 from unittest.mock import patch
 sys.path.insert(0,str(ROOT/'src'))
 import desktop_broker
 def broker(action):
  if action=='health':return {'version':desktop_broker.VERSION}
  assert action in ('settings','session.open')
  return {}
 def open_fixture(*args):
  assert args==('ui.open','desktop')
  view.load(QUrl('http://127.0.0.1:'+str(server.server_port)+'/#/connectivity'))
 with patch.dict(os.environ),patch('runtime.ensure_current_monitor'),patch('subprocess.run'), \
      patch('desktop_broker.call',side_effect=broker) as settings,patch('secure_bridge.start'), \
      patch('secure_bridge.call',side_effect=open_fixture) as worker,patch.object(sys,'argv',['wallaby-wallet-desktop']):
  run_path(str(ROOT/'src/desktop_start.py'),run_name='__main__')
  worker.assert_called_once_with('ui.open','desktop')
  assert [call.args for call in settings.call_args_list]==[('health',),('health',),('settings',),('session.open',)]
 results['launcher']='isolated desktop entry point opened Qt'

 def js(source,done):page.runJavaScript(source,done)
 def disconnected():
  js("location.hash='/admin'",lambda _:QTimer.singleShot(200,offline_admin))
 def offline_admin():
  js("""JSON.stringify([...document.querySelectorAll('.desktop-log-downloads button')].map(b=>[b.textContent,b.disabled,b.parentElement.title]))""",lambda value:results.update(offline_log_buttons=json.loads(value)))
  js("location.hash='/connectivity'",lambda _:QTimer.singleShot(250,check_disconnected))
 def check_disconnected():
  js("JSON.stringify([...document.querySelectorAll('[data-route]')].filter(n=>!n.disabled).map(n=>n.dataset.route))",lambda value:results.update(disconnected=json.loads(value)))
  view.grab().save(str(output/'Connections.png'))
  js("JSON.stringify({peerNavigation:document.querySelectorAll('[data-route=peers]').length,core:document.querySelector('[data-connection=core]').className,server:document.querySelector('[data-connection=server]').className,visibleSettings:document.querySelectorAll('#main input').length,peerCards:document.querySelectorAll('#desktop-peer-cards .connection-card').length})",lambda value:results.update(connection_cards=json.loads(value)))
  MODE.update(core=False,core_desired=True,core_running=True,core_starting=True)
  js('WallabyDesktop.poll(true)',lambda _:QTimer.singleShot(500,warming))
 def warming():
  js("JSON.stringify({colour:document.querySelector('[data-connection=core]').className,text:document.querySelector('[data-connection=core]').textContent})",lambda value:results.update(core_waiting=json.loads(value)))
  js("document.querySelector('[data-connection=core]').click();JSON.stringify({opens:!!document.querySelector('dialog')})",lambda value:results.update(failed_card=json.loads(value)))
  MODE.update(core_desired=False,core_running=False,core_starting=False)
  js('WallabyDesktop.poll(true)',lambda _:QTimer.singleShot(500,edit_core))
 def edit_core():
  js("document.querySelector('[data-connection=core]').click();JSON.stringify({inputs:document.querySelector('dialog').querySelectorAll('input').length,checkboxes:document.querySelector('dialog').querySelectorAll('input[type=checkbox]').length})",lambda value:results.update(core_options=json.loads(value)))
  js("document.querySelector('dialog input[type=number]').value='8333';document.querySelector('dialog').dispatchEvent(new MouseEvent('click',{clientX:1,clientY:1}))",lambda _:QTimer.singleShot(300,pairing))
 def pairing():
  results['outside_saved']=bool(SAVES and SAVES[-1]['rpc_port']==8333)
  js("document.querySelector('[aria-label=\"Add peer connection\"]').click();document.querySelector('dialog[open]').textContent",lambda value:results.update(pairing_choice=value))
  js("document.querySelector('dialog').close();document.querySelector('dialog').remove()",lambda _:None)
  MODE.update(core=True,core_desired=True,core_running=True,updating=True)
  js('WallabyDesktop.poll(true)',lambda _:QTimer.singleShot(1000,progress))
 def progress():
  js("""(()=>{const b=document.querySelector('[data-connection=core]').getBoundingClientRect();return [Math.round(b.x+b.width/2),Math.round(b.y+b.height/2)];})()""",hover_core)
 def hover_core(point):
  from PyQt6.QtCore import QPoint
  from PyQt6.QtTest import QTest
  QTest.mouseMove(view.focusProxy() or view,QPoint(*point))
  QTimer.singleShot(450,hover_result)
 def hover_result():
  js("document.querySelector('[data-connection=core]').focus();!!document.querySelector('#core-history-panel')",lambda value:results.update(core_passive_open=value))
  js("""document.querySelector('[data-connection=core]').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter'}));!!document.querySelector('#core-history-panel[open]')""",lambda value:results.update(core_keyboard=value))
  from PyQt6.QtCore import Qt
  from PyQt6.QtTest import QTest
  QTimer.singleShot(200,lambda:(QTest.keyClick(view.focusProxy() or view,Qt.Key.Key_Escape),QTimer.singleShot(200,escape_result)))
 def escape_result():
  js("!document.querySelector('#core-history-panel[open]')",lambda value:results.update(core_escape=value))
  js("""document.querySelector('[data-connection=core]').click();(()=>{const panel=document.querySelector('#core-history-panel');const b=panel.getBoundingClientRect();return JSON.stringify({state:document.querySelector('[data-connection=core] [role=status]').textContent,details:panel.textContent,fits:b.top>=0&&b.bottom<=innerHeight&&panel.scrollHeight<=panel.clientHeight,visibleClose:[...panel.querySelectorAll('button')].some(b=>b.textContent.trim()==='Close'),headings:[...document.querySelectorAll('.connection-section-heading h2')].map(h=>[h.textContent,getComputedStyle(h).fontSize])});})()""",lambda value:results.update(progress=json.loads(value)))
  QTimer.singleShot(200,click_outside)
 def click_outside():
  from PyQt6.QtCore import QPoint,Qt
  from PyQt6.QtTest import QTest
  QTest.mouseClick(view.focusProxy() or view,Qt.MouseButton.LeftButton,pos=QPoint(8,8))
  QTimer.singleShot(200,click_outside_result)
 def click_outside_result():
  js("!document.querySelector('#core-history-panel[open]')",lambda value:results.update(core_outside=value))
  MODE.update(blocks=99,updating=True)
  js("WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(450,one_block_panel))
 def one_block_panel():
  js("document.querySelector('[data-connection=core]').click()",lambda _:None)
  MODE.update(blocks=100,updating=False)
  js("WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(450,single_block_caught_up))
 def single_block_caught_up():
  js("!!document.querySelector('#core-history-panel[open]')",lambda value:results.update(core_one_block_stays=value))
  MODE.update(blocks=97,updating=True)
  js("WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(450,observed_core_lag))
 def observed_core_lag():
  js("!!document.querySelector('#core-history-panel[open]')",lambda value:results.update(core_multiple_blocks_stays=value))
  MODE.update(blocks=100,updating=False)
  js("WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(450,core_lag_resolved))
 def core_lag_resolved():
  js("!document.querySelector('#core-history-panel[open]')",lambda value:results.update(core_catch_up_dismisses=value))
  js("document.querySelector('[data-connection=core]').click()",lambda _:None)
  MODE.update(core=False,core_error='Fixture RPC unavailable')
  js("WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(450,core_offline_panel))
 def core_offline_panel():
  js("!!document.querySelector('#core-history-panel[open]')",lambda value:results.update(core_offline_stays=value))
  js("document.querySelector('#core-history-panel').dispatchEvent(new Event('cancel',{cancelable:true}))",lambda _:None)
  MODE.update(core=True,core_error=None,blocks=95)
  js("WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(450,address_book))
 def address_book():
  js("location.hash='/addresses'",lambda _:QTimer.singleShot(600,receiving))
 def receiving():
  js("""JSON.stringify({addresses:[...document.querySelectorAll('.address-value')].map(n=>n.textContent),vaultDisabled:document.querySelectorAll('.address-generate')[1].disabled,watchDisabled:document.querySelectorAll('.address-generate')[2].disabled,regularEnabled:!document.querySelector('.address-generate').disabled,ownerFilter:!!document.querySelector('#address-owner-filter')})""",lambda value:results.update(address_book=json.loads(value)))
  js("""document.querySelector('.address-card [aria-label="Previous receiving address"]').click();document.querySelector('.address-value').textContent""",lambda value:results.update(previous_address=value))
  js("document.querySelectorAll('.address-generate')[2].click();document.querySelector('.address-generate').click()",lambda _:QTimer.singleShot(350,new_address))
 def new_address():
  js("document.querySelector('.address-value').textContent",lambda value:results.update(new_address=value))
  QTimer.singleShot(100,core)
 def core():
  js("location.hash='/balances'",lambda _:QTimer.singleShot(1500,wallets))
 def wallets():
  view.grab().save(str(output/'Wallets.png'))
  js("JSON.stringify({cards:document.querySelectorAll('.balance-card').length,actions:document.querySelectorAll('.desktop-card-actions button').length,enabled:[...document.querySelectorAll('[data-route]')].filter(n=>!n.disabled).map(n=>n.dataset.route),text:document.querySelector('#main').textContent})",lambda value:results.update(core=json.loads(value)))
  js("""JSON.stringify((()=>{
     const btns=[...document.querySelectorAll('.desktop-card-actions button')];
     const checked=btns.filter(b=>['Delete local wallet','Test wallet password'].includes(b.getAttribute('aria-label')));
     const tip=checked.every(b=>!b.hasAttribute('title')&&b.parentElement.querySelector('.desktop-action-tip[role=tooltip]'));
     checked[1].click();return tip;
   })())""",lambda value:(results.update(wallet_tooltips=json.loads(value)),QTimer.singleShot(725,wallet_red)))
 def wallet_red():
  js("""getComputedStyle(document.querySelector('.password-incorrect')).color""",
     lambda value:results.update(wallet_password_incorrect=value))
  MODE['wallet_password']='correct'
  QTimer.singleShot(2350,wallet_try_correct)
 def wallet_try_correct():
  js("""document.querySelector('.desktop-card-actions button[aria-label="Test wallet password"]').click()""",
     lambda _:QTimer.singleShot(725,wallet_green))
 def wallet_green():
  js("""getComputedStyle(document.querySelector('.password-correct')).color""",
     lambda value:results.update(wallet_password_correct=value))
  QTimer.singleShot(2350,lambda:js("document.querySelector('.balance-card').click()",lambda _:QTimer.singleShot(300,graph)))
 def graph():
  js("JSON.stringify({boxes:document.querySelectorAll('.desktop-multisig>span').length,dark:document.querySelectorAll('.desktop-multisig .required').length,tooltip:document.querySelector('.desktop-multisig')?.title})",lambda value:results.update(multisig=json.loads(value)))
  js("import(location.origin+'/assets/opaque.js').then(async m=>{await m.ready;const password='Test-only!42',user='b'.repeat(32),identifiers={client:user,server:'a'.repeat(64)},keyStretching={'argon2id-custom':{iterations:3,memory:65536,parallelism:1}},serverSetup=m.server.createSetup(),registration=m.client.startRegistration({password}),response=m.server.createRegistrationResponse({serverSetup,userIdentifier:user,registrationRequest:registration.registrationRequest}),record=m.client.finishRegistration({password,clientRegistrationState:registration.clientRegistrationState,registrationResponse:response.registrationResponse,identifiers,keyStretching});const start=m.client.startLogin({password}),reply=m.server.startLogin({serverSetup,registrationRecord:record.registrationRecord,startLoginRequest:start.startLoginRequest,userIdentifier:user,identifiers}),finish=m.client.finishLogin({password,clientLoginState:start.clientLoginState,loginResponse:reply.loginResponse,identifiers,keyStretching}),confirmed=m.server.finishLogin({serverLoginState:reply.serverLoginState,finishLoginRequest:finish.finishLoginRequest});const wrong=m.client.startLogin({password:'Wrong!42'}),wrongReply=m.server.startLogin({serverSetup,registrationRecord:record.registrationRecord,startLoginRequest:wrong.startLoginRequest,userIdentifier:user,identifiers});let rejected=false;try{rejected=!m.client.finishLogin({password:'Wrong!42',clientLoginState:wrong.clientLoginState,loginResponse:wrongReply.loginResponse,identifiers,keyStretching});}catch(e){window.wrongPasswordThrows=String(e);rejected=true;}window.cryptoSmoke=typeof start.startLoginRequest;window.cryptoRoundtrip={matching:confirmed.sessionKey===finish.sessionKey,wrongRejected:rejected,wrongThrows:window.wrongPasswordThrows||null};}).catch(e=>window.cryptoSmoke='ERROR:'+e.message)",lambda _:QTimer.singleShot(4000,finish))
 def finish():
  js('window.cryptoSmoke',lambda value:results.update(opaque=value))
  js('JSON.stringify(window.cryptoRoundtrip)',lambda value:results.update(opaque_roundtrip=json.loads(value)))
  js("for(const dialog of document.querySelectorAll('dialog')){dialog.close();dialog.remove();}",lambda _:None)
  MODE.update(core=False,core_desired=False,core_running=False,server=False,server_desired=True)
  js("location.hash='/connectivity';WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(700,server_waiting))
 def server_waiting():
  js("""JSON.stringify({text:document.querySelector('[data-connection=server] [role=status]').textContent,colour:document.querySelector('[data-connection=server]').className})""",lambda value:results.update(server_waiting=json.loads(value)))
  MODE['server']=True
  js('WallabyDesktop.poll(true)',lambda _:QTimer.singleShot(750,server_only))
 def matrix():
  return "JSON.stringify(Object.fromEntries(['balances','addresses','ownership','builder','walletbuilder','setup','fees','authorise','burn','peers','message','synchronisation'].map(name=>[name,WallabyDesktop.lock(name,{user:{id:'a'},node_ready:true},null)])))"
 def server_only():
  js("""JSON.stringify({text:document.querySelector('[data-connection=server] [role=status]').textContent,colour:document.querySelector('[data-connection=server]').className})""",lambda value:results.update(server_connected=json.loads(value)))
  js("document.querySelector('#server-version').textContent",lambda value:results.update(server_badge=value))
  js(matrix(),lambda value:results.update(server_only=json.loads(value)))
  js("location.hash='/admin'",lambda _:QTimer.singleShot(300,login))
 def login():
  view.grab().save(str(output/'Accounts.png'))
  js("!document.querySelector('#main a[href=\"/source.zip\"]')&&!document.body.textContent.includes('Your Bitcoin, in view.')",
    lambda value:results.update(administration_and_footer_copy=value))
  js("""document.querySelector('section[aria-label="Logs"] h2')?.textContent""",lambda value:results.update(log_section=value))
  js("""JSON.stringify([...document.querySelectorAll('.desktop-log-downloads button')].map(b=>[b.textContent,b.disabled,b.parentElement.title]))""",lambda value:results.update(prelogin_log_buttons=json.loads(value)))
  js("JSON.stringify({selected:document.querySelector('.profile-selected-name')?.textContent,birth:document.querySelector('.profile-selected-birth')?.textContent,icons:document.querySelectorAll('.profile-slot .family-avatar').length})",lambda value:results.update(carousel=json.loads(value)))
  js("JSON.stringify({creationForms:document.querySelectorAll('.family-editor').length,text:document.querySelector('#main').textContent})",lambda value:results.update(prelogin=json.loads(value)))
  QTimer.singleShot(400,scroll_user)
 def scroll_user():
  js("document.querySelector('[aria-label=\"Previous user\"]').click()",lambda _:QTimer.singleShot(400,scrolled_user))
 def scrolled_user():
  js("document.querySelector('.profile-selected-name').textContent",lambda value:results.update(carousel_previous=value))
  js("const box=WallabyDesktop.userChooser({users:[{id:'f'.repeat(32),name:'Only user',date_of_birth:'04/04/1994'}],user:null});box.id='single-user-check';document.body.append(box);box.querySelector('[aria-label=\"Next user\"]').click()",lambda _:QTimer.singleShot(400,single_user))
 def single_user():
  js("JSON.stringify({name:document.querySelector('#single-user-check .profile-selected-name').textContent,icons:document.querySelectorAll('#single-user-check .family-avatar').length})",lambda value:results.update(single_user=json.loads(value)))
  js("document.querySelector('#single-user-check').remove()",lambda _:enable_both())
 def enable_both():
  MODE.update(core=True,core_desired=True,core_running=True,server=True)
  js('WallabyDesktop.poll(true)',lambda _:QTimer.singleShot(900,both))
 def both():
  js(matrix(),lambda value:results.update(both=json.loads(value)))
  MODE['sign_fixture']=True
  js("location.hash='/authorise'",lambda _:QTimer.singleShot(2000,embedded))
 def embedded():
  js("JSON.stringify({frames:document.querySelectorAll('iframe').length,embedded:document.querySelector('iframe')?.contentDocument.body.classList.contains('desktop-embedded'),sidebar:document.querySelector('iframe')?.contentDocument.querySelector('aside')?getComputedStyle(document.querySelector('iframe').contentDocument.querySelector('aside')).display:null})",complete)
 def complete(value):
  results['operations_frame']=json.loads(value);view.grab().save(str(output/'Authorise.png'))
  js("""(()=>{const d=document.querySelector('iframe').contentDocument;
    const card=d.querySelector('#approval-list .request-awaiting');
    const red=getComputedStyle(card).backgroundColor==='rgb(251, 230, 227)';
    card.click();return red;})()""",
     lambda red:(results.update(authorise_starts_red=red),QTimer.singleShot(400,fixture_sign)))
 def fixture_sign():
  view.grab().save(str(output/'Authorise-review.png'))
  js("""(()=>{const f=document.querySelector('iframe'),d=f.contentDocument;
    f.contentWindow.fixtureReviewMarker=1;
    const review=d.querySelector('#approval-review');
    f.contentWindow.fixtureSignOptions={localReview:review.textContent.includes('Transaction review')&&!review.textContent.includes('Review this payment on the signing device'),
     noSigningReference:!review.textContent.toLowerCase().includes('reference'),
     noMobileVerification:![...review.querySelectorAll('button')].some(b=>b.textContent.includes('Verify with paired')),
     noClose:document.body.classList.contains('protected-approval-open')&&d.querySelector('#desktop-approval-modal').open&&![...d.querySelectorAll('#desktop-approval-modal button')].some(b=>b.textContent==='Close')};
    [...d.querySelectorAll('#approval-review button')].find(b=>b.textContent==='Sign and return to Wallaby Dashboard').click();})()""",
    lambda _:QTimer.singleShot(450,interrupted_signer))
 def interrupted_signer():
  MODE.update(core=False,core_error='Fixture RPC interrupted',approval_status_pending=True)
  js("WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(1200,check_signer_review))
 def check_signer_review():
  js("""(()=>{const f=document.querySelector('iframe'),d=f.contentDocument,r=d.querySelector('#approval-review');
   return JSON.stringify({mounted:f.contentWindow.fixtureReviewMarker===1,
    timer:!!r.querySelector('.transaction-countdown:not(.review-expired)'),
    projectedBalance:r.querySelector('.wallet-card.outgoing p').textContent==='₿1.20|309,790' && r.querySelector('.wallet-card.outgoing small').textContent==='Current ₿1.24|516,685',
    error:r.textContent.includes('Fixture temporary approval failure.'),
    disabled:[...r.querySelectorAll('button')].find(b=>b.textContent==='Sign and return to Wallaby Dashboard')?.disabled,
    requiresReview:[...r.querySelectorAll('button')].some(b=>b.textContent==='Review again'&&!b.hidden),
    ...f.contentWindow.fixtureSignOptions});})()""",resume_smoke)
 def resume_smoke(value):
  results['signer_review_survives_parent_and_worker_polls']=json.loads(value)
  MODE.update(core=True,core_error=None,approval_status_pending=False,approval_outcome='timeout')
  js("""(()=>{const d=document.querySelector('iframe').contentDocument,m=d.querySelector('#desktop-approval-modal');
   const failedStillRed=!!m.open&&!!d.querySelector('.request-awaiting')&&!d.querySelector('.request-complete');
   const target=document.querySelector('[data-route=connectivity]');
   target.click();
   const covered=location.hash==='#/authorise'&&!m.open&&!document.body.classList.contains('protected-approval-open');
   d.querySelector('.request-awaiting').click();
   return failedStillRed&&covered;})()""",lambda value:(results.update(authorise_failure_and_click_away=value),QTimer.singleShot(400,timeout_signer)))
 def timeout_signer():
  sign="""[...document.querySelector('iframe').contentDocument.querySelectorAll('#approval-review button')].find(b=>b.textContent==='Sign and return to Wallaby Dashboard').click()"""
  js(sign,lambda _:QTimer.singleShot(450,lambda:after_timeout(sign)))
 def after_timeout(sign):
  MODE['approval_outcome']='success'
  js("""(()=>{const d=document.querySelector('iframe').contentDocument;
   const unchanged=d.querySelector('#approval-review').textContent.includes('Fixture approval timed out.')&&!d.querySelector('.request-complete');
   d.querySelector('#desktop-approval-modal').dispatchEvent(new MouseEvent('click',{clientX:0,clientY:0,bubbles:true}));
   const closed=!d.querySelector('#desktop-approval-modal').open;
   d.querySelector('.request-awaiting').click();
   return unchanged&&closed;})()""",
    lambda value:(results.update(authorise_timeout_and_backdrop=value),QTimer.singleShot(400,lambda:js(sign,lambda _:QTimer.singleShot(350,approved_card)))))
 def approved_card():
  js("""(()=>{const d=document.querySelector('iframe').contentDocument;
   return !d.querySelector('#desktop-approval-modal').open&&d.querySelectorAll('.request-complete').length===1 &&
    !d.querySelector('.request-awaiting')&&d.querySelector('.request-complete').textContent.includes('Signed locally');})()""",
    lambda value:(results.update(authorise_success_green=value),js("location.hash='/connectivity'",lambda _:QTimer.singleShot(400,return_to_authorise))))
 def return_to_authorise():
  MODE['sign_fixture_id']='fixture-denied'
  js("location.hash='/authorise'",lambda _:QTimer.singleShot(1800,deny_other))
 def deny_other():
  js("""(()=>{const d=document.querySelector('iframe').contentDocument;
   const restored=d.querySelectorAll('.request-complete').length===1&&d.querySelector('.request-awaiting')?.dataset.requestId==='fixture-denied';
   d.querySelector('.request-awaiting').click();return restored;})()""",
    lambda value:(results.update(authorise_green_survives_navigation=value),QTimer.singleShot(450,decline_other)))
 def decline_other():
  js("""[...document.querySelector('iframe').contentDocument.querySelectorAll('#approval-review button')].find(b=>b.textContent==='Deny').click()""",
   lambda _:QTimer.singleShot(650,check_decline))
 def check_decline():
  js("""(()=>{const d=document.querySelector('iframe').contentDocument;
   return d.querySelectorAll('.request-complete').length===1&&!d.querySelector('[data-request-id="fixture-denied"]');
  })()""",lambda value:(results.update(authorise_decline_never_green=value),
                  switch_authorise_scope() if authorise_only else fresh_authorise_window()))
 def switch_authorise_scope():
  MODE.update(signed_in=True,server=False,server_desired=True)
  js("WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(1750,isolated_card_scope))
 def isolated_card_scope():
  js("""!!document.querySelector('#current-profile:not([hidden])')
     && !document.querySelector('iframe').contentDocument.querySelector('.request-complete')""",
     lambda value:(results.update(authorise_signed_in_isolated=value),fresh_authorise_window()))
 def fresh_authorise_window():
  MODE.update(signed_in=False,server=True)
  view.load(QUrl('http://127.0.0.1:'+str(server.server_port)+'/?fixture=another-launch#/authorise'))
  QTimer.singleShot(1800,read_fresh_authorise_window)
 def read_fresh_authorise_window():
  js("""!!document.querySelector('iframe')?.contentDocument.querySelector('#approval-list .queue-empty')
      && !document.querySelector('iframe').contentDocument.querySelector('.request-complete')""",
     lambda value:(results.update(authorise_no_history_on_relaunch=value),continue_smoke()))
 def continue_smoke():
  if authorise_only:
   results['console_errors']=ERRORS
   (output/'ui-results.json').write_text(json.dumps(results,indent=2))
   app.quit()
   return
  MODE.update(signed_in=True,notices='list',updating=True,catching_up=True,sign_fixture=False,
              approval_status_pending=False,core=True,core_error=None)
  view.load(QUrl('http://127.0.0.1:'+str(server.server_port)+'/?fixture=signed-in#/notifications'))
  QTimer.singleShot(3500,notices_list)
 def read_notice_state(key,done):
  js("""JSON.stringify({text:document.querySelector('[aria-label="Server notifications"]')?.textContent,alert:document.querySelector('[aria-label="Server notifications"] [role=alert]')?.textContent||null,timezone:Intl.DateTimeFormat().resolvedOptions().timeZone})""",
     lambda value:(results.update({key:json.loads(value)}),done()))
 def notices_list():
  read_notice_state('notices_list',lambda:change_notices('empty',notices_empty))
 def change_notices(mode,done):
  MODE['notices']=mode
  QTimer.singleShot(2300,done)
 def notices_empty():
  read_notice_state('notices_empty',lambda:change_notices('error',notices_error))
 def notices_error():
  read_notice_state('notices_error',lambda:change_notices('list',notices_recovered))
 def notices_recovered():
  read_notice_state('notices_recovered',lambda:js("location.hash='/clients'",lambda _:QTimer.singleShot(700,clients)))
 def clients():
  js("""JSON.stringify((()=>{
    window.clientPage=document.querySelector('#clients-inventory');
    window.walletCard=document.querySelector('[data-client-id="node-fixture"]');
    window.mobileCard=document.querySelector('[data-client-id="mobile-fixture"]');
    if(!walletCard||!mobileCard)return null;
    document.querySelector('#clients-inventory button').focus();
    window.clientFocus=document.activeElement;
    return {headings:[...document.querySelectorAll('.node-card h2')].map(h=>h.textContent),
       controls:walletCard.querySelector('.family-actions button').disabled,
       mobileControls:mobileCard.querySelectorAll('.family-actions button').length,
       desktopControls:document.querySelector('[data-client-id=desktop-fixture] .family-actions').children.length,
       version:walletCard.querySelector('dd').textContent,icons:walletCard.querySelector('.card-icon').childElementCount,
       connectedSeen:!!walletCard.querySelector('.node-last-seen')||!!mobileCard.querySelector('.node-last-seen'),
       offlineSeen:document.querySelector('.offline-node .node-last-seen')?.textContent,
       offlineControl:document.querySelector('.offline-node .family-actions button')?.disabled===false,
       offlineDropdown:!!document.querySelector('.remembered-nodes'),
       mobileNavigation:!!document.querySelector('[data-route=mobiles]'),
       sidebar:[...document.querySelectorAll('.nav-label')].find(n=>n.textContent==='SYSTEM').nextElementSibling.nextElementSibling.textContent.trim()};
   })())""",lambda value:(results.update(clients=json.loads(value)),QTimer.singleShot(4500,client_same)))
 def client_same():
  js("""!!walletCard&&walletCard.isConnected&&mobileCard.isConnected&&document.activeElement===clientFocus""",
     lambda value:(results.update(clients_unchanged=value),MODE.update(new_last_seen=True,node_signed_out=True),QTimer.singleShot(4500,client_changed)))
 def client_changed():
  js("""walletCard.isConnected&&mobileCard.isConnected&&document.activeElement===clientFocus&&!walletCard.querySelector('.node-last-seen')&&walletCard.querySelector('.card-icon').childElementCount===1""",
     lambda value:(results.update(clients_changed=value),MODE.update(inventory_error=True),QTimer.singleShot(4300,client_error)))
 def client_error():
  js("""walletCard.isConnected&&document.querySelector('.client-refresh-warning').hidden===false""",
     lambda value:(results.update(clients_error_keeps_snapshot=value),MODE.update(legacy_inventory=True,inventory_error=False),
      QTimer.singleShot(8200,client_legacy)))
 def client_legacy():
  js("""document.querySelector('.client-summary').textContent.includes('reports registered nodes only')&&
   !document.querySelector('[data-client-id=mobile-fixture]')&&document.querySelector('[data-client-id=node-ready] dd').textContent==='Not reported'""",
   lambda value:(results.update(clients_legacy=value),check_peer_diagnostics()))
 def check_peer_diagnostics():
  MODE['legacy_inventory']=False
  js("location.hash='/admin';WallabyDesktop.poll(true)",lambda _:QTimer.singleShot(6500,remote_online))
 def remote_online():
  js("""(()=>{const buttons=[...document.querySelectorAll('.desktop-logs button')];
    return JSON.stringify(buttons.map(b=>[b.textContent,b.disabled]));})()""",
     lambda value:(results.update(log_buttons=json.loads(value)),MODE.update(remote_offline=True),QTimer.singleShot(250,remote_offline)))
 def remote_offline():
  js("!document.querySelector('#remote-client-logs')",
    lambda value:(results.update(only_log_buttons=value),js("location.hash='/ownership'",lambda _:QTimer.singleShot(450,bitaroo))))
 def bitaroo():
  js("""JSON.stringify((()=>{
    const record=document.querySelector('[aria-label="Records for Alice"]');
    const personal=record.querySelector('[data-bitaroo-connection=personal]'),smsf=record.querySelector('[data-bitaroo-connection=smsf]');
    return {labels:[...record.querySelectorAll('.upload-title')].map(node=>node.textContent),
      cards:record.querySelectorAll('button.upload').length,personalRed:personal.parentElement.classList.contains('upload-missing'),
      smsfDisabled:smsf.disabled&&smsf.parentElement.classList.contains('upload-inapplicable')};
  })())""",lambda value:(results.update(bitaroo_cards=json.loads(value)),mempool_loading()))
 def mempool_loading():
  MODE['loading_fees']=True
  view.resize(1740,980)
  js("location.hash='/fees'",lambda _:QTimer.singleShot(380,check_mempool_loading))
 def check_mempool_loading():
  js("document.querySelector('.node-block-panel').scrollIntoView({block:'center',behavior:'instant'})",
     lambda _:QTimer.singleShot(180,mempool_loading_bounds))
 def mempool_loading_bounds():
  def captured(value):
   from PyQt6.QtCore import QRect
   result=json.loads(value)
   results.update(mempool_loading_cards=result['cards'])
   view.grab().copy(QRect(*result['rect'])).save(str(output/'Mempool-loading.png'))
   MODE['loading_fees']=False
   QTimer.singleShot(250,mempool_visual)
  js("""JSON.stringify((()=>{
    const panel=document.querySelector('.node-block-panel');
    const r=panel.getBoundingClientRect();
    return {cards:[...panel.querySelectorAll('[data-placeholder]')].map(n=>n.textContent.trim()),
      rect:[r.x,r.y,r.width,r.height].map(Math.round)};
   })())""",captured)
 def mempool_visual():
  view.resize(1740,980)
  js("""JSON.stringify((()=>{
    const el=(tag,attrs,...children)=>{
     const elem=document.createElement(tag);
     for(const [k,v] of Object.entries(attrs||{}))if(v!=null)elem.setAttribute(k==='class'?'class':k,String(v));
     for(const c of children.flat(Infinity))if(c!=null)elem.append(c);
     return elem;
    };
    const button=(label,style)=>el('button',{class:'button '+style},label);
    const state={tracked:{status:'mempool',txid:'1'.repeat(64)},mode:'fees',input:'1'.repeat(64)};
    const mined={height:100,hash:'1'.repeat(64),timestamp:1764000000,weight:2500000,tx_count:2};
    const projection={weight:680000,estimated_minutes:10,tx_count:2,median_rate:2};
    const data={source:'Fixture Core RPC',recent_blocks:[{...mined,weight:3320000},{...mined,height:99,weight:680000}],
      projected_blocks:[projection,{...projection,weight:3320000},{...projection,weight:1800000}],mempool_transactions:6};
    const options={el,button,data,state,changed:()=>{}};
    const empty=WallabyNodeBlocks.view({...options,data:{mempool_transactions:0}});
    const failed=WallabyNodeBlocks.view({...options,data:{network_error:true}});
    const retainedState={...state};
    const retained=WallabyNodeBlocks.view({...options,state:retainedState,initialMotion:false});
    WallabyNodeBlocks.update(retained,{...options,state:retainedState,data:{network_error:true}});
    window.snapshotStates={empty:empty.querySelectorAll('[data-placeholder=EMPTY]').length,
      unavailable:failed.querySelectorAll('[data-placeholder=UNAVAILABLE]').length,
      retained:retained.querySelector('[data-block-height=pending-0]').dataset.weight};
    const actual=document.querySelector('.node-block-panel');
    if(actual)actual.style.visibility='hidden';
    const panel=WallabyNodeBlocks.view(options);panel.id='preview-blocks';
    Object.assign(panel.style,{position:'fixed',top:'214px',left:'256px',right:'30px',zIndex:10});
    document.body.append(panel);
    const initial=panel.querySelector('[data-block-height="pending-0"]');
    const pendingMarker=!!initial.querySelector('.marker-prism');
    const fill=initial.querySelector('.cube-frame').dataset.sprite==='red:17'&&panel.querySelector('[data-block-height=pending-1] .cube-frame').dataset.sprite==='red:83';
    const moving=panel.querySelector('[data-block-height="pending-1"]');
    const high=panel.querySelector('[data-block-height="pending-2"]');
    window.previewTransition=()=>{
     const startedGreen=panel.querySelector('.mined-block[data-block-height="100"] .cube-refilling')?.querySelector('.cube-frame').dataset.sprite.startsWith('green:');
     const clock=panel.querySelector('.node-block-divider');
     const centred=getComputedStyle(clock).borderLeftStyle==='none'&&getComputedStyle(clock.querySelector('.block-controls')).flexDirection==='column';
     state.tracked={status:'confirmed',txid:state.input,block_height:101};
     const next={...data,recent_blocks:[{...mined,height:101,hash:'2'.repeat(64)},...data.recent_blocks]};
     WallabyNodeBlocks.update(panel,{...options,data:next});
     const actualBlock=panel.querySelector('.mined-block[data-block-height="101"]');
     window.mempoolChecks={pendingMarker,fill,startedGreen,centred,stableMined:Math.abs(Number(actualBlock?.querySelector('.cube-frame').dataset.sprite.split(':')[1])-62.5)<=.5&&!actualBlock.querySelector('.cube-refilling'),confirmedMarker:!!actualBlock?.querySelector('.marker-prism'),
      actualWeight:actualBlock?.dataset.weight,oldMinedRetained:!!panel.querySelector('.mined-block[data-block-height="100"]'),
      projectedOnlySplash:!!moving.querySelector('.cube-floor-splash')&&!panel.querySelector('.mined-block .cube-floor-splash'),
      reusedMined:initial===actualBlock,andMoved:moving.dataset.blockHeight==='pending-0',
      hidesSource:!panel.textContent.includes('Fixture Core RPC')};
     const times=[];let drained,lowDone,highDone,foam=false;
     function sample(now){
      times.push(now);
      const elapsed=now-times[0];
      if(drained===undefined&&!moving.querySelector('.cube-draining'))drained=elapsed;
      if(lowDone===undefined&&drained!==undefined&&!moving.querySelector('.cube-refilling'))lowDone=elapsed;
      if(highDone===undefined&&drained!==undefined&&!high.querySelector('.cube-refilling'))highDone=elapsed;
      const mark=moving.querySelector('.cube-foam');
      foam||=mark&&Number(mark.style.opacity)>.25;
      if(elapsed<2250){requestAnimationFrame(sample);return;}
      window.metrics={frames:times.length,seconds:elapsed/1000,drain:drained,
       lowFill:lowDone-drained,highFill:highDone-drained,foam,
       settled:moving.querySelector('.cube-frame').dataset.sprite==='red:17'&&high.querySelector('.cube-frame').dataset.sprite==='red:83',
       ripple:!!high.querySelector('.cube-ripple')};
     }
     requestAnimationFrame(sample);
    };
    panel.scrollIntoView({block:'center'});
    return true;
  })())""",lambda _:QTimer.singleShot(750,capture_mempool))
 def capture_mempool():
  def captured(value):
   from PyQt6.QtCore import QRect
   area=json.loads(value)
   pix=view.grab()
   pix.copy(QRect(*map(round,area))).save(str(output/'Mempool-preview.png'))
   def foam_preview():
    view.grab().copy(QRect(*map(round,area))).save(str(output/'Mempool-refill.png'))
   js('previewTransition()',lambda _:(QTimer.singleShot(635,foam_preview),QTimer.singleShot(2550,mempool_done)))
  js("""JSON.stringify((()=>{const r=document.querySelector('#preview-blocks').getBoundingClientRect();
    return [r.x,r.y,r.width,r.height];})())""",captured)
 def mempool_done():
  js("JSON.stringify({checks:window.mempoolChecks,metrics:window.metrics,snapshots:window.snapshotStates})",lambda value:mempool_result(json.loads(value)))
 def mempool_result(value):
  results.update(mempool_visual=value['checks'],mempool_playback=value['metrics'],mempool_snapshot_states=value['snapshots'])
  js("document.querySelector('#preview-blocks').remove();location.hash='/admin'",lambda _:QTimer.singleShot(350,downloads))
 def downloads():
  js("""for(const button of document.querySelectorAll('.desktop-log-downloads button'))button.click()""",
     lambda _:QTimer.singleShot(550,core_catchup))
 def core_catchup():
  js("location.hash='/connectivity'",lambda _:QTimer.singleShot(250,lambda:read_core_card('core_catchup',core_loss)))
 def read_core_card(key,done):
  js("""JSON.stringify({text:document.querySelector('[data-connection=core] [role=status]').textContent,colour:document.querySelector('[data-connection=core]').className})""",
     lambda value:(results.update({key:json.loads(value)}),done()))
 def core_loss():
  MODE.update(core=False,core_running=True,core_error='Fixture RPC unreachable',catching_up=False)
  js('WallabyDesktop.poll(true)',lambda _:QTimer.singleShot(500,lambda:read_core_card('core_loss',core_recovered)))
 def core_recovered():
  MODE.update(core=True,core_error='',updating=False)
  js('WallabyDesktop.poll(true)',lambda _:QTimer.singleShot(500,lambda:read_core_card('core_recovered',shutdown_order)))
 def shutdown_order():
  js("""JSON.stringify((()=>{let checks=[];
    const card=kind=>document.querySelector('[data-connection='+kind+']');
    const green=kind=>card(kind).classList.contains('connection-green');
    const off=kind=>card(kind).classList.contains('connection-off');
    for(const [first,second] of [['server','core'],['core','server']]){
      WallabyDesktop.finishShutdownView();
      WallabyDesktop.beginShutdownView();
      WallabyDesktop.shutdownProgress({[first]:'stopping'});
      checks.push(green(first)&&green(second)&&card(first).querySelector('[role=switch]').getAttribute('aria-checked')==='false');
      WallabyDesktop.shutdownProgress({[first]:'off',[second]:'stopping'});
      checks.push(off(first)&&green(second));
      WallabyDesktop.shutdownProgress({[second]:'off'});
      checks.push(off(first)&&off(second));
    }
    WallabyDesktop.finishShutdownView();return checks;
  })())""",lambda value:(results.update(shutdown_both_visible_orders=json.loads(value)),finish_offline()))
 def finish_offline():
  MODE.update(core=False,core_desired=False,core_running=False,server=False,server_desired=False,signed_in=False,cached=True)
  js('WallabyDesktop.poll(true)',lambda _:QTimer.singleShot(1000,cached_report))
 def cached_report():
  js("location.hash='/totals'",lambda _:QTimer.singleShot(500,previous_year))
 def previous_year():
  js("document.querySelector('[aria-label=\"Previous financial year\"]').click()",lambda _:QTimer.singleShot(300,cache_result))
 def cache_result():
  js("JSON.stringify({toolbar:document.querySelector('.year-report-toolbar').textContent,page:document.querySelector('#page-name').textContent})",done)
 def done(value):
  results['offline_report']=json.loads(value);results['console_errors']=ERRORS;results['download_names']=DOWNLOADS
  (output/'ui-results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results),flush=True);app.quit()
 def verify_authorise():
  assert all(results['signer_review_survives_parent_and_worker_polls'].values()),results
  assert SIGN_ATTEMPTS==[{'id':'fixture-sign','action':'partial','fee_ack':False}]*3
  assert all(results[key] for key in ('authorise_starts_red','authorise_failure_and_click_away','authorise_timeout_and_backdrop',
   'authorise_success_green','authorise_green_survives_navigation','authorise_decline_never_green',
   'authorise_no_history_on_relaunch')),results
  if authorise_only:assert results['authorise_signed_in_isolated'],results
  assert not ERRORS,ERRORS

 def layout_start():
  MODE.update(stable_version=True,core=True,core_desired=True,core_running=True,server=True,layout_fixture=True,sign_fixture=True)
  js('WallabyDesktop.poll(true)',lambda _:QTimer.singleShot(600,lambda:layout_route('authorise',layout_wide)))
 def layout_route(route,next_step):
  js("location.hash='/"+route+"'",lambda _:QTimer.singleShot(1550,next_step))
 layout_probe="""(()=>{
  const f=document.querySelector('iframe'), d=f.contentDocument, w=f.contentWindow;
  const version=document.querySelector('#server-version').textContent;
  const active=d.querySelector('main > section[id^="page-"]:not([hidden])');
  const r=f.getBoundingClientRect(), list=d.querySelector('#approval-list');
  const cards=[...list.querySelectorAll('.request-awaiting')].map(x=>x.getBoundingClientRect());
  const style=w.getComputedStyle(list);
  return {heading:document.querySelector('#main h1').textContent,version,
   childHeading:!!active.querySelector('h2')?.getClientRects().length,
   vertical:d.documentElement.scrollHeight<=f.clientHeight+1,
   dimensions:[d.documentElement.scrollHeight,f.clientHeight,d.querySelector('main').offsetHeight],
   horizontal:d.documentElement.scrollWidth<=f.clientWidth+1 && document.documentElement.scrollWidth<=innerWidth,
   fullWidth:r.width===document.querySelector('#main .desktop-page').getBoundingClientRect().width,
   outerScrollable:document.scrollingElement.scrollHeight>innerHeight,
   capped:cards.every(c=>c.width<=260.5), count:cards.length,
   perRow:cards.length?cards.filter(c=>Math.abs(c.top-cards[0].top)<1).length:0,
   queueFlat:style.maxHeight==='none'&&style.overflowY==='visible',
   unfiltered:!d.querySelector('#approval-search,#approval-filter'),
   messageControls:!!d.querySelector('#message-review').getClientRects().length,
   discControls:!![...d.querySelectorAll('#burn-content button')].find(b=>b.textContent==='Refresh archive drives')?.getClientRects().length,
   syncContent:!!d.querySelector('#transfer-content').getClientRects().length};
 })()"""
 def layout_wide():
  view.grab().save(str(output/'Authorise-wide.png'))
  js(layout_probe,lambda value:(results.update(wide=value),layout_narrow()))
 def layout_narrow():
  view.resize(680,750)
  QTimer.singleShot(450,check_narrow)
 def check_narrow():
  js(layout_probe,lambda value:(results.update(narrow=value),scroll_to_review()))
 def scroll_to_review():
  view.grab().save(str(output/'Authorise-narrow.png'))
  js("""(()=>{const f=document.querySelector('iframe'),d=f.contentDocument;
    const card=[...d.querySelectorAll('.request-awaiting')].at(-2);
    card.scrollIntoView({block:'center'});
    window.fixtureCard=card;
    })()""",lambda _:QTimer.singleShot(250,open_scrolled_review))
 def open_scrolled_review():
  js("fixtureCard.click()",lambda _:QTimer.singleShot(500,check_scrolled_review))
 def check_scrolled_review():
  view.grab().save(str(output/'Authorise-scrolled-review.png'))
  js("""(()=>{const f=document.querySelector('iframe'),w=f.contentWindow,d=f.contentDocument;
    const dialog=d.querySelector('#desktop-approval-modal'),r=dialog.getBoundingClientRect();
    const y=f.getBoundingClientRect().top;
    const result={scrolled:window.scrollY>200, modal:dialog.matches(':modal'),
     startsInView:r.top+y>=0&&r.top+y<innerHeight,
     grows:r.height>innerHeight&&w.getComputedStyle(dialog).overflowY==='visible',
     countdownScrolls:w.getComputedStyle(dialog.querySelector('.transaction-review-time')).position==='static',
     diagram:[...dialog.querySelectorAll('.review-payment-flow .edge-amount')].map(x=>x.textContent.trim()),
     focused:dialog.contains(d.activeElement),
     backdrop:w.getComputedStyle(dialog,'::backdrop').backgroundColor,
     sidebar:getComputedStyle(document.querySelector('.sidebar')).filter,
     review:dialog.textContent.includes('Transaction review')};
    dialog.dispatchEvent(new Event('cancel',{cancelable:true}));
    result.dismissed=!dialog.open&&d.activeElement?.dataset.requestId===fixtureCard.dataset.requestId;
    return result;})()""",lambda value:(results.update(scrolledReview=value),layout_route('burn',check_burn)))
 def check_burn():
  js(layout_probe,lambda value:(results.update(burn=value),layout_route('message',check_message)))
 def check_message():
  js(layout_probe,lambda value:(results.update(message=value),layout_route('synchronisation',check_sync)))
 def check_sync():
  js(layout_probe,lambda value:(results.update(sync=value),app.quit()))
 if layout_only:
  QTimer.singleShot(2500,layout_start)
  QTimer.singleShot(35000,app.quit);app.exec();server.shutdown()
  print(json.dumps(results,indent=2),flush=True)
  for key,heading in [('wide','Authorise'),('narrow','Authorise'),('burn','Disc Operations'),
                      ('message','Sign Message'),('sync','Synchronisation')]:
   row=results[key]
   assert row['heading']==heading and row['version']=='Dashboard: Version 1' and not row['childHeading'],row
   assert row['fullWidth'] and row['vertical'] and row['horizontal'],row
  for key in ('wide','narrow'):
   row=results[key]
   assert row['outerScrollable'] and row['capped'] and row['count']==30 and row['queueFlat'] and row['unfiltered'],row
  assert results['wide']['perRow']>=2 and results['narrow']['perRow']==1,results
  assert results['message']['messageControls'] and results['burn']['discControls'] and results['sync']['syncContent'],results
  assert results['scrolledReview']==dict(scrolled=True,modal=True,startsInView=True,grows=True,countdownScrolls=True,
       diagram=['11,000 sats','1,000 sats'],focused=True,
       backdrop='rgba(0, 0, 0, 0)',sidebar='none',review=True,dismissed=True),results
  assert not SIGN_ATTEMPTS and not ERRORS,(SIGN_ATTEMPTS,ERRORS)
  return

 QTimer.singleShot(2500,enable_both if authorise_only else disconnected)
 QTimer.singleShot(135000,app.quit);app.exec();server.shutdown()
 verify_authorise()
 if authorise_only:
  print('Authorise red/green cards, account scope, navigation, rejection, timeout and overlay checks passed.')
  return
 assert set(results.get('disconnected',[]))=={'admin','connectivity'},results
 assert all(results['shutdown_both_visible_orders']),results['shutdown_both_visible_orders']
 assert results['connection_cards']['peerNavigation']==0 and results['connection_cards']['visibleSettings']==0 and results['connection_cards']['peerCards']==2,results
 assert 'connection-off' in results['connection_cards']['core'],results
 assert 'connection-amber' in results['core_waiting']['colour'] and 'Starting up' in results['core_waiting']['text'],results
 assert results['outside_saved'],results
 assert results['server_waiting']=={'text':'Connecting...','colour':'connection-card connection-amber'},results
 assert results['server_connected']=={'text':'Connected','colour':'connection-card connection-green'},results
 assert results['log_section']=='Logs' and results['administration_and_footer_copy'],results
 assert results['offline_log_buttons']==[['Download Client Logs',False,''],['Download Server Logs',True,'Connect to the server for these logs to become available to download']],results
 assert results['address_book']=={'addresses':['latest-address','Receiving address unavailable','watch-address'],'vaultDisabled':True,'watchDisabled':True,'regularEnabled':True,'ownerFilter':False},results
 assert GENERATIONS==['one'],GENERATIONS
 assert results['previous_address']=='older-address' and results['new_address']=='new-address',results
 assert not results['core_passive_open'] and results['core_keyboard'] and results['core_escape'] and results['core_outside'],results
 assert all(results[name] for name in ('core_one_block_stays','core_multiple_blocks_stays','core_catch_up_dismisses','core_offline_stays')),results
 progress=results['progress']
 assert progress['state']=='Updating' and progress['fits'] and not progress['visibleClose'],results
 assert all(text in progress['details'] for text in ('Local History','Requires Rescan','History check found a gap.','A recovery review is available.','Recover node history')),results
 assert [h[0] for h in progress['headings']]==['Connections','Peers'] and progress['headings'][0][1]==progress['headings'][1][1],results
 assert results['failed_card']=={'opens':False},results
 assert results['core_options']=={'inputs':4,'checkboxes':0},results
 assert 'Generate a QR code' in results['pairing_choice'] and 'Receive a QR code' in results['pairing_choice'],results
 assert results['single_user']=={'name':'Only user','icons':7},results
 assert results.get('core',{}).get('cards')==1,results
 assert results.get('multisig',{}).get('dark')==3,results
 assert results['mempool_visual']=={'pendingMarker':True,'fill':True,'startedGreen':True,'centred':True,'stableMined':True,'confirmedMarker':True,
        'actualWeight':'2500000','oldMinedRetained':True,'projectedOnlySplash':True,'reusedMined':True,'andMoved':True,'hidesSource':True},results
 assert results['mempool_playback']['settled'] and results['mempool_playback']['frames']>10,results
 assert results.get('opaque')=='string',results
 assert results['opaque_roundtrip']['matching'] and results['opaque_roundtrip']['wrongRejected'],results
 assert results['server_only']['authorise'] and results['server_only']['builder']=='',results
 assert all(results['both'][name]=='' for name in ('authorise','burn','builder','ownership','fees')),results
 assert results['prelogin']['creationForms']==0,results
 assert results['prelogin_log_buttons']==[['Download Client Logs',False,''],['Download Server Logs',True,'Sign in once on this Desktop to enable trusted Server log downloads while signed out.']],results
 assert results['operations_frame']=={'frames':1,'embedded':True,'sidebar':'none'},results
 assert '2024 - 2025' in results['offline_report']['toolbar'],results
 assert results['carousel']=={'selected':'Alice','birth':'03/03/1993','icons':7},results
 assert results['carousel_previous']=='Zara',results
 assert results['notices_list']=={'text':'Sydney fixture notice','alert':None,'timezone':'Australia/Sydney'},results
 assert results['notices_empty']['text']=='No server notifications.' and not results['notices_empty']['alert'],results
 assert results['notices_error']['alert']=='Could not load server notifications. Fixture notification service error.',results
 assert 'Loading' not in results['notices_error']['text'] and results['notices_recovered']==results['notices_list'],results
 assert results['clients']=={
  'headings':['Dave Laptop','Dave Laptop','Demo Mobile','Offline node','Wallet Laptop'],
  'connectedSeen':False,'offlineSeen':'21/11/2026 01:01:09z','offlineControl':True,'offlineDropdown':False,
  'controls':True,'mobileControls':0,'desktopControls':0,'version':'V1 Build 35','icons':2,
  'mobileNavigation':False,'sidebar':'Clients'},results
 assert all(results[k] for k in ('clients_unchanged','clients_changed','clients_error_keeps_snapshot','clients_legacy')),results
 assert results['bitaroo_cards']=={'labels':['Bitaroo Personal','Bitaroo SMSF'],'cards':2,'personalRed':True,'smsfDisabled':True},results
 assert results['server_badge']=='Dashboard: Version 1 Build 48' and results['log_buttons']==[['Download Client Logs',False],['Download Server Logs',False]] and results['only_log_buttons'],results
 assert results['wallet_tooltips'] and results['wallet_password_incorrect']=='rgb(179, 36, 41)' and results['wallet_password_correct']=='rgb(37, 132, 78)',results
 assert results['mempool_loading_cards']==['LOADING']*6,results
 assert results['mempool_snapshot_states']=={'empty':3,'unavailable':6,'retained':'680000'},results
 metrics=results['mempool_playback']
 assert metrics['foam'] and metrics['ripple'] and 445<=metrics['drain']<=560 and \
  270<=metrics['lowFill']<=410 and 1550<=metrics['highFill']<=1780,metrics
 assert sorted(DOWNLOADS)==['Wallaby_Wallet_Server.log','fixture-laptop_client.log'],DOWNLOADS
 assert results['core_catchup']=={'text':'Connected · Catching up 1 block','colour':'connection-card connection-green'},results
 assert results['core_loss']=={'text':'Fixture RPC unreachable','colour':'connection-card connection-red'},results
 assert results['core_recovered']=={'text':'Connected','colour':'connection-card connection-green'},results
 assert not ERRORS,ERRORS

if __name__=='__main__':main()
