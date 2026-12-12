"""Connection intent survives temporary shutdown; Core is never login-autostarted."""
import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from desktop_connections import preferences,remember,server,core,open_session,close_session
from configuration import Config

class Connections(unittest.TestCase):
 def setUp(self):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
  env=patch.dict(os.environ,{'XDG_CONFIG_HOME':str(self.root/'config'),'XDG_DATA_HOME':str(self.root/'data')});env.start();self.addCleanup(env.stop)
  self.enterContext(patch('runtime.runtime_dir',return_value=self.root/'runtime'))
  self.defaults={'executable':'/usr/bin/bitcoind','datadir':str(self.root/'bitcoin')}
  self.configure=self.enterContext(patch('desktop_core_service.configure',side_effect=lambda data:data))
  self.enterContext(patch('desktop_core_service.status',return_value={'active':False,'installed':False}))
  self.enterContext(patch('desktop_core_service.settings',wraps=__import__('desktop_core_service').settings))
  config=Config();v=config.values;v['hostname']='wallet.example';config.save(v)
 def apply(self,c,v):c.save(v)
 def test_first_explicit_core_start_uses_the_defaults_without_opening_settings(self):
  from desktop_broker import data_root
  from desktop_core_service import settings
  config=Config();values=config.values;values['enabled']['node']=True
  config.save(values)  # A legacy Agent setting is not a Desktop start request.
  path=data_root()/'core-service.json'
  default=settings(path,config.values.get('cookie'))
  with patch('desktop_core_service.control') as ctl:
   open_session();ctl.assert_not_called();self.configure.assert_not_called()
   core(True)
  self.configure.assert_called_once_with(default)
  ctl.assert_called_once_with('start')
  self.assertEqual(json.loads(path.read_text()),default)
 def test_close_stops_managed_core_and_server_but_preserves_both_on_choices(self):
  remember(core_enabled=True,server_enabled=True)
  with patch('runtime.apply_config',side_effect=self.apply),patch('desktop_core_service.status',return_value={'active':True}),patch('desktop_core_service.control') as ctl:
   server(True,False);close_session()
  self.assertFalse(Config().values['enabled']['dashboard']);self.assertFalse(Config().values['enabled']['node'])
  self.assertEqual(preferences(),{'core_enabled':True,'server_enabled':True});ctl.assert_called_once_with('stop',wait=True)
 def test_connected_shutdown_never_opens_ip_socket_in_unix_only_broker(self):
  remember(core_enabled=False,server_enabled=True)
  with patch('runtime.apply_config',side_effect=self.apply),patch('runtime.read_status', return_value={'tunnel':True}),patch('socket.socket',side_effect=OSError(97,'Address family not supported')) as socket,patch('desktop_connections.ipv6_forward_listening',side_effect=[True,False]) as listening:
   server(True,False);self.assertEqual(close_session(),{'closed':True})
  socket.assert_not_called();self.assertEqual(listening.call_count,2)
  self.assertTrue(preferences()['server_enabled'])

 def test_listener_check_ignores_time_wait_and_reports_loopback_listener(self):
  from desktop_connections import ipv6_forward_listening
  import sys
  listener='00'*12+int(1).to_bytes(4,sys.byteorder).hex().upper()
  f=self.root/'tcp6';header='sl  local_address rem_address st\n'
  line=f' 0: {listener}:9827 0000:0000 '
  f.write_text(header+line+'06\n');self.assertFalse(ipv6_forward_listening(38951,f))
  f.write_text(header+line+'0A\n');self.assertTrue(ipv6_forward_listening(38951,f))
  self.assertFalse(ipv6_forward_listening(12345,f))

 def test_shutdown_reports_each_confirmed_transition_without_rewriting_intent(self):
  remember(core_enabled=True,server_enabled=False)
  events=[]
  def emit(name,state):events.append((name,state))
  def stop_core(action,wait):
   self.assertEqual((action,wait),('stop',True))
   self.assertEqual(events,[('server','stopping'),('server','off'),('core','stopping')])
  with patch('runtime.apply_config',side_effect=self.apply),patch('desktop_core_service.status',return_value={'active':True}),patch('desktop_core_service.control',side_effect=stop_core):
   close_session(emit)
  self.assertEqual(events[-1],('core','off'))
  self.assertEqual(preferences(),{'core_enabled':True,'server_enabled':False})

 def test_already_inactive_core_is_never_stopped(self):
  events=[]
  with patch('runtime.apply_config',side_effect=self.apply),patch('desktop_core_service.control') as control:
   close_session(lambda service,phase:events.append((service,phase)))
  control.assert_not_called()
  self.assertEqual(events,[('server','stopping'),('server','off'),('core','off')])
 def test_open_restores_choices_after_window_is_open_without_changing_intent(self):
  remember(core_enabled=True,server_enabled=True)
  with patch('runtime.apply_config',side_effect=self.apply),patch('desktop_core_service.status',return_value={'active':False,'installed':False}),patch('desktop_core_service.control') as ctl:
   self.assertEqual(open_session(),{'errors':{}})
  ctl.assert_called_once_with('start');self.assertTrue(Config().values['enabled']['dashboard']);self.assertTrue(preferences()['core_enabled'])
 def test_registration_is_automatic_in_either_toggle_order(self):
  for first,second in ((server,core),(core,server)):
   with self.subTest(first=first.__name__):
    remember(core_enabled=False,server_enabled=False)
    with patch('runtime.apply_config',side_effect=self.apply),patch('desktop_core_service.control'):
     first(True)
     self.assertFalse(Config().values['enabled']['node'])
     second(True)
     self.assertTrue(Config().values['enabled']['node'])
     core(False)
     self.assertFalse(Config().values['enabled']['node'])
     self.assertTrue(Config().values['enabled']['dashboard'])
     server(False)

 def test_upgrade_discards_legacy_sharing_switch_and_registers(self):
  from desktop_broker import atomic,data_root
  path=data_root()/'connections.json'
  atomic(path,{'core_enabled':True,'server_enabled':True,'share_enabled':False})
  with patch('runtime.apply_config',side_effect=self.apply),patch('desktop_core_service.status',return_value={'active':False,'installed':False}),patch('desktop_core_service.control'):
   self.assertEqual(open_session(),{'errors':{}})
   self.assertTrue(Config().values['enabled']['node'])
   self.assertEqual(json.loads(path.read_text()),{'core_enabled':True,'server_enabled':True})
   server(False)
   self.assertFalse(Config().values['enabled']['node'])
   self.assertTrue(preferences()['core_enabled'])
 def test_bad_legacy_core_path_does_not_block_server_only_startup(self):
  from desktop_broker import atomic,data_root
  atomic(data_root()/'core-service.json',{'executable':'/does/not/exist','datadir':'/missing','autostart':True})
  remember(core_enabled=False,server_enabled=True)
  with patch('runtime.apply_config',side_effect=self.apply),patch('desktop_core_service.status',return_value={'installed':False}),patch('desktop_core_service.configure',side_effect=AssertionError('Core must stay optional')):
   self.assertEqual(open_session(),{'errors':{}})
  self.assertTrue(Config().values['enabled']['dashboard'])
 def test_deliberate_off_stays_off_and_failed_start_stays_on_for_retry(self):
  remember(core_enabled=False,server_enabled=False)
  with patch('desktop_core_service.status',return_value={'installed':False}),patch('desktop_core_service.control') as ctl:
   open_session();ctl.assert_not_called()
  with patch('desktop_core_service.control',side_effect=ValueError('Service not configured')):
   with self.assertRaises(ValueError):core(True)
  self.assertTrue(preferences()['core_enabled'])
 def test_old_autostart_settings_are_migrated_to_default_files_and_disabled(self):
  from desktop_broker import atomic,data_root
  atomic(data_root()/'core-service.json',{'executable':'/usr/bin/bitcoind','datadir':'/tmp/node','autostart':True,'config_file':'/tmp/old.conf','settings_file':'/tmp/old.json'})
  expected={'executable':'/usr/bin/bitcoind','datadir':'/tmp/node'}
  with patch('desktop_core_service.status',return_value={'active':False,'installed':True}),patch('desktop_core_service.run') as run,patch('desktop_core_service.configure',return_value=expected) as configure:
   open_session()
  run.assert_called_once_with('disable','wallaby-wallet-bitcoin.service');configure.assert_not_called()
  self.assertEqual(json.loads((data_root()/'core-service.json').read_text()),expected)
 def test_disabling_core_stops_sharing_and_keeps_server_choice(self):
  remember(core_enabled=True,server_enabled=True)
  with patch('runtime.apply_config',side_effect=self.apply),patch('desktop_core_service.control') as ctl:
   server(True,False);core(False)
  ctl.assert_called_once_with('stop');self.assertFalse(Config().values['enabled']['node']);self.assertTrue(Config().values['enabled']['dashboard']);self.assertFalse(preferences()['core_enabled']);self.assertTrue(preferences()['server_enabled'])
 def test_every_fresh_core_start_uses_default_only_settings_after_upgrade(self):
  from desktop_broker import atomic,data_root
  atomic(data_root()/'core-service.json',{'executable':'/usr/bin/bitcoind','datadir':'/tmp/node','autostart':True,'config_file':'/tmp/old.conf','settings_file':'/tmp/old.json'})
  expected={'executable':'/usr/bin/bitcoind','datadir':'/tmp/node'}
  with patch('desktop_core_service.status',return_value={'active':False}),patch('desktop_core_service.configure',return_value=expected) as configure,patch('desktop_core_service.control') as control:
   core(True)
  configure.assert_called_once_with(expected);control.assert_called_once_with('start')
 def test_no_legacy_core_launch_options_are_accepted(self):
  from desktop_core_service import validate
  for option in ('autostart','config_file','settings_file'):
   with self.subTest(option=option),self.assertRaises(ValueError):validate({'executable':'/usr/bin/bitcoind','datadir':'/tmp',option:False})
 def test_cleanup_stops_app_connections_only_after_protected_cleanup_confirms(self):
  from node_lifecycle import Lifecycle
  from runtime import runtime_dir
  l=Lifecycle();l.desktop_cleanup=True;events=[]
  with patch('secure_bridge.stop',side_effect=lambda:events.append('protected stopped')),patch('desktop_broker.call',side_effect=lambda action:events.append(action)),patch('runtime.write_status'),patch('runtime.runtime_dir',return_value=self.root):l.clean()
  self.assertEqual(events,['protected stopped','session.close'])
 def test_launcher_replaces_old_broker_before_using_new_session_operations(self):
  import desktop_start
  from desktop_broker import VERSION
  calls=[];health=iter([ValueError('Unsupported desktop storage operation.'),{'version':VERSION}])
  def broker(action):
   calls.append(action)
   if action=='health':
    value=next(health)
    if isinstance(value,Exception):raise value
    return value
   return {}
  with patch.dict(os.environ),patch('runtime.ensure_current_monitor'),patch('desktop_start.subprocess.run') as run,patch('desktop_broker.call',side_effect=broker),patch('secure_bridge.start'),patch('secure_bridge.call'),patch('sys.argv',['wallaby-wallet-desktop']):desktop_start.main()
  self.assertTrue(any(call.args[0]==['systemctl','--user','restart','wallaby-wallet-desktop-broker.service'] for call in run.call_args_list))
  self.assertEqual(calls,['health','health','settings','session.open'])

class AlwaysConnectedPeers(unittest.TestCase):
 def test_desktop_reenables_legacy_disabled_peers_without_core_or_server_calls(self):
  import threading
  from types import SimpleNamespace
  from direct_peers import Direct
  saved={'revision':0,'pairs':{'a'*64:{'direct_enabled':False}}};storage=Mock();storage.read.return_value=saved
  peers=SimpleNamespace(lock=threading.RLock(),persistence=storage,channels={})
  direct=Direct(peers,addresses=lambda:[]);direct.always_connect=lambda:True;direct.tick()
  self.assertEqual(direct.disabled,set());self.assertTrue(saved['pairs']['a'*64]['direct_enabled']);storage.commit.assert_called_once()
 def test_legacy_non_desktop_controller_keeps_existing_disabled_choice(self):
  import threading
  from types import SimpleNamespace
  from direct_peers import Direct
  storage=Mock();storage.read.return_value={'revision':0,'pairs':{'a'*64:{'direct_enabled':False}}}
  peers=SimpleNamespace(lock=threading.RLock(),persistence=storage,channels={})
  direct=Direct(peers,addresses=lambda:[]);direct.tick()
  self.assertEqual(direct.disabled,{'a'*64});storage.commit.assert_not_called()
