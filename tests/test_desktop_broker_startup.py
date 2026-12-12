"""Exercise the actual isolated-mode service entrypoint, not an imported Broker."""
import json,os,socket,stat,struct,subprocess,tempfile,time,unittest
from pathlib import Path
from runpy import run_path

ROOT=Path(__file__).resolve().parents[1]
PACKAGE_VERSION=run_path(str(ROOT/'src/desktop_version.py'))['PACKAGE_VERSION']

class InstalledBrokerStartup(unittest.TestCase):
 def test_isolated_entrypoint_settings_save_and_restart(self):
  with tempfile.TemporaryDirectory(prefix='wallaby-broker-startup-') as folder:
   root=Path(folder)
   env={**os.environ,'HOME':folder,'USER':'wallaby-test','PYTHONPATH':str(root/'untrusted'),
        'XDG_CONFIG_HOME':str(root/'config'),'XDG_DATA_HOME':str(root/'data'),
        'XDG_RUNTIME_DIR':folder,'DBUS_SESSION_BUS_ADDRESS':'unix:path='+folder+'/no-session-bus'}
   (root/'untrusted').mkdir()
   (root/'untrusted/configuration.py').write_text('raise RuntimeError("untrusted module loaded")\n')
   address=root/'wallaby-wallet-desktop/broker.sock'
   def receive(channel,count):
    data=b''
    while len(data)<count:
     chunk=channel.recv(count-len(data))
     if not chunk:raise AssertionError('Broker disconnected before its response; inspect service stderr.')
     data+=chunk
    return data
   def request(action,data=None):
    with socket.socket(socket.AF_UNIX) as channel:
     channel.settimeout(15);channel.connect(str(address))
     raw=json.dumps({'action':action,'data':data}).encode()
     channel.sendall(struct.pack('!I',len(raw))+raw)
     size=struct.unpack('!I',receive(channel,4))[0]
     reply=json.loads(receive(channel,size));self.assertNotIn('error',reply)
     return reply['result']
   for restart in (False,True):
    address.unlink(missing_ok=True)
    with tempfile.TemporaryFile(mode='w+') as log:
     process=subprocess.Popen(['/usr/bin/python3','-I','-B',str(ROOT/'src/desktop_broker.py')],
                              cwd=folder,env=env,stdout=log,stderr=log)
     try:
      deadline=time.monotonic()+5
      while not address.exists():
       if process.poll() is not None or time.monotonic()>deadline:self.fail('Broker failed to create its socket')
       time.sleep(.02)
      self.assertEqual(stat.S_IMODE(address.stat().st_mode),0o600)
      self.assertEqual(request('health'),{'version':PACKAGE_VERSION})
      settings=request('settings')
      self.assertEqual(settings['config']['hostname'],'wallet.example' if restart else '')
      self.assertFalse(settings['core_enabled'])
      if not restart:
       self.assertTrue(request('settings.save',{'hostname':'wallet.example'})['saved'])
       self.assertEqual(request('settings')['config']['hostname'],'wallet.example')
     finally:
      process.terminate()
      try:process.wait(timeout=5)
      except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
      log.seek(0);diagnostic=log.read()
      self.assertNotIn('Traceback',diagnostic,diagnostic)
