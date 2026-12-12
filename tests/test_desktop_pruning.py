"""Start the generated service command against isolated Core 31 regtest only."""
import json,os,shlex,socket,subprocess,tempfile,time,unittest
from pathlib import Path
from desktop_core_service import unit_text
from node_client import Core
from wallet_ops import rpc

class Pruning(unittest.TestCase):
 def check_mode(self,source,target):
  binary=os.environ.get('WALLABY_TEST_BITCOIND')
  if not binary:self.skipTest('Set WALLABY_TEST_BITCOIND for isolated real-Core tests.')
  with tempfile.TemporaryDirectory(prefix='wallaby-desktop-prune-') as folder:
   root=Path(folder)
   with socket.socket(socket.AF_INET6) as s:s.bind(('::1',0));port=s.getsockname()[1]
   conf=root/'bitcoin.conf';settings=root/'regtest/settings.json';settings.parent.mkdir()
   conf.write_text('regtest=1\n'+('prune='+str(target)+'\n' if source=='config' else '')+'[regtest]\nlisten=0\nconnect=0\ndnsseed=0\ndiscover=0\nrpcbind=[::1]\nrpcallowip=::1\nrpcport='+str(port)+'\n')
   before=conf.read_bytes()
   if source=='settings':settings.write_text(json.dumps({'prune':str(target)}))
   data={'executable':binary,'datadir':str(root)}
   text=unit_text(data);line=next(line for line in text.splitlines() if line.startswith('ExecStart='));args=shlex.split(line.removeprefix('ExecStart='));self.assertFalse(any(a.startswith('-prune') for a in args))
   with (root/'test-process.log').open('w') as log:
    process=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT)
    core=Core({'rpc_port':port,'cookie':str(root/'regtest/.cookie')})
    try:
     deadline=time.monotonic()+25
     while True:
      try:core.ready();break
      except Exception:
       if process.poll() is not None or time.monotonic()>deadline:self.fail('Isolated Core startup failed: '+(root/'test-process.log').read_text()[-1400:])
       time.sleep(.1)
     chain=rpc(core,'getblockchaininfo');self.assertTrue(chain['pruned']);self.assertEqual(chain['prune_target_size'],target*1024*1024);self.assertEqual(conf.read_bytes(),before)
    finally:
     if process.poll() is None:
      try:rpc(core,'stop')
      except Exception:process.terminate()
     process.wait(timeout=25)
 def test_bitcoin_conf_pruning_is_honoured_without_override(self):self.check_mode('config',700)
 def test_gui_settings_pruning_is_honoured_without_override(self):self.check_mode('settings',1234)

if __name__=='__main__':unittest.main()
