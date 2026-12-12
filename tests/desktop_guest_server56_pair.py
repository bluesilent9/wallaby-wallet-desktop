"""Pair the extracted Desktop and Server 56 via an isolated HTTP fixture."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch


def desktop_side():
    import http.client
    from client_presence import DESKTOP_PATH, Presence, installation_proof
    from desktop_http import DesktopState
    from desktop_device_guest import LOGS, MEMPOOL, track_result
    from desktop_log_download import checked_server_export

    fixture = json.load(sys.stdin)
    real = http.client.HTTPConnection
    tunnel = ('a'*64, 'synthetic-ssh-generation')
    saved = {}
    def broker(action, data):
        assert data['profile'] == tunnel[0]
        if action == 'guest-device.save':
            saved['device_id'] = data['device_id']
            return {}
        assert action == 'guest-device.read'
        return dict(saved)
    def connect(host, port, **kwargs):
        assert (host, port) == ('::1', 38951)
        return real('127.0.0.1', fixture['port'], **kwargs)
    def proof(message):
        return installation_proof(message, Path(fixture['key_root']))

    desktop = DesktopState(None)
    desktop.device_guest.broker = broker
    with (patch('desktop_http.require_tunnel',return_value=tunnel),
          patch('desktop_http.http.client.HTTPConnection',side_effect=connect),
          patch('desktop_device_guest.installation_proof',side_effect=proof),
          patch('client_presence.installation_proof',side_effect=proof)):
        code, capabilities = desktop.remote('/api/session', b'{}', 'POST')
        assert (code, capabilities['pinned_tunnel_mempool_version']) == (200, 1)
        txid = 'c'*64
        data = desktop.guest_request(MEMPOOL,{'action':'snapshot'})
        assert data['rates'][0]['sat_per_vbyte'] == '3'
        assert desktop.guest_request(MEMPOOL,{'action':'track','txid':txid}) == {'txid':txid,'status':'mempool'}
        assert not saved and desktop.user is None and desktop.device_guest.bearer is None
        with patch('desktop_http.require_tunnel',return_value=(tunnel[0], 'new-ssh-generation')):
            data = desktop.guest_request(MEMPOOL,{'action':'snapshot'})
            assert data['rates'][0]['sat_per_vbyte'] == '3'
        with unittest.TestCase().assertRaisesRegex(ValueError, 'Sign in once'):
            desktop.guest_request(LOGS,{})
        desktop.token = fixture['account']
        desktop.user = {'id': fixture['account_id']}
        desktop.scope = 'a'*64+'/'+fixture['account_id']
        desktop.vault_login = (desktop.scope, desktop.token)
        assert desktop.remote('/api/fees',token=desktop.token)[0] == 200
        with unittest.TestCase().assertRaisesRegex(ValueError, 'signed-out'):
            desktop.guest_request(MEMPOOL, {'action':'snapshot'})
        presence = Presence('desktop',None,True)
        presence.touch(lambda body:desktop.remote(DESKTOP_PATH,json.dumps(body).encode(),
                                                  'POST',token=desktop.token))
        assert presence.registered
        desktop.device_guest.enroll(desktop.vault_login, presence.device_id, tunnel)
        assert saved == {'device_id':presence.device_id}
        assert desktop.remote('/api/logout',b'{}','POST',token=desktop.token)[0] == 200
        assert desktop.user is None
        data = desktop.guest_request(MEMPOOL,{'action':'snapshot'})
        assert data['rates'][0]['sat_per_vbyte'] == '3'
        raw = checked_server_export(desktop.guest_request(LOGS,{}))
        assert b'listeners ready' in raw and b'private fixture' not in raw
        txid = 'c'*64
        data = desktop.guest_request(MEMPOOL,{'action':'track','txid':txid})
        assert track_result(data,txid) == {'txid':txid,'status':'mempool'}
        with unittest.TestCase().assertRaises(ValueError):
            desktop.guest_request(MEMPOOL,{'action':'track','txid':txid,'method':'listwallets'})


if __name__ == '__main__':
    if '--desktop' in sys.argv:
        desktop_side()
    else:
        from test_wallet_server56 import GuestHTTP
        from fees import FeeService

        class Pair(GuestHTTP):
            def test_packaged_desktop_transport(self):
                self.registry.diagnostic_log.append('Service','Wallet Server V1 Build 56 listeners ready · pid=42')
                self.registry.diagnostic_log.append('Ownership','private fixture field')
                with (patch.object(FeeService,'snapshot',return_value={'rates':[{'label':'High Priority','sat_per_vbyte':'3'}]}),
                      patch.object(self.registry,'client_inventory_nodes',return_value=[{'id':'fixture','ready':True}]),
                      patch.object(self.registry.rpc,'call',return_value={'state':'succeeded','result':{}}) as rpc):
                    subprocess.run([sys.executable,__file__,'--desktop'],check=True,timeout=35,
                                   env={**os.environ,'PYTHONPATH':os.environ['WALLABY_TEST_DESKTOP_SRC']},
                                   input=json.dumps({'port':self.server.server_port,'account':self.alice,
                                                     'account_id':self.alice_id,'key_root':str(self.root/'desktop43-key')}),
                                   text=True)
                self.assertEqual(rpc.call_args.args[1],'getmempoolentry')
        unittest.main(defaultTest='Pair.test_packaged_desktop_transport')
