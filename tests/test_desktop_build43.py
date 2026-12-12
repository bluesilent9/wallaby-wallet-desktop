import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from client_presence import GUEST_NAMESPACE, installation_proof
from desktop_device_guest import DeviceGuest, LOGS, MEMPOOL, PATH, track_result
from desktop_log_download import SERVER_HEADER, checked_server_export, collect
from network_link_diagnostics import LinkDiagnostics, link_state

DEVICE = 'desktop-' + 'a'*64
TUNNEL = ('a'*64, 'fixture-generation')
CHALLENGE = {'protocol': 'wallaby-device-guest', 'version': 1,
             'device_id': DEVICE, 'challenge': 'b'*64}


class Build43(unittest.TestCase):
    def test_guest_reuses_bearer_then_reauthenticates_after_tunnel_change(self):
        response = {'version': 1, 'namespace': GUEST_NAMESPACE, 'expires_in_seconds': 30, 'message': CHALLENGE}
        issued = {'version': 1, 'guest_token': 'X'*43, 'expires_in_seconds': 900}
        sent = []

        def remote(path, body, method, **headers):
            import json
            body = json.loads(body)
            sent.append((path, body.get('action'), set(headers)))
            if path == PATH:
                return 200, response if body['action'] == 'challenge' else issued
            return 200, {'data': 'fixture'}

        desktop = SimpleNamespace(user=None, remote=remote)
        guest = DeviceGuest(desktop, Mock(return_value={'device_id': DEVICE}))
        with self.assertRaises(ValueError):
            guest.request(MEMPOOL, {'action': 'snapshot'}, TUNNEL)
        guest.observe(TUNNEL, 1)
        with tempfile.TemporaryDirectory() as folder, patch('desktop_device_guest.installation_proof',
                side_effect=lambda message: installation_proof(message, Path(folder))):
            guest.request(MEMPOOL, {'action': 'snapshot'}, TUNNEL)
            guest.request(LOGS, {}, TUNNEL)
            guest.request(LOGS, {}, (TUNNEL[0], 'new-generation'))
        self.assertEqual([entry[1] for entry in sent], ['challenge', 'prove', 'snapshot', None, 'challenge', 'prove', None])
        self.assertNotIn('guest_token', sent[0][2])
        desktop.user = {'id': 'another-account'}
        with self.assertRaises(ValueError):
            guest.request(LOGS, {}, TUNNEL)
        with self.assertRaises(ValueError):
            installation_proof({**CHALLENGE, 'command': 'arbitrary'})

    def test_public_transaction_binding_and_server_export_projection(self):
        txid = 'f'*64
        self.assertEqual(track_result({'txid': txid, 'status': 'confirmed', 'block_height': 2, 'block_hash': 'c'*64}, txid)['block_height'], 2)
        with self.assertRaises(ValueError):
            track_result({'txid': 'c'*64, 'status': 'mempool'}, txid)
        line = '12/12/2026 00:01:01 UTC · agent_disconnected\n'
        self.assertIn(line.encode(), checked_server_export({'version': 1, 'text': SERVER_HEADER+'\n'+line}))
        with self.assertRaises(ValueError):
            checked_server_export({'version': 1, 'text': SERVER_HEADER+'\n'+line+'private content\n'})

    def test_remote_zip_includes_local_once_and_handles_same_host_and_unavailable(self):
        devices = ['desktop-'+digit*64 for digit in 'abcd']
        starts = []
        def post(body):
            if body['action'] == 'targets':
                return 200, {'version':1,'targets':[{'device_id': d, 'hostname': 'fixture'}
                             for d in devices+[devices[1]]]}
            if body['action'] == 'start':
                starts.append(body['device_id'])
                return 200, {'request_id':body['device_id'][-32:],'status':'pending','expires_in_seconds':30}
            self.assertEqual(body['action'], 'collect_result')
            if body['request_id'] == 'd'*32:
                return 200, {'status':'unavailable'}
            return 200, {'status':'ready','text':'Wallaby Wallet Desktop · remote diagnostic events\nprepare · started\n'}
        with patch('desktop_log_download.time.sleep'):
            name, archive, kind = collect('fixture_client.log', b'own local file', devices[0], post,
                                         lambda: None, detailed=True)
        self.assertEqual(kind, 'application/zip')
        self.assertEqual(sorted(starts), devices[1:])
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            self.assertEqual(z.namelist(), ['fixture_client.log','01_fixture_remote_client.log',
                                          '02_fixture_remote_client.log'])
            self.assertEqual(z.read('fixture_client.log'), b'own local file')
        self.assertEqual(collect('fixture_client.log', b'local', DEVICE, lambda body:
            (200, {'version':1,'targets':[{'device_id':DEVICE,'hostname':'fixture'}]}), lambda:None),
            ('fixture_client.log', b'local', 'text/plain; charset=utf-8'))

    def test_link_states_and_ssh_event_correlation(self):
        for raw, expected in [(b'wifi:disconnected\n', 'wifi_down'), (b'wifi:connected\n', 'wifi_connected'),
                              (b'ethernet:connected\nwifi:unavailable\n', 'wired_or_other'), (b'', 'unknown')]:
            with patch('network_link_diagnostics.subprocess.run', return_value=SimpleNamespace(stdout=raw)) as call:
                self.assertEqual(link_state(), expected)
                self.assertIn('TYPE,STATE', call.call_args.args[0])
        with patch('network_link_diagnostics.subprocess.run', side_effect=FileNotFoundError):
            self.assertEqual(link_state(), 'unknown')
        for lost_state in ('wifi_down', 'wifi_connected', 'unknown'):
            events = Mock()
            state = LinkDiagnostics(Mock(side_effect=['wifi_connected',lost_state,'wifi_connected']), events)
            state.poll()
            state.ssh('lost')
            state.ssh('recovered')
            self.assertTrue(any(f'SSH lost · local_link={lost_state}' in call.args[1]
                                for call in events.call_args_list))
            self.assertIn('SSH recovered · local_link=wifi_connected', events.call_args.args[1])
            if lost_state == 'wifi_down':
                self.assertIn('recent_link_transition_utc=', events.call_args.args[1])
