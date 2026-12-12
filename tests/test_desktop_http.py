"""Exercise the actual IPv6 protected HTTP adapter without a production server."""
import http.client,json,tempfile,threading,unittest
from types import SimpleNamespace
from unittest.mock import patch,Mock
from app import Server
from desktop_version import BUILD_LABEL, BUILD, MAJOR
from desktop_http import DesktopState,handler

class HTTPBoundary(unittest.TestCase):
 def setUp(self):
  self.owner=SimpleNamespace(view_token='native-only-header',lock=threading.RLock(),configure=lambda _:None)
  self.state=DesktopState(self.owner)
  with patch('desktop_http.DesktopState',return_value=self.state):kind=handler(self.owner)
  self.server=Server(('::1',0),kind);self.server.token='local-agent-token';self.server.preview=True;self.server.config_lock=threading.Lock()
  threading.Thread(target=self.server.serve_forever,daemon=True).start();self.addCleanup(self.server.server_close);self.addCleanup(self.server.shutdown)
 def request(self,path,body=None,protected=True,token=None,native=None):
  c=http.client.HTTPConnection('::1',self.server.server_port,timeout=5);headers={}
  if protected:headers['X-Wallaby-Protected-View']=self.owner.view_token
  if token:headers['X-Session-Token']=token
  if native:headers['X-Wallaby-Native-View']=native
  if body is not None:headers['Content-Type']='application/json'
  c.request('POST' if body is not None else 'GET',path,json.dumps(body) if body is not None else None,headers);r=c.getresponse();raw=r.read();result=(r.status,dict(r.getheaders()),raw);c.close();return result
 def test_client_log_download_is_local_and_available_without_account(self):
  with patch('desktop_http.socket.gethostname',return_value='../my laptop\r\n/'),patch('desktop_http.broker',return_value={'text':'test client diagnostics'}) as broker,patch.object(self.state,'remote') as remote:
   self.assertEqual(self.request('/desktop/api/client-logs',protected=False)[0],403)
   broker.assert_not_called()
   status,headers,body=self.request('/desktop/api/client-logs')
   self.assertEqual((status,body),(200,b'test client diagnostics'))
   self.assertTrue(headers['Content-Type'].startswith('text/plain'))
   self.assertEqual(headers['Content-Disposition'],'attachment; filename="my-laptop_client.log"')
   broker.assert_called_once_with('export.client_logs')
   remote.assert_not_called()

 def test_signed_out_wallet_server_never_falls_back_to_local_core(self):
  from desktop_device_guest import MEMPOOL, PATH
  self.state.core_connected=True
  with patch('configuration.Config',return_value=SimpleNamespace(values={'enabled':{'dashboard':True}})), \
       patch('protected_memory.enforce'),patch.object(self.state,'guest_request') as remote:
   body={'action':'mempool.guest.snapshot','data':{'refresh':True}}
   remote.return_value={'node_connected':True,'rates':[],'recent_blocks':[],'projected_blocks':[]}
   self.assertEqual(self.request('/desktop/api/local',body,protected=False)[0],403)
   self.assertEqual(self.request('/desktop/api/local',body)[0],200)
   remote.assert_called_once_with(MEMPOOL,{'action':'snapshot'})
   remote.side_effect=ValueError('The Server is unavailable.')
   self.assertEqual(self.request('/desktop/api/local',body)[0],400)
   self.assertEqual(self.request('/wallet-api/'+PATH.removeprefix('/api/')+'/mempool',{'action':'snapshot'})[0],404)
   invalid={'action':'mempool.guest.transaction','data':{'txid':'b'*64+':0'}}
   self.assertEqual(self.request('/desktop/api/local',invalid)[0],400)
   self.assertEqual(remote.call_count,2)

 def test_server_logs_preserve_existing_authorisation_and_plain_text(self):
  with patch.object(self.state,'remote',side_effect=[(401,{'error':'Log in first.'}),(200,b'Server diagnostics')]) as remote:
   self.assertEqual(self.request('/wallet-api/logs',token='prelogin')[0],401)
   status,headers,body=self.request('/wallet-api/logs',token='logged-in')
   self.assertEqual((status,body),(200,b'Server diagnostics'))
   self.assertTrue(headers['Content-Type'].startswith('text/plain'))
   self.assertNotIn('Content-Disposition',headers)
   self.assertEqual(remote.call_args.args[-1],'logged-in')
 def test_log_chooser_offers_default_filename_and_saves_to_edited_path(self):
  from pathlib import Path
  from desktop_exports import save
  from desktop_http import client_log_filename
  self.assertEqual(client_log_filename('wallet-laptop'),'wallet-laptop_client.log')
  self.assertEqual(client_log_filename('.../'),'wallaby_client.log')
  self.assertLessEqual(len(client_log_filename('a'*300)),160)
  with tempfile.TemporaryDirectory() as folder:
   destination=Path(folder)/'edited-diagnostics.log'
   with patch('desktop_exports.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout=str(destination))) as dialog:
    self.assertEqual(save(client_log_filename('wallet-laptop'),b'Example diagnostics'),{'saved':True})
   self.assertTrue(dialog.call_args.args[0][-1].endswith('/wallet-laptop_client.log'))
   self.assertEqual(destination.read_bytes(),b'Example diagnostics')
 def test_nodes_uses_the_servers_connection_flags_without_local_overrides(self):
  authoritative={'nodes':[{'id':'remote','hostname':'wallet-laptop','connected':False},
                          {'id':'other','hostname':'other-laptop','connected':True}]}
  self.state.core_connected=True
  self.state.online=True
  with patch.object(self.state,'remote',return_value=(200,authoritative)) as remote:
   status,_,body=self.request('/wallet-api/nodes',token='signed-in')
   self.assertEqual((status,json.loads(body)),(200,authoritative))
   self.assertEqual(remote.call_args.args[0],'/api/nodes')
 def test_expired_account_capability_response_cannot_change_current_readiness(self):
  from desktop_http import CAPABILITIES_PATH
  server='a'*64
  self.state.server_id=server
  self.state.scope=server+'/'+'b'*32
  self.state.token='current'
  self.state.vault_login=(self.state.scope,self.state.token)
  self.state.online=True
  self.state.workflow_ready=True
  self.state.workflow_auto_send=True
  response=Mock(status=200)
  response.getheader.return_value='application/json'
  response.read.return_value=json.dumps({'protocol':'wallaby-wallet-client','version':1,
    'server_id':server,'node_connected':True,'node_ready_for_builders':False,
    'transaction_workflow_version':2}).encode()
  with patch('desktop_http.require_tunnel'),patch('desktop_http.http.client.HTTPConnection') as connection:
   connection.return_value.getresponse.return_value=response
   with self.assertRaises(ValueError):
    self.state.remote(CAPABILITIES_PATH,token='expired')
   self.assertTrue(self.state.online and self.state.workflow_ready and self.state.workflow_auto_send)
   self.assertEqual(self.state.remote(CAPABILITIES_PATH,token='current')[0],200)
   self.assertFalse(self.state.workflow_ready)
 def test_history_recovery_uses_only_protected_local_plan_and_start(self):
  with patch('secure_bridge.call',return_value={'id':'review-id'}) as worker,patch.object(self.state,'remote') as remote:
   self.assertEqual(self.request('/desktop/api/history.plan',{},protected=False)[0],403)
   self.assertEqual(self.request('/desktop/api/history.start',{'id':'review-id','rpc':'stop'})[0],400)
   worker.assert_not_called()
   self.assertEqual(self.request('/desktop/api/history.plan',{})[0],200)
   worker.assert_called_once_with('recovery.plan')
   self.assertEqual(self.request('/desktop/api/history.start',{'id':'review-id'})[0],200)
   self.assertEqual(worker.call_args.args,('recovery.start','review-id'))
   remote.assert_not_called()
 def test_native_header_is_required_even_for_installed_ui(self):
  self.assertEqual(self.request('/',protected=False)[0],403)
  status,headers,body=self.request('/');self.assertEqual(status,200);self.assertIn(f'Client: Version {MAJOR} Build {BUILD}'.encode(),body);self.assertEqual(headers['Cache-Control'],'no-store');self.assertIn("script-src 'self' 'wasm-unsafe-eval'",headers['Content-Security-Policy'])
  self.assertNotIn(b'https://',body)
 def test_prelogin_account_creation_and_registration_never_reach_server(self):
  with patch.object(self.state,'remote') as remote:
   self.assertEqual(self.request('/wallet-api/users/save',{'name':'Forbidden'})[0],400)
   self.assertEqual(self.request('/wallet-api/auth/start',{'user_id':'a'*32,'mode':'register','request':'opaque-message'})[0],400)
   remote.assert_not_called()
 def test_native_templates_never_reach_server_while_web_templates_are_untouched(self):
  self.state.user={'id':'b'*32};self.state.server_id='a'*64;self.state.token='authenticated';self.state.scope='a'*64+'/'+'b'*32
  self.state.bind_vault();self.state.vault.mode='local'
  with patch('desktop_http.broker',return_value={'id':'c'*32}) as broker,patch.object(self.state,'remote') as remote:
   status,_,raw=self.request('/wallet-api/templates/save',{'name':'Local','diagram':{}},token='authenticated');self.assertEqual(status,200)
   self.assertEqual(broker.call_args.args[0],'templates.save');remote.assert_not_called()
 def test_wrong_session_cannot_access_local_account_templates(self):
  self.state.user={'id':'b'*32};self.state.token='right';self.state.scope='a'*64+'/'+'b'*32
  with patch('desktop_http.broker') as broker:
   self.assertEqual(self.request('/wallet-api/templates',token='wrong')[0],400);broker.assert_not_called()
 def test_local_control_and_remote_data_namespaces_do_not_overlap(self):
  with patch.object(self.state,'remote',return_value=(200,{'ok':True})) as remote,patch('desktop_http.broker') as broker:
   self.request('/wallet-api/settings.save');remote.assert_called_once();broker.assert_not_called()
  self.assertEqual(self.request('/desktop/api/shell',{'command':'bad'})[0],400)

class CredentialHTTPBoundary(unittest.TestCase):
 setUp=HTTPBoundary.setUp
 request=HTTPBoundary.request
 def test_credential_calls_require_native_header_and_never_use_the_remote_api(self):
  with patch.object(self.state,'credentials',return_value={'forgotten':True}) as credentials,patch.object(self.state,'remote') as remote:
   self.assertEqual(self.request('/desktop/api/credential.forget',{},protected=False)[0],403);credentials.assert_not_called()
   self.assertEqual(self.request('/desktop/api/credential.forget',{})[0],200);credentials.assert_called_once_with('forget',{})
   self.assertEqual(self.request('/wallet-api/credential.read',{'user_id':'a'*32})[0],400);remote.assert_not_called()
 def test_logout_deletes_saved_secret_before_contacting_server_even_if_network_fails(self):
  events=[];self.state.user={'id':'b'*32};self.state.scope='a'*64+'/'+ 'b'*32;self.state.token='old';self.state.public_users=[{'id':'b'*32,'name':'Alice'}]
  with patch.object(self.state,'credentials',side_effect=lambda *args:events.append('forgotten')),patch.object(self.state,'remote',side_effect=lambda *args,**kwargs:(_ for _ in ()).throw(ValueError('Offline'))):
   self.assertEqual(self.request('/wallet-api/logout',{})[0],200)
  self.assertEqual(events,['forgotten']);self.assertIsNone(self.state.user);self.assertIsNone(self.state.token);self.assertIsNone(self.state.scope)
 def test_peer_control_is_local_and_available_without_core_connection(self):
  with patch('secure_bridge.call',return_value={'pairs':[]}) as worker,patch.object(self.state,'remote') as remote:
   self.assertEqual(self.request('/desktop/api/peer',{'action':'status','data':{}})[0],200)
   worker.assert_called_once_with('peers.action','status',{},timeout=25);remote.assert_not_called()

 def test_guest_mempool_uses_only_protected_local_actions(self):
  request={'action':'mempool.guest.transaction','data':{'txid':'a'*64}}
  self.owner.ops=SimpleNamespace(core=object())
  with patch.object(self.state,'remote') as remote, patch('protected_memory.enforce'), \
      patch('desktop_mempool.transaction',return_value={'available':True}) as local:
   self.assertEqual(self.request('/desktop/api/local',request,protected=False)[0],403)
   self.assertEqual(self.request('/desktop/api/local',request)[0],400)
   self.state.core_connected=True
   self.assertEqual(self.request('/desktop/api/local',request)[0],200)
   self.state.user='signed-in-fixture'
   self.assertEqual(self.request('/desktop/api/local',request)[0],400)
   local.assert_called_once_with(self.owner.ops.core,'a'*64)
   remote.assert_not_called()

 def test_bitaroo_sync_is_owner_scoped_and_credential_free_on_return(self):
  from desktop_bitaroo_sync import PATH
  url='/desktop/api/bitaroo.sync'
  self.state.scope='a'*64+'/'+'b'*32
  self.state.token='verified'
  self.state.vault_login=(self.state.scope,'verified')
  snapshot={'accounts':{'personal':{'status':'green','configured':True,'ready':True,'enabled':True,
              'message':'Recent trade history synced.','api_key':'should never be projected'},
              'smsf':{'status':'disabled','message':'Not applicable','ready':False,'enabled':False}},
            'activity':{'active':True,'phase':'Checking statement coverage', 'lines':['Bitaroo sync started']}}
  with patch.object(self.state,'remote',return_value=(200,snapshot)) as remote:
   self.assertEqual(self.request(url,protected=False,token='verified')[0],403)
   self.assertEqual(self.request(url,token='wrong')[0],400)
   self.assertEqual(self.request(url,{'kind':'personal','owner':'other','api_key':'fixture'},token='verified')[0],400)
   self.assertEqual(self.request('/wallet-api/bitaroo/sync',{'kind':'personal'},token='verified')[0],404)
   self.assertEqual(self.request('/wallet-api/statements/upload/bitaroo_user_other',{},token='verified')[0],404)
   remote.assert_not_called()
   code,_,raw=self.request(url,token='verified')
   self.assertEqual(code,200)
   self.assertNotIn(b'api_key',raw)
   self.assertTrue(json.loads(raw)['accounts']['personal']['ready'])
   self.assertTrue(json.loads(raw)['activity']['active'])
   remote.assert_called_once_with(PATH,None,'GET',token='verified')
   payload={'kind':'smsf','api_key':'read-only-fixture','timezone':'Australia/Sydney',
            'files':[{'name':'statement.pdf','base64':'JVBERg=='}]}
   code,_,raw=self.request(url,payload,token='verified')
   self.assertEqual(code,200)
   self.assertNotIn(b'read-only-fixture',raw)
   self.assertNotIn(b'JVBERg==',raw)
   self.assertEqual(json.loads(remote.call_args.args[1]),payload)

 def test_bitaroo_sync_transport_error_and_account_switch_are_non_sensitive(self):
  self.state.scope='a'*64+'/'+'b'*32
  self.state.token='verified'
  self.state.vault_login=(self.state.scope,'verified')
  url='/desktop/api/bitaroo.sync'
  payload={'kind':'personal','api_key':'read-only-fixture'}
  with patch.object(self.state,'remote',side_effect=ValueError('read-only-fixture')):
   code,_,raw=self.request(url,payload,token='verified')
   self.assertEqual(code,503)
   self.assertNotIn(b'read-only-fixture',raw)
  def switch(*_,**__):
   self.state.scope='another'
   return 200,{'accounts':{}}
  with patch.object(self.state,'remote',side_effect=switch):
   self.assertEqual(self.request(url,payload,token='verified')[0],409)

 def test_removed_bitaroo_api_does_not_reach_server(self):
  with patch.object(self.state,'remote') as remote:
   for operation in ('status','save','delete','export','local-export'):
    self.assertEqual(self.request('/desktop/api/bitaroo.'+operation,{'account':'personal'})[0],404)
   for endpoint in ('credentials','export'):
    self.assertEqual(self.request('/wallet-api/client/v1/bitaroo/'+endpoint,{})[0],404)
   remote.assert_not_called()


class NoCoreStartup(unittest.TestCase):
 def test_disconnected_client_does_not_probe_even_an_installed_core(self):
  from desktop_http import DesktopState
  with patch('configuration.Config',return_value=SimpleNamespace(values={'cookie':'','rpc_port':8332})),patch('configuration.discover_cookie',return_value=None),patch('desktop_http.broker',return_value={'core_enabled':False}),patch('node_client.Core',side_effect=AssertionError('Core probe must be optional')):
   self.assertFalse(DesktopState(None).public()['core'])
 def test_server_only_start_never_requires_bitcoin_core(self):
  from secure_bridge import start
  from worker_upgrade import VERSION,PROTOCOL
  from pathlib import Path
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);(root/'preview_identity').write_text('test identity placeholder')
   config=SimpleNamespace(root=root)
   with patch('capabilities.require_node',side_effect=AssertionError('Core must be optional')),patch('configuration.Config',return_value=config),patch('secure_bridge.call',return_value={'worker_version':VERSION,'worker_protocol':PROTOCOL}),patch('secure_bridge.subprocess.run') as process:
    self.assertEqual(start(require_core=False)['worker_version'],VERSION);process.assert_not_called()

if __name__=='__main__':unittest.main()

