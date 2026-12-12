"""Isolated API fixture. Uses real OPAQUE enrollment/login and atomic CAS."""
import json
import shutil
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from desktop_vault import MAX_WIRE, PATH, checked_snapshot
from loopback import IPv6HTTPServer

SERVER = 'a' * 64
USER = 'b' * 32
SUITE = 'opaque-serenity-1.1.0-argon2id-m65536-t3-p1'
KS = {'argon2id-custom': {'iterations': 3, 'memory': 65536, 'parallelism': 1}}


class Opaque:
    def __init__(self, folder, wallet):
        shutil.copyfile(wallet / 'assets/opaque.js', folder / 'opaque.mjs')
        shutil.copyfile(Path(__file__).with_name('template_vault_opaque.mjs'), folder / 'driver.mjs')
        self.process = subprocess.Popen(['node', str(folder / 'driver.mjs')], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True)
        self.lock = threading.Lock()
        self.setup = self.call('setup')
        self.ids = {'server': SERVER, 'client': USER}

    def call(self, action, **value):
        with self.lock:
            self.process.stdin.write(json.dumps({'action': action, 'value': value}) + '\n')
            self.process.stdin.flush()
            result = json.loads(self.process.stdout.readline())
        if 'error' in result:
            raise ValueError(result['error'])
        return result['value']

    def enroll(self, password):
        start = self.call('regStart', password=password)
        response = self.call('regReply', serverSetup=self.setup, userIdentifier=USER,
                             registrationRequest=start['registrationRequest'])
        return self.call('regFinish', password=password, clientRegistrationState=start['clientRegistrationState'],
                         registrationResponse=response['registrationResponse'], identifiers=self.ids,
                         keyStretching=KS)['registrationRecord']

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=10)
        self.process.stdout.close()


class Fixture:
    def __init__(self, opaque, password):
        self.opaque = opaque
        self.password_record = opaque.enroll(password)
        self.sessions = {}
        self.pending = {}
        self.lock = threading.RLock()
        self.snapshot = None
        self.supported = True
        self.wire = []
        self.before_update = None
        self.before_dispatch = None
        self.users = [{'id': USER, 'name': 'Fixture User'}]
        self.auth_time = {}
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def handle_data(self, method):
                length = int(self.headers.get('Content-Length', 0))
                status, reply = 400, {'error': 'Invalid fixture request'}
                if 0 <= length <= MAX_WIRE:
                    raw = self.rfile.read(length)
                    token = self.headers.get('X-Session-Token')
                    try:
                        value = json.loads(raw or b'{}')
                        if fixture.before_dispatch:
                            fixture.before_dispatch(self.path,method,token)
                        with fixture.lock:
                            fixture.wire.append((self.path, raw))
                            status, reply = fixture.dispatch(self.path, method, token, value)
                    except (ValueError, KeyError):
                        pass
                data = json.dumps(reply).encode()
                try:
                    self.send_response(status)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError,ConnectionResetError):
                    pass

            def do_GET(self):
                self.handle_data('GET')

            def do_POST(self):
                self.handle_data('POST')

        self.server = IPv6HTTPServer(('::1', 0), Handler)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join()

    def vault_response(self):
        return {'version': 1, 'server_id': SERVER, 'password_change': True, 'vault': self.snapshot}

    def family(self, user):
        return {'user': self.users[0] if user else None, 'users': self.users,
                'ownership': [], 'ownership_available': True, 'builders': {},
                'ownership_assignments_ready': True, 'templates_ready': True, 'node_ready': True}

    def reset(self, password):
        with self.lock:
            self.password_record = self.opaque.enroll(password)
            self.sessions.clear()
            self.auth_time.clear()

    def pending_id(self, token, mode, **data):
        ident = uuid.uuid4().hex
        self.pending[ident] = (token, mode, time.monotonic()+120, data)
        return ident

    def consume(self, token, mode, ident):
        owner, actual, expires, value = self.pending.pop(ident)
        if token != owner or mode != actual or expires <= time.monotonic():
            raise ValueError('Expired exchange.')
        return value

    def login_reply(self, token, mode, record, request):
        start = self.opaque.call('loginReply', serverSetup=self.opaque.setup, userIdentifier=USER,
                                 registrationRecord=record, startLoginRequest=request, identifiers=self.opaque.ids)
        ident = self.pending_id(token, mode, state=start['serverLoginState'], record=record,
                                original=self.password_record)
        return ident, start['loginResponse']

    def dispatch(self, path, method, token, value):
        if path == '/api/session' and method == 'POST':
            new = uuid.uuid4().hex
            self.sessions[new] = False
            return 200, {'token': new}
        if token not in self.sessions:
            return 403, {'error': 'Session invalid.'}
        user = self.sessions[token]
        if path == '/api/state' and method == 'GET':
            return 200, {'status': 'idle', 'events': []}
        if path == '/api/family':
            return 200, self.family(user)
        if path == '/api/auth/info' and value == {'user_id': USER}:
            return 200, {'suite': SUITE, 'registration_required': False, 'server_identity': SERVER,
                         'client_identity': USER}
        if path == '/api/auth/start' and value.get('mode') == 'login' and value.get('user_id') == USER:
            ident, reply = self.login_reply(token, 'login', self.password_record, value['request'])
            return 200, {'id': ident, 'response': reply, 'server_identity': SERVER, 'client_identity': USER}
        if path == '/api/auth/finish':
            pending = self.consume(token, 'login', value['id'])
            if pending['original'] != self.password_record:
                raise ValueError('Password changed.')
            self.check_proof(pending, value['request'])
            self.sessions.pop(token)
            rotated = uuid.uuid4().hex
            self.sessions[rotated] = True
            self.auth_time[rotated] = time.monotonic()
            return 200, {**self.family(True), 'session_token': rotated}
        if path == '/api/logout':
            self.sessions.pop(token)
            return 200, self.family(False)
        if not user:
            return 401, {'error': 'Log in first.'}
        if path == '/api/client/v1/capabilities':
            return 200, {'protocol': 'wallaby-wallet-client', 'version': 1, 'server_id': SERVER,
                         'node_connected': True, 'node_ready_for_builders': True}
        if path.startswith('/api/presence'):
            return 200, {'users': self.users}
        if path.startswith('/api/notifications'):
            return 200, {'notifications': [], 'unread_count': 0}
        if path == '/api/salary/calculate':
            if set(value) != {'user_id', 'inputs'} or value['user_id'] != USER:
                raise ValueError('Unexpected Salary Builder request.')
            return 200, {'funding_template': {'ready': True, 'diagram': {
                'nodes': [{'id': 'network-fee', 'x': 10, 'y': 12}], 'edges': []}}}
        if path == '/api/builders/transaction/save':
            return 200, {'workspace': {'draft': value['draft']}}
        if path.startswith(PATH) and not self.supported:
            return 404, {'error': 'Unsupported client endpoint or protocol version.'}
        if path == PATH:
            if method == 'GET':
                return 200, self.vault_response()
            if set(value) != {'expected_revision', 'envelope'}:
                raise ValueError('Invalid CAS body.')
            return self.replace(value)
        if path.startswith(PATH+'/password/') and method == 'POST':
            if time.monotonic()-self.auth_time.get(token, 0)>120:
                return 428, {'error': 'Fresh sign-in required.'}
            stage = path.rsplit('/', 1)[1]
            if stage == 'begin':
                challenge = self.opaque.call('regReply', serverSetup=self.opaque.setup, userIdentifier=USER,
                                             registrationRequest=value['request'])
                ident = self.pending_id(token, 'begin', original=self.password_record)
                return 200, {'id': ident, 'response': challenge['registrationResponse'],
                             'server_id': SERVER, 'user_id': USER}
            if stage == 'prove':
                pending = self.consume(token, 'begin', value['id'])
                if pending['original'] != self.password_record:
                    raise ValueError('Password changed.')
                ident, reply = self.login_reply(token, 'prove', value['record'], value['request'])
                return 200, {'id': ident, 'response': reply, 'server_id': SERVER, 'user_id': USER}
            if stage == 'commit':
                pending = self.consume(token, 'prove', value['id'])
                if pending['original'] != self.password_record:
                    return 409, {'error': 'Password changed.'}
                self.check_proof(pending, value['request'])
                status, response = self.replace(value, rewrap=True)
                if status != 200:
                    return status, response
                self.password_record = pending['record']
                self.sessions = {token: True}
                self.auth_time.clear()
                return 200, response
        return 404, {'error': 'Fixture route unavailable.'}

    def check_proof(self, pending, proof):
        if not self.opaque.call('check', serverLoginState=pending['state'], finishLoginRequest=proof,
                                identifiers=self.opaque.ids).get('sessionKey'):
            raise ValueError('OPAQUE did not confirm the session.')

    def replace(self, value, rewrap=False):
        # Called only under the fixture's transaction lock. Test hooks simulate
        # a write committed after one desktop's read and before its CAS.
        if self.before_update:
            hook, self.before_update = self.before_update, None
            hook()
        revision = self.snapshot['revision'] if self.snapshot else 0
        if type(value['expected_revision']) is not int or revision != value['expected_revision']:
            return 409, {'error': 'Vault revision conflict.'}
        envelope = value['envelope']
        if envelope is None and rewrap and self.snapshot is None:
            return 200, self.vault_response()
        if self.snapshot:
            existing = self.snapshot['envelope']
            if envelope['vault_id'] != existing['vault_id']:
                raise ValueError('Vault replacement forbidden.')
            if envelope['data'] != existing['data'] and (rewrap or envelope['wrap'] != existing['wrap']):
                raise ValueError('A rewrap must preserve template ciphertext.')
        next_snapshot = {'revision': revision+1, 'envelope': envelope}
        checked_snapshot({**self.vault_response(), 'vault': next_snapshot}, SERVER+'/'+USER)
        self.snapshot = next_snapshot
        return 200, self.vault_response()
