"""One private transaction draft per verified account and storage location."""
import json
import re
import threading

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from nacl.exceptions import CryptoError

from desktop_templates import clean_diagram
from desktop_vault import MAX_CLEAR, MAX_REVISION, SCOPE_RE, VaultError, decode, decrypt, seal, sealed_parts, template_name

PATH = '/api/client/v1/transaction-draft'
PREPARE_UNAVAILABLE = 'Transaction preparation needs a separate Desktop workflow on Wallet Server.'


class DraftConflict(VaultError):
    def __init__(self):
        super().__init__('The Desktop draft changed elsewhere. Reload the saved draft before editing.')


def clean_draft(value):
    if not isinstance(value, dict) or set(value) != {'draftId', 'nodes', 'edges', 'template'}:
        raise VaultError('Invalid Desktop transaction draft.')
    ident = value['draftId']
    if not isinstance(ident, str) or not re.fullmatch(r'[A-Za-z0-9-]{1,100}', ident):
        raise VaultError('Invalid Desktop draft identifier.')
    template = value['template']
    if template is not None:
        if (not isinstance(template, dict) or set(template) != {'id', 'name', 'revision'} or
                not isinstance(template['id'], str) or not re.fullmatch(r'(?:sync:)?[0-9a-f]{32}', template['id']) or
                type(template['revision']) is not int or not 1 <= template['revision'] <= MAX_REVISION):
            raise VaultError('Invalid Desktop draft template reference.')
        template = {**template, 'name': template_name(template['name'])}
    diagram = clean_diagram(value)
    return {'draftId': ident, **diagram, 'template': template}


def revision_number(value, *, limit=MAX_REVISION):
    if type(value) is not int or not 0 <= value <= limit:
        raise VaultError('Invalid Desktop draft revision.')
    return value


def checked_record(value):
    if not isinstance(value, dict) or set(value) != {'revision', 'draft'}:
        raise VaultError('Invalid encrypted Desktop draft record.')
    revision = revision_number(value['revision'])
    if value['draft'] is not None:
        if revision == 0:
            raise VaultError('Invalid encrypted Desktop draft revision.')
        sealed_parts(value['draft'], 2, MAX_CLEAR)
    return value


def draft_key(scope, storage, master):
    if not SCOPE_RE.fullmatch(scope) or storage not in ('device', 'server'):
        raise VaultError('Invalid Desktop draft account binding.')
    purpose = f'wallaby-desktop-transaction-draft/v1/{scope}/{storage}'
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
               info=(purpose+'/key').encode('ascii')).derive(master)
    return key, purpose


def seal_draft(scope, storage, revision, draft, master):
    raw = json.dumps(clean_draft(draft), ensure_ascii=False, allow_nan=False,
                     separators=(',', ':')).encode('utf-8')
    if len(raw) > MAX_CLEAR:
        raise VaultError('The Desktop draft exceeds its 1 MiB size limit.')
    key, purpose = draft_key(scope, storage, master)
    return seal(key, raw, (purpose+'/revision/'+str(revision)).encode('ascii'))


def open_draft(scope, storage, record, master):
    key, purpose = draft_key(scope, storage, master)
    nonce, payload = sealed_parts(record['draft'], 2, MAX_CLEAR)
    try:
        raw = decrypt(payload, (purpose+'/revision/'+str(record['revision'])).encode('ascii'), nonce, key)
        return clean_draft(json.loads(raw))
    except (CryptoError, ValueError, TypeError, RecursionError):
        raise VaultError('The encrypted Desktop draft could not be verified. It was left unchanged.') from None


class DraftSession:
    def __init__(self, vault, local, verify):
        self.vault = vault
        self.scope = vault.scope
        self.local = local
        self.verify = verify
        self.lock = threading.RLock()
        self.remote_seen = False
        self.remote_revision = 0

    def remote_record(self, status, reply):
        if status != 200:
            raise VaultError('Wallet Server did not confirm the encrypted Desktop draft. Reload before retrying.')
        if (not isinstance(reply, dict) or set(reply) != {'version','server_id','revision','draft'} or
                type(reply['version']) is not int or reply['version'] != 1 or reply['server_id'] != self.scope.split('/')[0]):
            raise VaultError('Wallet Server returned an incompatible Desktop draft response.')
        record = checked_record({k: reply[k] for k in ('revision','draft')})
        if record['revision'] < self.remote_revision:
            raise VaultError('Wallet Server returned an older Desktop draft revision.')
        self.remote_revision = record['revision']
        self.remote_seen = True
        return record

    def select(self):
        self.verify()
        local = checked_record(self.local('draft.read', {'scope':self.scope}))
        if local['draft'] is not None:
            return 'device', local
        if self.vault.mode == 'unchecked':
            raise VaultError('Sign in with your account password before opening a Desktop draft.')
        status, reply = self.vault.request(PATH)
        if status == 404 and not self.remote_seen:
            return 'device', local
        return 'server', self.remote_record(status, reply)

    def key(self, storage, create=False):
        if storage == 'device':
            self.verify()
            result = self.local('draft.key', {'scope':self.scope,'create':create})
            return decode(result['key'], 32, 32)
        return self.vault.draft_master(create=create)

    def public(self, storage, record):
        if record['draft'] is None:
            draft = None
        else:
            draft = open_draft(self.scope, storage, record, self.key(storage))
        return {'storage':storage,'revision':record['revision'],'draft':draft}

    def read(self):
        with self.lock:
            return self.public(*self.select())

    def update(self, request):
        if not isinstance(request, dict) or set(request) != {'storage','revision','draft'}:
            raise VaultError('Invalid Desktop draft update.')
        expected = revision_number(request['revision'], limit=MAX_REVISION-1)
        draft = clean_draft(request['draft']) if request['draft'] is not None else None
        with self.lock:
            storage, record = self.select()
            if storage != request['storage'] or record['revision'] != expected:
                raise DraftConflict()
            if draft is None and record['draft'] is None:
                return self.public(storage,record)
            if record['draft'] is not None:
                # A locked, misbound or corrupted draft cannot be overwritten.
                self.public(storage,record)
            envelope = None
            if draft is not None:
                envelope = seal_draft(self.scope, storage, expected+1, draft,
                                      self.key(storage, create=record['draft'] is None))
            self.verify()
            value = {'expected_revision':expected,'draft':envelope}
            if storage == 'device':
                result = self.local('draft.write',{'scope':self.scope,**value})
                if result.get('conflict') is True:
                    raise DraftConflict()
                saved = checked_record(result)
            else:
                status, reply = self.vault.request(PATH, value)
                if status == 409:
                    raise DraftConflict()
                saved = self.remote_record(status, reply)
            if saved != {'revision':expected+1,'draft':envelope}:
                raise VaultError('The Desktop draft update could not be confirmed. Reload before retrying.')
            return {'storage':storage,'revision':expected+1,'draft':draft}
