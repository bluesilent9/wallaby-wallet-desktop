"""Desktop trust boundary, persistence and pruning regressions."""
import hashlib,json,os,shlex,socket,subprocess,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from desktop_broker import Broker
from desktop_core_service import unit_text,control
from desktop_templates import TemplateStore

class Persistence(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name);self.patch=patch.dict(os.environ,{'XDG_DATA_HOME':str(self.base),'XDG_CONFIG_HOME':str(self.base/'cfg')});self.patch.start();self.addCleanup(self.patch.stop);self.broker=Broker();self.scope='a'*64+'/'+'b'*32
 def diagram(self):return {'nodes':[{'id':'network-fee','x':0,'y':0}],'edges':[]}
 def test_templates_live_only_on_client_are_scoped_and_revisions_are_checked(self):
  row=self.broker.dispatch('templates.save',{'scope':self.scope,'value':{'name':'Plan','diagram':self.diagram()}})
  self.assertEqual(len(self.broker.dispatch('templates.list',{'scope':self.scope})['templates']),1)
  self.assertEqual(self.broker.dispatch('templates.list',{'scope':'c'*64+'/'+'b'*32})['templates'],[])
  with self.assertRaises(ValueError):self.broker.dispatch('templates.save',{'scope':self.scope,'value':{'id':row['id'],'revision':0,'name':'Changed','diagram':self.diagram()}})
  with self.assertRaises(ValueError):self.broker.dispatch('templates.read',{'scope':self.scope,'id':'../config'})
  with self.assertRaises(ValueError):self.broker.dispatch('templates.list',{'scope':'../../escape'})
 def test_latest_report_overwrites_atomically_and_can_be_opened_offline(self):
  for year in ('2024-25','2025-26'):
   self.broker.dispatch('report.save',{'scope':self.scope,'value':{'financial_year':year,'owner_id':'b'*32,'events':[],'annual_reports':{}}})
  value=self.broker.dispatch('report.read',{'scope':None});self.assertEqual(value['financial_year'],'2025-26')
  files=list(self.base.rglob('latest-cgt.json'));self.assertEqual(len(files),1);self.assertEqual(files[0].stat().st_mode&0o777,0o600)
  self.assertIsNone(self.broker.dispatch('report.read',{'scope':'d'*64+'/'+'b'*32}))
 def test_no_unlisted_command_or_wallet_write_can_cross_public_broker(self):
  for operation in ('wallet.sign','wallet.delete','shell','rpc','write_file'):
   with self.assertRaises(ValueError):self.broker.dispatch(operation,{'path':'/tmp/file','method':'walletpassphrase'})

class CoreService(unittest.TestCase):
 def fixture(self):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);base=Path(temp.name);binary=base/'bitcoind';binary.write_text('#!/bin/sh\nexit 0\n');binary.chmod(0o700);conf=base/'custom.conf';conf.write_text('prune=900\n');settings=base/'custom-settings.json';settings.write_text('{"prune":"1234"}');return {'executable':str(binary),'datadir':str(base)}
 def test_startup_preserves_default_pruning_files(self):
  data=self.fixture();base=Path(data['datadir']);conf=base/'bitcoin.conf';settings=base/'settings.json';conf.write_text('prune=700\n');settings.write_text('{"prune":"1234"}')
  before=[p.read_bytes() for p in (conf,settings)];text=unit_text(data)
  for option in ('-conf=','-settings=','-prune','-nosettings','-reindex','WantedBy='):self.assertNotIn(option,text)
  self.assertIn('-server=1',text)
  self.assertEqual(before,[p.read_bytes() for p in (conf,settings)])
 def test_existing_core_is_not_started_again_or_stopped_outside_managed_unit(self):
  with patch('desktop_core_service.status',return_value={'installed':True,'active':False}),patch('desktop_core_service.other_core',return_value=True),patch('desktop_core_service.run') as run:
   with self.assertRaisesRegex(ValueError,'already running'):control('start')
   run.assert_not_called()
  with patch('desktop_core_service.status',return_value={'installed':True,'active':True,'state':'active','pid':15}),patch('desktop_core_service.run') as run:
   control('stop');run.assert_called_once_with('--kill-whom=main','--signal=SIGTERM','kill','wallaby-wallet-bitcoin.service')
 def test_unit_arguments_cannot_inject_shell_or_systemd_directives(self):
  data=self.fixture();data['datadir']+='\nExecStart=/bin/sh'
  with self.assertRaises(ValueError):unit_text(data)
  from desktop_core_service import quote
  self.assertEqual(quote('/tmp/100%/$HOME/"value"'),'"/tmp/100%%/$HOME/\\"value\\""')

class LocalRequests(unittest.TestCase):
 def test_remote_empty_snapshots_cannot_withdraw_local_archive_or_rename(self):
  from approval_store import Store
  from archive_requests import snapshot as archive_snapshot
  from rename_requests import snapshot as rename_snapshot
  with tempfile.TemporaryDirectory() as folder:
   store=Store(folder);keys=['1'*64,'2'*64]
   with store.edit() as saved:
    saved['desktop_local_requests']=keys
    for key,kind in zip(keys,('archive_wallet','wallet_rename')):saved['pending'][key]={'proposal':{'kind':kind},'state':'pending'}
   for kind,fn in [('wallet_archive_queue',archive_snapshot),('wallet_rename_queue',rename_snapshot)]:fn(store,{'kind':kind,'version':1,'queue_id':'3'*64,'revision':1,'requests':[]})
   self.assertEqual(set(store.read()['pending']),set(keys))
 def test_local_outcomes_never_enter_server_delivery_outbox(self):
  from approval_store import Store,digest
  from archive_requests import result as archive_result
  from rename_requests import result as rename_result
  with tempfile.TemporaryDirectory() as folder:
   store=Store(folder);archive={'request_id':'a'*64};rename={'request_id':'b'*64,'rename_id':'c'*64}
   with store.edit() as saved:saved['desktop_local_requests']=[digest(archive),digest(rename)]
   archive_result(store,archive,'complete');rename_result(store,rename,'complete');self.assertEqual(store.read()['outbox'],{})

class ServerAdapter(unittest.TestCase):
 def setUp(self):
  gate=patch('desktop_http.require_tunnel');gate.start();self.addCleanup(gate.stop)
 def test_no_api_request_is_sent_without_the_configured_ssh_generation(self):
  from desktop_http import DesktopState
  with patch('desktop_http.require_tunnel',side_effect=ValueError('SSH not ready')),patch('desktop_http.http.client.HTTPConnection') as connection:
   with self.assertRaises(ValueError):DesktopState(None).remote('/api/family')
   connection.assert_not_called()
 def test_server_html_and_redirects_are_never_returned_as_ui(self):
  from desktop_http import DesktopState
  for kind,status in [('text/html',200),('text/html',302)]:
   response=SimpleNamespace(status=status,getheader=lambda *args:kind,read=lambda _:b'<script>steal()</script>')
   connection=SimpleNamespace(request=lambda *a,**k:None,getresponse=lambda:response,close=lambda:None)
   with patch('desktop_http.http.client.HTTPConnection',return_value=connection):
    with self.assertRaises(ValueError):DesktopState(None).remote('/api/family')
 def test_server_cannot_redirect_data_connection_or_choose_url(self):
  from desktop_http import DesktopState
  for path in ('https://evil.example/api/family','//evil/api/family','/assets/app.js','/api/family\r\nHost: evil'):
   with self.assertRaises(ValueError):DesktopState(None).remote(path)
 def test_login_rotates_the_native_adapter_session_and_scopes_storage(self):
  from desktop_http import DesktopState
  state=DesktopState(None);state.server_id='a'*64;state.token='old';state.auth_user_id='b'*32
  payload={'user':{'id':'b'*32},'session_token':'new'}
  response=SimpleNamespace(status=200,getheader=lambda *args:'application/json',read=lambda _:json.dumps(payload).encode())
  connection=SimpleNamespace(request=lambda *a,**k:None,getresponse=lambda:response,close=lambda:None)
  with patch('desktop_http.require_tunnel'),patch('desktop_http.http.client.HTTPConnection',return_value=connection):state.remote('/api/auth/finish',b'{}','POST',token='old')
  self.assertEqual(state.token,'new');self.assertEqual(state.scope,'a'*64+'/'+'b'*32)

class PublicExports(unittest.TestCase):
 def test_report_data_cannot_inject_executable_html_into_local_export(self):
  from desktop_exports import report_html
  payload={'financial_year':'2025-26','events':[],'owner_name':'</script><script>window.stolen=true</script>'}
  raw=report_html(payload).decode();self.assertIn('id="report-data"',raw);self.assertNotIn(payload['owner_name'],raw);self.assertIn('\\u003c/script\\u003e',raw);self.assertNotIn('src="/assets/desktop_fetch.js"',raw)
 def test_source_offer_contains_installed_code_and_licenses_not_runtime_data(self):
  import io,zipfile
  from desktop_exports import source_zip
  with zipfile.ZipFile(io.BytesIO(source_zip())) as archive:
   names=archive.namelist();self.assertIn('LICENSE.txt',names);self.assertIn('src/desktop_http.py',names);self.assertIn('wallet/assets/desktop.js',names);self.assertFalse(any('approvals.json' in name or '.cookie' in name for name in names))

class RealLocalRequests(unittest.TestCase):
 def test_core_only_rename_and_archive_use_public_local_proposals(self):
  from regtest_support import Regtest
  from approval_store import Store
  from local_wallets import LocalWallets
  from desktop_local import dispatch
  from wallet_ops import rpc
  node=Regtest();self.addCleanup(node.close);rpc(node.core,'createwallet',{'wallet_name':'Local account'})
  with tempfile.TemporaryDirectory() as folder:
   store=Store(folder);owner=SimpleNamespace(ops=SimpleNamespace(core=node.core),store=store,rename_guard=lambda:None,local_wallets=LocalWallets(node.core,lambda:None))
   with patch('protected_memory.enforce',return_value={}):
    listed=dispatch(owner,'wallets',{});rename=dispatch(owner,'rename',{'wallet':'Local account','new_name':'Local renamed'});archive=dispatch(owner,'archive',{'wallet':'Local account'})
   self.assertEqual(len(listed['wallets'][0]['descriptor_id']),64)
   state=store.read();self.assertEqual(set(state['desktop_local_requests']),{rename['id'],archive['id']});self.assertEqual(state['outbox'],{})
   self.assertIn('Local account',rpc(node.core,'listwallets'));self.assertNotIn('Local renamed',rpc(node.core,'listwallets'))
   from agent_rpc import PRIVATE
   self.assertIsNone(PRIVATE.search(json.dumps(state)))

if __name__=='__main__':unittest.main()
