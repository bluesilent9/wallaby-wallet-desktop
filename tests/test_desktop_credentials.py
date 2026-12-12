"""Remembered logins: real private D-Bus transport, no production secrets."""
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from desktop_credentials import Credentials,endpoint
from desktop_http import DesktopState

class CredentialBoundary(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory(prefix='wallaby-keyring-test-');cls.base=Path(cls.temp.name)
  config=cls.base/'busconfig.xml';config.write_text('<busconfig><type>session</type><listen>unix:path='+str(cls.base/'bus')+'</listen><apparmor mode="disabled"/><policy context="default"><allow own="*"/><allow send_destination="*"/><allow receive_sender="*"/></policy></busconfig>')
  cls.daemon=subprocess.Popen(['dbus-daemon','--nofork','--print-address=1','--config-file='+str(config)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
  cls.address=cls.daemon.stdout.readline().strip()
  cls.service=subprocess.Popen(['/usr/bin/python3','-I','-B',str(Path(__file__).with_name('fixture_kwallet.py'))],env={**os.environ,'DBUS_SESSION_BUS_ADDRESS':cls.address},stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  if cls.service.stdout.readline().strip()!='READY':
   cls.daemon.terminate();cls.daemon.communicate(timeout=5)
   raise RuntimeError('Private wallet service failed: '+cls.service.stderr.read())
 @classmethod
 def tearDownClass(cls):
  for process in (cls.service,cls.daemon):
   process.terminate();process.communicate(timeout=5)
  cls.temp.cleanup()
 def setUp(self):
  self.environment=patch.dict(os.environ,{'DBUS_SESSION_BUS_ADDRESS':self.address});self.environment.start();self.addCleanup(self.environment.stop)
  self.config={'hostname':'wallet.example','ssh_user':self.id(),'ssh_port':22,'identity_file':''}
  self.store=Credentials(self.config);self.addCleanup(self.store.delete)
 def test_save_read_delete_via_private_dbus_and_no_local_plaintext_files(self):
  secret='Test-only! 42\nUnicode 🦘'
  self.assertIsNone(self.store.read());self.store.save('a'*64,'b'*32,secret)
  self.assertEqual(self.store.read(),{'server_id':'a'*64,'user_id':'b'*32,'password':secret})
  self.store.delete();self.assertIsNone(self.store.read())
  self.assertEqual(sorted(p.name for p in self.base.iterdir()),['bus','busconfig.xml'])
 def test_different_server_or_ssh_account_cannot_read_the_record(self):
  self.store.save('a'*64,'b'*32,'Test-only!42')
  for changes in ({'hostname':'other.example'},{'ssh_user':'other'},{'ssh_port':2222},{'identity_file':'/tmp/other-key'}):
   self.assertIsNone(Credentials({**self.config,**changes}).read())
 def test_adapter_requires_verified_server_and_exact_authenticated_user_for_save(self):
  state=DesktopState(None)
  with patch('configuration.Config',return_value=Mock(values=self.config)):
   with self.assertRaises(ValueError):state.credentials('save',{'user_id':'b'*32,'password':'Test-only!42'})
   state.user={'id':'b'*32};state.server_id='a'*64
   state.credentials('save',{'user_id':'b'*32,'password':'Test-only!42'})
   self.assertEqual(state.credentials('status',{}),{'user_id':'b'*32})
   with self.assertRaises(ValueError):state.credentials('read',{'user_id':'b'*32})
   state.auth_user_id='b'*32
   self.assertEqual(state.credentials('read',{'user_id':'b'*32}),{'password':'Test-only!42'})
   state.server_id='c'*64;self.assertEqual(state.credentials('read',{'user_id':'b'*32}),{'password':None})
   state.credentials('forget',{});self.assertIsNone(self.store.read())
 def test_status_never_returns_password_and_other_user_cannot_fetch_it(self):
  self.store.save('a'*64,'b'*32,'Test-only!42');state=DesktopState(None);state.server_id='a'*64;state.auth_user_id='c'*32
  with patch('configuration.Config',return_value=Mock(values=self.config)):
   self.assertNotIn('password',state.credentials('status',{}))
   self.assertEqual(state.credentials('read',{'user_id':'c'*32}),{'password':None})
 def test_credential_arguments_cannot_choose_arbitrary_wallet_paths_or_commands(self):
  self.assertEqual(len(self.store.key),64)
  with self.assertRaises(ValueError):self.store.save('not-identity','b'*32,'Test-only!42')
