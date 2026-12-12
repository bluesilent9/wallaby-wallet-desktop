"""Isolated Bitcoin Core fixture. Creates an empty encrypted regtest wallet."""
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest.mock import patch

from desktop_local import descriptor_id, public, test_wallet_password
from node_client import Core
from wallet_ops import rpc


def run():
    with TemporaryDirectory(prefix='wallaby-password-regtest-') as folder:
        root=Path(folder)
        with socket.socket(socket.AF_INET6) as listener:
            listener.bind(('::1',0))
            port=listener.getsockname()[1]
        with patch.dict(os.environ,{'XDG_CONFIG_HOME':str(root/'config'),'XDG_DATA_HOME':str(root/'data')}):
            proc=subprocess.Popen([os.environ['WALLABY_TEST_BITCOIND'],'-regtest','-datadir='+str(root),
                '-server','-rpcbind=::1','-rpcallowip=::1','-rpcport='+str(port),'-listen=0','-dnsseed=0',
                '-fixedseeds=0','-connect=0','-printtoconsole=0'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            core=Core({'cookie':str(root/'regtest/.cookie'),'rpc_port':port})
            try:
                deadline=time.monotonic()+15
                while True:
                    try:
                        if rpc(core,'getblockchaininfo')['chain']=='regtest':
                            break
                    except (OSError,ValueError,RuntimeError):
                        if proc.poll() is not None or time.monotonic()>deadline:
                            raise
                        time.sleep(.1)
                password='synthetic regtest passphrase'
                rpc(core,'createwallet',['test-wallet',False,False,password])
                name='test-wallet'
                identity=descriptor_id(public(core,name))
                work=SimpleNamespace(ops=SimpleNamespace(core=core),rename_guard=lambda:None,environment={})
                with patch('wallet_setup.secret_dialog',return_value=password):
                    assert test_wallet_password(work,name,identity)=={'result':'correct'}
                    assert rpc(core,'getwalletinfo',[],name)['unlocked_until']==0
                with patch('wallet_setup.secret_dialog',return_value='incorrect synthetic'):
                    assert test_wallet_password(work,name,identity)=={'result':'incorrect'}
                rpc(core,'walletpassphrase',[password,60],name)
                old=rpc(core,'getwalletinfo',[],name)['unlocked_until']
                with patch('wallet_setup.secret_dialog') as prompt:
                    try:
                        test_wallet_password(work,name,identity)
                    except ValueError as err:
                        assert 'lock the wallet' in str(err)
                    else:
                        raise AssertionError('An already unlocked wallet was accepted.')
                    prompt.assert_not_called()
                assert rpc(core,'getwalletinfo',[],name)['unlocked_until']==old
                rpc(core,'walletlock',[],name)
            finally:
                proc.terminate()
                proc.wait(timeout=15)
    print('Core regtest passed correct/null, wrong-password, locked-after-test, and existing unlock preservation.')


if __name__=='__main__':
    run()
