"""Protected HTTP, OPAQUE and encrypted vault regressions using synthetic data."""
import copy
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from desktop_http import DesktopState, handler
from desktop_vault import (
    PATH, VaultError, checked_snapshot, decode, encode, recover_wrap, wrap_parts, wrapping_key, open_wrap
)
from desktop_vault_dialog import native_request
from fixture_template_vault_server import Fixture, Opaque, USER, SERVER, KS
from loopback import Connection, IPv6HTTPServer, origin

ROOT = Path(__file__).resolve().parents[1]
INITIAL = 'Fixture original!42'
CHANGED = 'Fixture changed!73'
RESET = 'Fixture reset!64'
WRONG = 'Fixture wrong!99'
DIAGRAM = {'nodes': [{'id': 'network-fee', 'x': 10, 'y': 12}], 'edges': []}
NAME = 'Confidential fixture template'
TEMPLATE = {'name': NAME, 'diagram': DIAGRAM}


class Device:
    def __init__(self, case):
        self.opaque = case.opaque
        self.owner = SimpleNamespace(view_token='test-protected-header', view_native_token='test-native-header')
        self.state = DesktopState(self.owner)
        with patch('desktop_http.DesktopState', return_value=self.state):
            route = handler(self.owner)
        self.server = IPv6HTTPServer(('::1', 0), route)
        self.viewer_origin = origin(self.server.server_port)
        self.token = None
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        case.addCleanup(self.server.server_close)
        case.addCleanup(self.server.shutdown)

    def request(self, path, value=None, token=True, native=False):
        headers = {'X-Wallaby-Protected-View': self.owner.view_token}
        if native:
            headers['X-Wallaby-Native-View'] = self.owner.view_native_token
        if token and self.token:
            headers['X-Session-Token'] = self.token
        conn = Connection(self.server.server_port, timeout=18)
        try:
            if value is None:
                conn.request('GET', path, headers=headers)
            else:
                conn.request('POST', path, json.dumps(value), {**headers, 'Content-Type': 'application/json'})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def get(self, path, value=None):
        status, reply = self.request(path, value)
        if status != 200:
            raise AssertionError(f'{status} at {path}: {reply.get("error")}')
        return reply

    def login(self, password):
        self.token = self.get('/wallet-api/session', {})['token']
        meta = self.get('/wallet-api/auth/info', {'user_id': USER})
        assert meta['client_identity'] == USER and meta['server_identity'] == SERVER
        login = self.opaque.call('loginStart', password=password)
        response = self.get('/wallet-api/auth/start', {'user_id': USER, 'mode': 'login', 'request': login['startLoginRequest']})
        proof = self.opaque.call('loginFinish', password=password, clientLoginState=login['clientLoginState'],
                                 loginResponse=response['response'], identifiers=self.opaque.ids, keyStretching=KS)
        if not proof:
            return None
        result = self.get('/wallet-api/auth/finish', {'id': response['id'], 'request': proof['finishLoginRequest']})
        self.token = result['session_token']
        return self.get('/desktop/api/template-vault.activate', {'password': password})

    def save(self, **kwargs):
        return self.get('/wallet-api/templates/save', {**TEMPLATE, **kwargs})

    def listing(self):
        return self.get('/wallet-api/templates')['templates']

    def native(self, action, data):
        return native_request(self.viewer_origin, self.owner.view_token, self.owner.view_native_token, action, data)

    def change_proof(self, password):
        opaque = self.opaque
        registration = opaque.call('regStart', password=password)
        begin = self.get('/desktop/api/template-vault.password.begin', {'request': registration['registrationRequest']})
        record = opaque.call('regFinish', password=password, clientRegistrationState=registration['clientRegistrationState'],
                             registrationResponse=begin['response'], identifiers=opaque.ids, keyStretching=KS)
        login = opaque.call('loginStart', password=password)
        reply = self.get('/desktop/api/template-vault.password.prove',
                         {'id': begin['id'], 'record': record['registrationRecord'], 'request': login['startLoginRequest']})
        proof = opaque.call('loginFinish', password=password, clientLoginState=login['clientLoginState'],
                            loginResponse=reply['response'], identifiers=opaque.ids, keyStretching=KS)
        return {'id': reply['id'], 'request': proof['finishLoginRequest'], 'password': password}


class TemplateSync(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.opaque = Opaque(Path(temp), ROOT/'wallet')
        self.addCleanup(self.opaque.close)
        self.fixture = Fixture(self.opaque, INITIAL)
        self.addCleanup(self.fixture.close)
        self.enterContext(patch('desktop_http.DASHBOARD_PORT', self.fixture.server.server_port))
        self.enterContext(patch('desktop_http.require_tunnel'))
        self.legacy = {'id': 'd'*32, 'name': 'Existing local payday', 'revision': 1,
                       'updated_utc': '2026-12-03T05:00:00+00:00', 'diagram': DIAGRAM}
        self.local = self.enterContext(patch('desktop_http.broker',
                                             side_effect=lambda action, data:
                                             {'templates': [self.legacy]} if action=='templates.list' else self.legacy))

    def test_account_login_sync_password_change_and_reset_recovery(self):
        first, second = Device(self), Device(self)
        self.assertEqual(first.login(INITIAL)['mode'], 'empty')
        self.assertIsNone(self.fixture.snapshot)
        first_row = first.save()
        before = copy.deepcopy(self.fixture.snapshot)
        self.assertEqual(second.login(INITIAL)['mode'], 'ready')
        self.assertEqual({row['name'] for row in second.listing()}, {NAME, self.legacy['name']})
        self.assertTrue(first_row['id'].startswith('sync:'))
        self.assertEqual(second.get('/wallet-api/templates?id='+first_row['id'])['diagram'], DIAGRAM)
        self.assertEqual(first.request('/desktop/api/template-vault.password.commit', first.change_proof(CHANGED))[0], 200)
        normal = copy.deepcopy(self.fixture.snapshot)
        self.assertEqual(before['envelope']['data'], normal['envelope']['data'])
        self.assertNotEqual(before['envelope']['wrap']['salt'], normal['envelope']['wrap']['salt'])
        self.assertIsNone(Device(self).login(INITIAL))
        fresh = Device(self)
        self.assertEqual(fresh.login(CHANGED)['mode'], 'ready')
        self.assertIn(NAME, [row['name'] for row in fresh.listing()])
        self.fixture.reset(RESET)
        recovered = Device(self)
        self.assertEqual(recovered.login(RESET)['mode'], 'locked')
        self.assertEqual([r['name'] for r in recovered.listing()], [self.legacy['name']])
        self.assertEqual(recovered.request('/wallet-api/templates/save', TEMPLATE)[0], 400)
        self.assertEqual(recovered.request('/desktop/api/template-vault.recover.prepare', {})[0], 403)
        challenge = recovered.native('prepare', {})
        with self.assertRaisesRegex(VaultError, 'previous password did not unlock'):
            recover_wrap(challenge, WRONG)
        self.assertEqual(normal, self.fixture.snapshot)
        wrap = recover_wrap(challenge, CHANGED)
        self.assertEqual(recovered.native('commit', {'id': challenge['id'], 'wrap': wrap})['mode'], 'ready')
        with self.assertRaisesRegex(VaultError, 'expired'):
            recovered.native('commit', {'id': challenge['id'], 'wrap': wrap})
        self.assertEqual(normal['envelope']['data'], self.fixture.snapshot['envelope']['data'])
        self.assertNotEqual(normal['envelope']['wrap']['salt'], self.fixture.snapshot['envelope']['wrap']['salt'])
        self.assertEqual(Device(self).login(RESET)['mode'], 'ready')
        wire = b' '.join(data for _, data in self.fixture.wire)
        for value in (INITIAL, CHANGED, RESET, WRONG, NAME, 'network-fee'):
            self.assertNotIn(value.encode(), wire)

    def test_concurrent_updates_are_rejected_and_never_overwrite(self):
        first, second = Device(self), Device(self)
        first.login(INITIAL)
        item = first.save()
        second.login(INITIAL)
        # Capture a stale read and replace the server row before the write arrives.
        competing = []
        def divergent_write():
            envelope = self.fixture.snapshot['envelope']
            key = first.state.vault.key
            from desktop_vault import seal_document, open_document
            rows = open_document(SERVER+'/'+USER, envelope, key)
            rows[0]['name'] = 'Competing desktop edit'
            rows[0]['revision'] += 1
            competitor = {**envelope, 'data': seal_document(SERVER+'/'+USER, envelope['vault_id'], key, rows)}
            result = self.fixture.replace({'expected_revision': self.fixture.snapshot['revision'], 'envelope': competitor})
            competing.append(result[0])
        self.fixture.before_update = divergent_write
        value = {**TEMPLATE, 'id': item['id'], 'revision': item['revision'], 'name': 'Our desktop edit'}
        self.assertEqual(second.request('/wallet-api/templates/save', value)[0], 409)
        self.assertEqual(competing, [200])
        self.assertIn('Competing desktop edit', [r['name'] for r in second.listing()])
        self.assertEqual(second.request('/wallet-api/templates/save', value)[0], 409)
        proof = first.change_proof(CHANGED)
        self.fixture.before_update = divergent_write
        original = self.fixture.password_record
        self.assertEqual(first.request('/desktop/api/template-vault.password.commit', proof)[0], 409)
        self.assertEqual(self.fixture.password_record, original)
        self.assertEqual(Device(self).login(INITIAL)['mode'], 'ready')

    def test_incompatible_server_preserves_local_template_route(self):
        self.fixture.supported = False
        device = Device(self)
        self.assertEqual(device.login(INITIAL)['mode'], 'local')
        self.assertEqual([row['id'] for row in device.listing()], [self.legacy['id']])
        self.assertEqual(device.save()['id'], self.legacy['id'])
        self.assertEqual(self.local.call_args.args[0], 'templates.save')
        self.assertEqual(self.local.call_args.args[1]['value'], TEMPLATE)
        self.assertEqual(device.request('/wallet-api/client/v1/template-vault')[0], 404)
        self.assertFalse(any(path.startswith(PATH) and body for path, body in self.fixture.wire))
        self.assertIsNone(self.fixture.snapshot)

    def test_salary_template_names_and_saved_workspace_references_are_private(self):
        device = Device(self)
        device.login(INITIAL)
        self.assertEqual(device.request('/wallet-api/salary/template', {
            'user_id': USER, 'inputs': {}, 'name': NAME})[0], 404)
        row = device.get('/wallet-api/templates/save', {'diagram': DIAGRAM, 'name': NAME})
        self.assertEqual(row['name'], NAME)
        self.assertTrue(row['id'].startswith('sync:'))
        status,_ = device.request('/wallet-api/builders/transaction/save', {
            'id': 'fixture-workspace', 'revision': 1,
            'draft': {**DIAGRAM, 'template': {k: row[k] for k in ('id', 'revision', 'name')}}})
        self.assertEqual(status,409)
        self.assertFalse(any(NAME.encode() in request for _, request in self.fixture.wire))
        device.get('/wallet-api/templates/delete', {'id': row['id'], 'revision': row['revision']})
        self.assertIsNotNone(self.fixture.snapshot)
        self.assertEqual([r['id'] for r in device.listing()], [self.legacy['id']])

    def test_tampering_cross_scope_and_kdf_parameter_bounds(self):
        device = Device(self)
        device.login(INITIAL)
        device.save()
        valid = copy.deepcopy(self.fixture.snapshot)
        envelope = self.fixture.snapshot['envelope']
        body = envelope['data']
        payload = bytearray(decode(body['ciphertext'], 2, 2**20))
        payload[-1] ^= 0x80
        body['ciphertext'] = encode(payload)
        self.assertEqual(Device(self).request('/desktop/api/template-vault.status')[0], 400)
        tampered = Device(self)
        with self.assertRaisesRegex(AssertionError, 'failed validation'):
            tampered.login(INITIAL)
        self.assertEqual(tampered.request('/wallet-api/templates/save', TEMPLATE)[0], 400)
        self.fixture.snapshot = valid
        wrap = valid['envelope']['wrap']
        key = wrapping_key(INITIAL, wrap_parts(wrap)[0])
        from nacl.exceptions import CryptoError
        with self.assertRaises(CryptoError):
            open_wrap(SERVER+'/'+('f'*32), valid['envelope']['vault_id'], wrap, key)
        with self.assertRaises(CryptoError):
            open_wrap('f'*64+'/'+USER, valid['envelope']['vault_id'], wrap, key)
        forged = copy.deepcopy(self.fixture.vault_response())
        forged['vault']['envelope']['wrap']['memory_cost'] = 999999999
        with self.assertRaises(VaultError):
            checked_snapshot(forged, SERVER+'/'+USER)
        forged = copy.deepcopy(self.fixture.vault_response())
        forged['vault']['envelope']['data']['ciphertext'] *= 50000
        with self.assertRaises(VaultError):
            checked_snapshot(forged, SERVER+'/'+USER)


if __name__ == '__main__':
    unittest.main()
