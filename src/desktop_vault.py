"""Account-scoped encrypted template sync, running in the protected service."""
import base64
import binascii
import json
import re
import secrets
import threading
import time
import uuid
from datetime import datetime, timezone

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from nacl.bindings import (
    crypto_aead_xchacha20poly1305_ietf_decrypt as decrypt,
    crypto_aead_xchacha20poly1305_ietf_encrypt as encrypt,
)
from nacl.exceptions import CryptoError

from desktop_templates import clean_diagram

PATH = '/api/client/v1/template-vault'
PREFIX = 'sync:'
MAX_CLEAR = 1024 * 1024
MAX_WIRE = 1440000
MAX_TEMPLATES = 128
MAX_REVISION = (1 << 53) - 1
SCOPE_RE = re.compile(r'[0-9a-f]{64}/[0-9a-f]{32}')
ID_RE = re.compile(r'[0-9a-f]{32}')
WIRE_RE = re.compile(r'[A-Za-z0-9_-]+')
# Bound simultaneous memory-hard work per protected process.
KDF_SLOT = threading.Lock()


class VaultError(ValueError):
    pass


class VaultConflict(VaultError):
    def __init__(self):
        super().__init__('The template vault changed on another desktop. Reload and review your changes before retrying.')


def encode(value):
    return base64.urlsafe_b64encode(value).decode('ascii').rstrip('=')


def decode(value, low, high):
    if not isinstance(value, str) or not (4 * low + 2) // 3 <= len(value) <= (4 * high + 2) // 3 or not WIRE_RE.fullmatch(value):
        raise VaultError('Invalid encrypted template vault format.')
    try:
        raw = base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))
    except (ValueError, binascii.Error):
        raise VaultError('Invalid encrypted template vault format.') from None
    if not low <= len(raw) <= high or encode(raw) != value:
        raise VaultError('Invalid encrypted template vault format.')
    return raw


def wrapping_key(password, salt):
    if not isinstance(password, str) or not 1 <= len(password) <= 1024:
        raise VaultError('Enter a valid account password.')
    try:
        raw = password.encode('utf-8')
    except UnicodeError:
        raise VaultError('Enter a valid account password.') from None
    # Fixed v1 costs. Remote data cannot select memory, work or lane counts.
    with KDF_SLOT:
        return Argon2id(salt=salt, length=32, iterations=3, lanes=4, memory_cost=65536,
                        ad=b'Wallaby Desktop Template Vault v1').derive(raw)


def fresh_wrap_key(password):
    salt = secrets.token_bytes(16)
    return encode(salt), wrapping_key(password, salt)


def context(scope, vault_id, purpose):
    if not isinstance(scope, str) or not SCOPE_RE.fullmatch(scope) or not isinstance(vault_id, str) or not ID_RE.fullmatch(vault_id):
        raise VaultError('Invalid template vault identity.')
    return ('wallaby-desktop-template-vault/v1/' + scope + '/' + vault_id + '/' + purpose).encode('ascii')


def seal(key, payload, aad):
    nonce = secrets.token_bytes(24)
    return {'nonce': encode(nonce), 'ciphertext': encode(encrypt(payload, aad, nonce, key))}


def sealed_parts(box, low, high):
    if not isinstance(box, dict) or set(box) != {'nonce', 'ciphertext'}:
        raise VaultError('Invalid encrypted template vault format.')
    return decode(box['nonce'], 24, 24), decode(box['ciphertext'], low + 16, high + 16)


def wrap_parts(wrap):
    if not isinstance(wrap, dict) or set(wrap) != {'salt', 'nonce', 'ciphertext'}:
        raise VaultError('Invalid encrypted template key format.')
    salt = decode(wrap['salt'], 16, 16)
    nonce, payload = sealed_parts({k: wrap[k] for k in ('nonce', 'ciphertext')}, 32, 32)
    return salt, nonce, payload


def wrap_key(scope, vault_id, key, salt, kek):
    return {'salt': salt, **seal(kek, key, context(scope, vault_id, 'wrap'))}


def open_wrap(scope, vault_id, wrap, kek):
    _, nonce, payload = wrap_parts(wrap)
    return decrypt(payload, context(scope, vault_id, 'wrap'), nonce, kek)


def recover_wrap(challenge, old_password):
    """Runs only in the native dialog process. The old password never leaves it."""
    scope, vault_id, old = (challenge[k] for k in ('scope', 'vault_id', 'wrap'))
    salt, _, _ = wrap_parts(old)
    try:
        key = open_wrap(scope, vault_id, old, wrapping_key(old_password, salt))
    except CryptoError:
        raise VaultError('The previous password did not unlock this vault. Check the password and try again.') from None
    return wrap_key(scope, vault_id, key, challenge['salt'], decode(challenge['wrapping_key'], 32, 32))


def document_key(scope, vault_id, key):
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                info=context(scope, vault_id, 'document-key')).derive(key)


def seal_document(scope, vault_id, key, rows):
    raw = json.dumps(rows, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')
    if len(raw) > MAX_CLEAR:
        raise VaultError('The template vault has reached its 1 MiB size limit.')
    return seal(document_key(scope, vault_id, key), raw, context(scope, vault_id, 'templates'))


def template_name(name):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
        raise VaultError('Enter a template name of 1–100 characters.')
    return name.strip()


def open_document(scope, envelope, key):
    vault_id = envelope['vault_id']
    nonce, payload = sealed_parts(envelope['data'], 2, MAX_CLEAR)
    try:
        raw = decrypt(payload, context(scope, vault_id, 'templates'), nonce, document_key(scope, vault_id, key))
        rows = json.loads(raw)
        if not isinstance(rows, list) or len(rows) > MAX_TEMPLATES:
            raise ValueError()
        ids, names = set(), set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != {'id', 'revision', 'name', 'updated_utc', 'diagram'}:
                raise ValueError()
            ident = row['id']
            name = template_name(row['name'])
            if not isinstance(ident, str) or not ID_RE.fullmatch(ident) or ident in ids or name.casefold() in names:
                raise ValueError()
            if type(row['revision']) is not int or not 1 <= row['revision'] <= MAX_REVISION:
                raise ValueError()
            if not isinstance(row['updated_utc'], str) or len(row['updated_utc']) > 40 or datetime.fromisoformat(row['updated_utc']).utcoffset() is None:
                raise ValueError()
            row['diagram'] = clean_diagram(row['diagram'])
            row['name'] = name
            names.add(name.casefold())
            ids.add(ident)
        return rows
    except (CryptoError, ValueError, TypeError, OverflowError, RecursionError):
        raise VaultError('The encrypted template contents failed validation. The vault was left unchanged.') from None


def checked_snapshot(reply, scope):
    if (not isinstance(reply, dict) or set(reply) != {'version', 'server_id', 'password_change', 'vault'} or
            type(reply['version']) is not int or reply['version'] != 1 or reply['server_id'] != scope.split('/')[0] or
            type(reply['password_change']) is not bool):
        raise VaultError('Wallet Server returned an incompatible template vault response.')
    snapshot = reply['vault']
    if snapshot is None:
        return None
    if not isinstance(snapshot, dict) or set(snapshot) != {'revision', 'envelope'} or type(snapshot['revision']) is not int or not 1 <= snapshot['revision'] <= MAX_REVISION:
        raise VaultError('Invalid template vault revision.')
    envelope = snapshot['envelope']
    if not isinstance(envelope, dict) or set(envelope) != {'vault_id', 'wrap', 'data'}:
        raise VaultError('Invalid encrypted template vault format.')
    context(scope, envelope['vault_id'], 'wrap')
    wrap_parts(envelope['wrap'])
    sealed_parts(envelope['data'], 2, MAX_CLEAR)
    return snapshot


def public_row(row):
    return {**row, 'id': PREFIX + row['id']}


class VaultSession:
    """One OPAQUE-authenticated session. Never writes plaintext to disk."""
    def __init__(self, scope, remote):
        self.scope = scope
        self.remote = remote
        self.lock = threading.RLock()
        self.mode = 'unchecked'
        self.password_change = False
        self.key = None
        self.bound_wrap = None
        self.future = None
        self.recovery = None
        self.highest_revision = 0

    def request(self, path=PATH, data=None):
        return self.remote(path, data)

    def snapshot(self):
        status, reply = self.request()
        if status == 404 and self.mode in ('unchecked', 'local'):
            self.mode = 'local'
            return None
        if status != 200:
            raise VaultError('The encrypted template vault is unavailable. Retry or sign in again.')
        snapshot = checked_snapshot(reply, self.scope)
        self.password_change = reply['password_change']
        revision = snapshot['revision'] if snapshot else 0
        if revision < self.highest_revision:
            raise VaultError('Wallet Server returned an older template vault. No changes were made.')
        self.highest_revision = revision
        return snapshot

    def activate(self, password):
        with self.lock:
            if self.mode != 'unchecked':
                return
            try:
                snapshot = self.snapshot()
                if self.mode == 'local':
                    return
                if snapshot is None:
                    self.future = fresh_wrap_key(password)
                    self.mode = 'empty'
                    return
                envelope = snapshot['envelope']
                salt, _, _ = wrap_parts(envelope['wrap'])
                try:
                    key = open_wrap(self.scope, envelope['vault_id'], envelope['wrap'], wrapping_key(password, salt))
                except CryptoError:
                    self.future = fresh_wrap_key(password)
                    self.mode = 'locked'
                    return
                self.unlocked(envelope, key)
            except VaultError:
                self.mode = 'error'
                raise

    def unlocked(self, envelope, key):
        rows = open_document(self.scope, envelope, key)
        self.key, self.bound_wrap = key, (envelope['vault_id'], envelope['wrap'])
        self.future = self.recovery = None
        self.mode = 'ready'
        return rows

    def draft_master(self, *, create=False):
        """Use the verified vault root for a distinct draft key."""
        with self.lock:
            if self.mode not in ('empty','ready'):
                raise VaultError('Unlock the template vault in Administration to open the encrypted Desktop draft.')
            snapshot = self.snapshot()
            self.readable(snapshot)
            if self.mode=='empty':
                if not create:
                    raise VaultError('The Desktop draft has no verified account vault. It was left unchanged.')
                # Provision a wrapping key for the account without adding templates.
                self.write_rows(None, [])
            return self.key

    def status(self):
        return {'mode': self.mode, 'password_change': self.password_change}

    def readable(self, snapshot):
        if not snapshot:
            if self.mode == 'empty':
                return []
            raise VaultError('The encrypted template vault is missing. Sign in again before making changes.')
        envelope = snapshot['envelope']
        if self.mode != 'ready' or self.bound_wrap != (envelope['vault_id'], envelope['wrap']):
            if self.mode != 'locked':
                self.mode = 'relogin'
                self.key = self.bound_wrap = self.future = self.recovery = None
            raise VaultError('The encrypted template vault is locked. Sign in again or use native recovery in Administration.')
        return open_document(self.scope, envelope, self.key)

    def listing(self):
        with self.lock:
            if self.mode not in ('empty', 'ready'):
                return []
            return [{k: v for k, v in public_row(row).items() if k != 'diagram'} for row in self.readable(self.snapshot())]

    def read(self, ident):
        with self.lock:
            for row in self.readable(self.snapshot()):
                if PREFIX + row['id'] == ident:
                    return public_row(row)
            raise VaultError('This encrypted template no longer exists.')

    def save(self, data):
        key_id = data.get('id')
        name = template_name(data.get('name'))
        diagram = clean_diagram(data.get('diagram'))
        with self.lock:
            if self.mode not in ('ready','empty'):
                raise VaultError('Unlock the encrypted template vault in Administration before saving.')
            snapshot = self.snapshot()
            rows = self.readable(snapshot)
            existing = next((r for r in rows if PREFIX + r['id'] == key_id), None)
            if key_id and (existing is None or type(data.get('revision')) is not int or existing['revision'] != data['revision']):
                raise VaultConflict()
            if any(r is not existing and r['name'].casefold() == name.casefold() for r in rows):
                raise VaultError('An encrypted template with that name already exists.')
            if not existing and len(rows) >= MAX_TEMPLATES:
                raise VaultError('The vault can hold up to 128 templates.')
            row = {'id': existing['id'] if existing else uuid.uuid4().hex, 'name': name,
                   'revision': existing['revision'] + 1 if existing else 1,
                   'updated_utc': datetime.now(timezone.utc).isoformat(), 'diagram': diagram}
            if existing:
                rows.remove(existing)
            rows.append(row)
            self.write_rows(snapshot, rows)
            return public_row(row)

    def delete(self, ident, revision):
        with self.lock:
            snapshot = self.snapshot()
            rows = self.readable(snapshot)
            row = next((r for r in rows if PREFIX + r['id'] == ident), None)
            if not row or type(revision) is not int or row['revision'] != revision:
                raise VaultConflict()
            rows.remove(row)
            self.write_rows(snapshot, rows)
            return {'deleted': True}

    def write_rows(self, snapshot, rows):
        if snapshot:
            envelope = snapshot['envelope']
            key = self.key
        else:
            if self.future is None:
                raise VaultError('Sign in with your account password before creating an encrypted vault.')
            key = secrets.token_bytes(32)
            vault_id = uuid.uuid4().hex
            envelope = {'vault_id': vault_id, 'wrap': wrap_key(self.scope, vault_id, key, *self.future)}
        envelope = {**envelope, 'data': seal_document(self.scope, envelope['vault_id'], key, rows)}
        self.replace(snapshot, envelope)
        self.unlocked(envelope, key)

    def replace(self, snapshot, envelope):
        revision = snapshot['revision'] if snapshot else 0
        status, reply = self.request(PATH, {'expected_revision': revision, 'envelope': envelope})
        if status == 409:
            raise VaultConflict()
        self.confirm(status, reply, revision + 1, envelope)

    def confirm(self, status, reply, revision, envelope):
        if status != 200 or checked_snapshot(reply, self.scope) != (
                {'revision': revision, 'envelope': envelope} if envelope else None):
            raise VaultError('Wallet Server did not confirm the template vault update. Reload before trying again.')
        self.highest_revision = revision

    def recovery_prepare(self):
        with self.lock:
            if self.mode != 'locked' or self.future is None:
                raise VaultError('Sign in with the current account password before recovering a locked template vault.')
            snapshot = self.snapshot()
            if snapshot is None:
                raise VaultError('The template vault is missing. Sign in again.')
            envelope = snapshot['envelope']
            ident = secrets.token_hex(16)
            self.recovery = (ident, time.monotonic() + 120, snapshot)
            salt, kek = self.future
            return {'id': ident, 'scope': self.scope, 'vault_id': envelope['vault_id'],
                    'wrap': envelope['wrap'], 'salt': salt, 'wrapping_key': encode(kek)}

    def recovery_commit(self, ident, wrap):
        with self.lock:
            challenge, self.recovery = self.recovery, None
            if self.mode != 'locked' or not challenge or challenge[0] != ident or time.monotonic() >= challenge[1]:
                raise VaultError('Template recovery expired. Open recovery again.')
            snapshot = challenge[2]
            envelope = {**snapshot['envelope'], 'wrap': wrap}
            salt, kek = self.future
            if not isinstance(wrap, dict) or wrap.get('salt') != salt:
                raise VaultError('Invalid template recovery response.')
            try:
                key = open_wrap(self.scope, envelope['vault_id'], wrap, kek)
            except CryptoError:
                raise VaultError('Invalid template recovery response.') from None
            open_document(self.scope, envelope, key)
            self.replace(snapshot, envelope)
            self.unlocked(envelope, key)
            return self.status()

    def opaque_change(self, action, data):
        if not self.password_change or action not in ('begin', 'prove'):
            raise VaultError('This Wallet Server does not support desktop password changes.')
        expected = {'request'} if action == 'begin' else {'id', 'record', 'request'}
        opaque_fields(data, expected)
        status, reply = self.request(PATH + '/password/' + action, data)
        if status != 200:
            raise VaultError('Could not prepare the password change. Sign out and sign in again before retrying.')
        if not isinstance(reply, dict) or reply.get('server_id') != self.scope.split('/')[0] or reply.get('user_id') != self.scope.split('/')[1]:
            raise VaultError('Wallet Server returned a different account for the password change.')
        opaque_fields({k: reply.get(k) for k in ('id', 'response')}, {'id', 'response'})
        return {k: reply[k] for k in ('id', 'response', 'server_id')}

    def change_password(self, password, proof, salary=None):
        opaque_fields(proof, {'id', 'request'})
        with self.lock:
            if self.mode not in ('ready', 'empty') or not self.password_change:
                raise VaultError('Unlock the encrypted template vault before changing the account password.')
            snapshot = self.snapshot()
            self.readable(snapshot)
            envelope = snapshot['envelope'] if snapshot else None
            fresh = fresh_wrap_key(password)
            if envelope:
                envelope = {**envelope, 'wrap': wrap_key(self.scope, envelope['vault_id'], self.key, *fresh)}
            revision = snapshot['revision'] if snapshot else 0
            from contextlib import nullcontext
            with salary.lock if salary else nullcontext():
                salary_plan,future=salary.password_change(password) if salary else (None,None)
                value={**proof,'expected_revision':revision,'envelope':envelope}
                if salary_plan:
                    value['salary_plan']=salary_plan
                status,reply=self.request(PATH+'/password/commit',value)
                if status==200 and salary:
                    salary.password_changed(salary_plan,future)
            if status == 409:
                raise VaultConflict()
            self.confirm(status, reply, revision + 1 if envelope else 0, envelope)
            if envelope:
                self.unlocked(envelope, self.key)
            else:
                self.future = fresh
            return self.status()


def opaque_fields(value, keys):
    if not isinstance(value, dict) or set(value) != keys or any(
            not isinstance(x, str) or not 8 <= len(x) <= 4096 or not re.fullmatch(r'[A-Za-z0-9+/=_-]+', x)
            for x in value.values()):
        raise VaultError('Invalid password change protocol message.')
