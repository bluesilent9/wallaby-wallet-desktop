"""Core card backoff and the local, protected Address Book."""
import unittest
from unittest.mock import Mock,patch

from desktop_chain import ChainStatus
from desktop_addresses import generate,listing
from wallet_ops import rpc

class ChainCard(unittest.TestCase):
 def test_startup_waits_for_cookie_and_rpc_warmup_with_short_retries(self):
  from diagnostics import ConnectionFailure
  status=ChainStatus()
  service={'active':True,'state':'activating','pid':42,'started_at':100}
  settings={'core_enabled':True,'core_service':service}
  chain={'headers':120,'blocks':100,'initialblockdownload':True,'verificationprogress':.75}
  core=Mock()
  core.call.side_effect=[ConnectionFailure('rpc','cookie_missing','Missing test cookie'),{'error':{'code':-28}},{'result':chain}]
  with patch('node_client.Core',return_value=core),patch('desktop_chain.time.monotonic',side_effect=[100,101,102,104,107]):
   self.assertEqual(status.read({'cookie':'/fake/.cookie'},settings),(None,''))
   self.assertTrue(status.starting)
   core.call.assert_not_called()
   service['state']='active'
   for _ in range(3):
    self.assertEqual(status.read({'cookie':'/fake/.cookie'},settings),(None,''))
    self.assertTrue(status.starting)
   result,error=status.read({'cookie':'/fake/.cookie'},settings)
  self.assertEqual(core.call.call_count,3)
  self.assertTrue(result['updating'])
  self.assertEqual(result['remaining'],20)
  self.assertFalse(status.starting)
  self.assertEqual(error,'')

 def test_real_rpc_decimal_strings_do_not_turn_ready_core_red(self):
  from agent_rpc import clean_json,MAX_RESULT_BYTES
  from node_client import decode
  def reply(payload):
   parsed=decode(payload)
   return {'result':clean_json(parsed,MAX_RESULT_BYTES)[0]}
  first=reply(b'{"headers":120,"blocks":100,"initialblockdownload":true,"verificationprogress":0.75}')
  next_sample=reply(b'{"headers":120,"blocks":110,"initialblockdownload":true,"verificationprogress":0.80}')
  bad_eta=reply(b'{"headers":120,"blocks":115,"initialblockdownload":true,"verificationprogress":"not a fraction"}')
  ready=reply(b'{"headers":120,"blocks":120,"initialblockdownload":false,"verificationprogress":1.0}')
  self.assertEqual(first['result']['verificationprogress'],'0.75')
  settings={'core_enabled':True,'core_service':{'active':True,'state':'active','pid':42,'started_at':100}}
  status=ChainStatus()
  core=Mock()
  core.call.side_effect=[first,next_sample,bad_eta,ready]
  with patch('node_client.Core',return_value=core),patch('desktop_chain.time.monotonic',side_effect=[114,134,137,140]):
   results=[status.read({'cookie':'/fake/.cookie'},settings) for _ in range(4)]
  self.assertEqual([error for _,error in results],['','','',''])
  chains=[chain for chain,_ in results]
  self.assertEqual([chain['updating'] for chain in chains],[True,True,True,False])
  self.assertEqual([chain['eta_seconds'] for chain in chains],[None,80,None,None])
  self.assertEqual(core.call.call_count,4)

 def test_transient_startup_transport_error_stays_amber_but_later_drop_is_reported(self):
  from diagnostics import ConnectionFailure
  failure=ConnectionFailure('rpc','transport','Connection closed')
  settings={'core_enabled':True,'core_service':{'active':True,'state':'active','pid':42,'started_at':100}}
  status=ChainStatus()
  core=Mock()
  core.call.side_effect=[failure,{'result':{'headers':20,'blocks':20}},failure]
  with patch('node_client.Core',return_value=core),patch('desktop_chain.time.monotonic',side_effect=[101,104,107]):
   self.assertEqual(status.read({'cookie':'/fake/.cookie'},settings),(None,''))
   self.assertTrue(status.starting)
   self.assertIsNotNone(status.read({'cookie':'/fake/.cookie'},settings)[0])
   self.assertEqual(status.read({'cookie':'/fake/.cookie'},settings),(None,'Connection closed'))
   self.assertFalse(status.starting)

 def test_brief_one_block_catchup_keeps_only_the_connection_indicator_ready(self):
  from diagnostics import ConnectionFailure
  settings={'core_enabled':True,'core_service':{'active':True,'state':'active','pid':42,'started_at':100}}
  status=ChainStatus()
  core=Mock()
  def chain(blocks,headers,initial=False,tip=100000):
   return {'result':{'blocks':blocks,'headers':headers,'initialblockdownload':initial,'time':tip}}
  core.call.side_effect=[
   chain(200,200),chain(200,201),chain(201,201),
   chain(201,202),chain(201,202),chain(201,203),chain(202,203),
   chain(203,203),chain(203,204,initial=True),chain(204,204),chain(204,205,tip=10),
   ConnectionFailure('rpc','refused','RPC unreachable'),chain(205,205),
  ]
  with patch('node_client.Core',return_value=core),patch('desktop_chain.time.time',return_value=100001),patch('desktop_chain.time.monotonic',side_effect=[101,104,107,110,140,143,146,149,152,155,158,161,164]):
   results=[status.read({'cookie':'/fake/.cookie'},settings) for _ in range(13)]
  self.assertEqual([c and c['catching_up'] for c,_ in results],
                   [False,True,False,True,False,False,False,False,False,False,False,None,False])
  self.assertTrue(results[1][0]['updating'])
  self.assertTrue(all(results[index][0]['updating'] for index in (4,5,6,8,10)))
  self.assertEqual(results[11],(None,'RPC unreachable'))
  self.assertEqual(results[12][0]['remaining'],0)

 def test_missing_cookie_after_startup_is_reported_and_retries_once_a_minute(self):
  from diagnostics import ConnectionFailure
  status=ChainStatus()
  settings={'core_enabled':True,'core_service':{'active':True,'state':'active','pid':42,'started_at':100}}
  core=Mock()
  core.call.side_effect=ConnectionFailure('rpc','cookie_missing','Missing test cookie')
  with patch('node_client.Core',return_value=core),patch('desktop_chain.time.monotonic',side_effect=[221,280,281]):
   for _ in range(3):
    self.assertEqual(status.read({'cookie':'/fake/.cookie'},settings),(None,'Missing test cookie'))
    self.assertFalse(status.starting)
  self.assertEqual(core.call.call_count,2)

class LocalAddresses(unittest.TestCase):
 def test_latest_received_and_generation_exclude_extinct_and_internal_wallets(self):
  from regtest_support import Regtest
  fixture=Regtest();self.addCleanup(fixture.close);core=fixture.core
  for wallet in ('Daily','Extinct Watch','.wallaby-history-'+'f'*24):
   rpc(core,'createwallet',[wallet])
  rpc(core,'createwallet',['Funding'])
  funding=rpc(core,'getnewaddress',[],'Funding')
  rpc(core,'generatetoaddress',[101,funding])
  older=rpc(core,'getnewaddress',[],'Daily')
  rpc(core,'sendtoaddress',[older,1],'Funding')
  rpc(core,'generatetoaddress',[1,funding])
  newer=rpc(core,'getnewaddress',[],'Daily')
  rpc(core,'sendtoaddress',[newer,1],'Funding')
  unused=rpc(core,'getnewaddress',[],'Daily')
  rows=listing(core)
  self.assertEqual(rows['errors'],[])
  self.assertEqual([row['name'] for row in rows['entries']],['Daily','Funding'])
  entry=rows['entries'][0]
  self.assertEqual([r['address'] for r in entry['addresses']],[newer])
  self.assertEqual([r['address'] for r in entry['address_history']],[older])
  self.assertNotIn(unused,entry['confirmed_addresses'])
  self.assertTrue(entry['can_generate'])
  self.assertNotIn(generate(core,'Daily')['address'],(older,newer,unused))
  with self.assertRaises(ValueError):generate(core,'Extinct Watch')
 def test_watch_only_policy_with_active_standard_descriptors_cannot_generate(self):
  from desktop_addresses import facts
  descriptor={'descriptors':[{'active':True,'internal':False,'desc':'test-public-descriptor'}]}
  with patch('desktop_addresses.rpc',return_value=descriptor),patch('desktop_addresses.is_standard',return_value=True),patch('wallet_traits.policy_traits',return_value={'vault':False}):
   for watch in (True,False):
    with patch('desktop_addresses.local_traits',return_value={'watch':watch,'vault':False}):
     self.assertEqual(facts(Mock(),'Wallet')[1],not watch)
 def test_vault_generation_stops_before_rpc_mutation(self):
  with patch('desktop_addresses.rpc',return_value=['Vault']) as core_rpc,patch('desktop_addresses.facts',return_value=({'vault':True},False)):
   with self.assertRaisesRegex(ValueError,'wallet policy'):generate(Mock(),'Vault')
  self.assertEqual(core_rpc.call_args.args[1],'listwallets')

class Shutdown(unittest.TestCase):
 def test_protected_viewer_lives_until_core_and_connections_stop(self):
  import contextlib
  from desktop_connections import shutdown
  events=[]
  def call(method,**kwargs):
   events.append(method)
   return {'ok':True}
  with patch('node_lifecycle.control_lock',return_value=contextlib.nullcontext(True)),patch('secure_bridge.call',side_effect=call),patch('secure_bridge.stop',side_effect=lambda:events.append('protected stopped')),patch('desktop_connections.close_session',side_effect=lambda:events.append('connections and Core stopped')),patch('subprocess.Popen') as process:
   self.assertEqual(shutdown(),{'closed':True})
  self.assertEqual(events,['service_status','ui.request_close','connections and Core stopped','protected stopped'])
  process.assert_not_called()

 def test_service_failure_keeps_protected_viewer_available_for_retry(self):
  import contextlib
  from desktop_connections import shutdown
  with patch('node_lifecycle.control_lock',return_value=contextlib.nullcontext(True)),patch('secure_bridge.call',return_value={'ok':True}),patch('secure_bridge.stop') as stop,patch('desktop_connections.close_session',side_effect=ValueError('Core is still shutting down')):
   with self.assertRaisesRegex(ValueError,'Core is still shutting down'):shutdown()
  stop.assert_not_called()

 def test_core_shutdown_waits_for_clean_exit_and_signals_main_only(self):
  from desktop_core_service import control
  running={'active':True,'state':'active','pid':42}
  stopped={'active':False,'state':'inactive','pid':0,'result':'success'}
  with patch('desktop_core_service.status',side_effect=[running,running,stopped]),patch('desktop_core_service.run') as run,patch('desktop_core_service.time.sleep') as sleep:
   self.assertEqual(control('stop',wait=True),stopped)
  run.assert_called_once_with('--kill-whom=main','--signal=SIGTERM','kill','wallaby-wallet-bitcoin.service')
  sleep.assert_called_once_with(1)
