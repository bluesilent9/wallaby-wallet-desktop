"""Profile-scoped opaque salary plans with a separate password-wrapped data key."""
import json
import secrets
import threading

from desktop_vault import (Argon2id, CryptoError, KDF_SLOT, MAX_CLEAR, MAX_REVISION, VaultError,
                           ID_RE, SCOPE_RE, decrypt, encode, seal, sealed_parts, wrap_parts)
from salary_calculator.salary_planning import clean_inputs

PATH='/api/client/v1/salary-vault'


def derive(password,salt):
    if not isinstance(password,str) or not 1<=len(password)<=1024:
        raise VaultError('Enter a valid account password.')
    with KDF_SLOT:
        return Argon2id(salt=salt,length=32,iterations=3,lanes=4,memory_cost=65536,
                        ad=b'Wallaby Desktop Salary Vault v1').derive(password.encode('utf-8'))


def purpose(scope,ident,kind):
    if not SCOPE_RE.fullmatch(scope) or not ID_RE.fullmatch(ident):
        raise VaultError('Invalid salary vault identity.')
    return f'wallaby-desktop-salary-vault/v1/{scope}/{ident}/{kind}'.encode('ascii')


def open_key(scope,envelope,password):
    salt,nonce,box=wrap_parts(envelope['wrap'])
    return decrypt(box,purpose(scope,envelope['vault_id'],'wrap'),nonce,derive(password,salt))


def fresh_wrap(password):
    salt=secrets.token_bytes(16)
    return salt,derive(password,salt)


def wrap(scope,ident,key,wrapping):
    salt,kek=wrapping
    return {'salt':encode(salt),**seal(kek,key,purpose(scope,ident,'wrap'))}


def checked_snapshot(value,server_id):
    if (not isinstance(value,dict) or set(value)!={'version','server_id','revision','envelope','legacy_revision','recovery_required'}
            or type(value['version']) is not int or value['version']!=1 or value['server_id']!=server_id
            or type(value['revision']) is not int or not 0<=value['revision']<=MAX_REVISION
            or type(value['recovery_required']) is not bool):
        raise VaultError('Wallet Server returned invalid salary vault metadata.')
    envelope=value['envelope']
    legacy=value['legacy_revision']
    if (legacy is not None and (type(legacy) is not int or not 0<=legacy<=MAX_REVISION or envelope is not None)
            or (value['revision']==0)!=(envelope is None) or value['recovery_required'] and envelope is None):
        raise VaultError('Wallet Server returned inconsistent salary vault metadata.')
    if envelope is not None:
        if (not isinstance(envelope,dict) or set(envelope)!={'vault_id','wrap','data'}
                or not isinstance(envelope['vault_id'],str) or not ID_RE.fullmatch(envelope['vault_id'])):
            raise VaultError('Invalid salary plan envelope.')
        wrap_parts(envelope['wrap'])
        sealed_parts(envelope['data'],2,MAX_CLEAR)
    return value


class SalaryVault:
    def __init__(self,scope,request):
        self.scope=scope
        self.request=request
        self.lock=threading.RLock()
        self.key=None
        self.envelope=None
        self.revision=0
        self.wrapping=None
        self.bad_wrap=False

    def snapshot(self):
        code,value=self.request(PATH,None)
        if code==404:
            raise VaultError('This Wallet Server does not support encrypted salary plans.')
        if code!=200:
            raise VaultError('Encrypted salary plan is unavailable. Sign in or retry when Wallet Server is reachable.')
        snapshot=checked_snapshot(value,self.scope.split('/')[0])
        if snapshot['revision']<self.revision:
            raise VaultError('Wallet Server returned an older salary plan.')
        return snapshot

    def activate(self,password):
        with self.lock:
            snapshot=self.snapshot()
            envelope=snapshot['envelope']
            self.key=None
            self.bad_wrap=False
            self.wrapping=None
            if envelope:
                try:
                    self.key=open_key(self.scope,envelope,password)
                except CryptoError:
                    self.bad_wrap=True
                if self.key:
                    self.open_plan(envelope,self.key)
            if not envelope or snapshot['recovery_required']:
                self.wrapping=fresh_wrap(password)
            self.envelope=envelope
            self.revision=snapshot['revision']

    def open_plan(self,envelope,key):
        nonce,payload=sealed_parts(envelope['data'],2,MAX_CLEAR)
        try:
            value=json.loads(decrypt(payload,purpose(self.scope,envelope['vault_id'],'data'),nonce,key))
            if set(value)!={'started','inputs'} or type(value['started']) is not bool:
                raise ValueError('Invalid salary plan.')
            return {'started':value['started'],'inputs':clean_inputs(value['inputs']) if value['started'] else {}}
        except (CryptoError,ValueError,TypeError):
            raise VaultError('The salary plan ciphertext could not be verified. The plan was left intact.') from None

    def encode_plan(self,ident,key,started,inputs):
        data={'started':started,'inputs':clean_inputs(inputs) if started else {}}
        raw=json.dumps(data,separators=(',',':'),allow_nan=False).encode()
        if len(raw)>MAX_CLEAR:
            raise VaultError('Salary plan exceeds its size limit.')
        return seal(key,raw,purpose(self.scope,ident,'data'))

    def write(self,snapshot,envelope,action='save'):
        value={'action':action,'expected_revision':snapshot['revision'],'legacy_revision':snapshot['legacy_revision'],
               'envelope':envelope}
        try:
            code,result=self.request(PATH,value)
            if code==409:
                raise VaultError('Your salary plan changed in another session. Reopen Salary Builder before editing.')
            if code==428:
                raise VaultError('Sign out and sign in again to confirm this salary vault operation.')
            if code!=200:
                raise VaultError('Wallet Server did not confirm the salary plan update.')
            result=checked_snapshot(result,self.scope.split('/')[0])
        except (ValueError,OSError):
            # A lost acknowledgement is reconciled without replaying the mutation.
            try:
                result=self.snapshot()
            except (ValueError,OSError):
                raise VaultError('Could not confirm the salary plan update. Reopen Salary Builder to check it.') from None
            if result['envelope']!=envelope or result['revision']!=snapshot['revision']+1:
                raise
        if result['envelope']!=envelope or result['revision']!=snapshot['revision']+1:
            raise VaultError('Wallet Server did not confirm the exact salary plan update.')
        self.envelope=envelope
        self.revision=result['revision']

    def load(self):
        with self.lock:
            snapshot=self.snapshot()
            if snapshot['legacy_revision'] is not None:
                if not self.wrapping:
                    raise VaultError('Sign out and sign in again before migrating this salary plan.')
                code,legacy=self.request(PATH+'/migrate',{'expected_revision':0,'legacy_revision':snapshot['legacy_revision']})
                if code!=200:
                    raise VaultError('Sign in again to migrate this salary plan. The original plan was retained.')
                if (not isinstance(legacy,dict) or set(legacy)!={'version','server_id','legacy_revision','inputs'}
                        or legacy['version']!=1 or legacy['server_id']!=self.scope.split('/')[0]
                        or legacy['legacy_revision']!=snapshot['legacy_revision']):
                    raise VaultError('Wallet Server returned an inconsistent legacy salary plan.')
                return self.new(snapshot,True,legacy['inputs'])
            envelope=snapshot['envelope']
            if not envelope:
                if not self.wrapping:
                    raise VaultError('Sign in again to unlock Salary Builder.')
                return {'revision':0,'started':False,'inputs':{}}
            if snapshot['recovery_required']:
                return {'revision':snapshot['revision'],'recovery_required':True,
                        'can_replace':bool(self.bad_wrap and self.wrapping and envelope==self.envelope)}
            if not self.key or not self.envelope or any(envelope[k]!=self.envelope[k] for k in ('vault_id','wrap')):
                raise VaultError('Sign in again to unlock this salary plan. The plan was left intact.')
            value=self.open_plan(envelope,self.key)
            self.envelope=envelope
            self.revision=snapshot['revision']
            return {'revision':self.revision,**value}

    def new(self,snapshot,started,inputs,action='save'):
        ident=secrets.token_hex(16)
        key=secrets.token_bytes(32)
        self.write(snapshot,{'vault_id':ident,'wrap':wrap(self.scope,ident,key,self.wrapping),
                             'data':self.encode_plan(ident,key,started,inputs)},action)
        self.key=key
        self.wrapping=None
        self.bad_wrap=False
        return {'revision':self.revision,**self.open_plan(self.envelope,key)}

    def save(self,action,revision,inputs):
        with self.lock:
            snapshot=self.snapshot()
            if (type(revision) is not int or snapshot['revision']!=revision or self.revision!=revision
                    or snapshot['legacy_revision'] is not None or snapshot['recovery_required']):
                raise VaultError('Your salary plan changed. Reopen Salary Builder before editing.')
            started=action!='reset'
            envelope=snapshot['envelope']
            if not envelope:
                if not self.wrapping:
                    raise VaultError('Sign in again before starting the salary plan.')
                return self.new(snapshot,started,inputs)
            if not self.key or envelope!=self.envelope:
                raise VaultError('Sign in again before editing this salary plan.')
            self.write(snapshot,{**envelope,'data':self.encode_plan(envelope['vault_id'],self.key,started,inputs)})
            return {'revision':self.revision,**self.open_plan(self.envelope,self.key)}

    def recover(self,revision,previous=None,replace=False):
        with self.lock:
            snapshot=self.snapshot()
            if (snapshot['revision']!=revision or not snapshot['recovery_required'] or not self.wrapping
                    or snapshot['envelope']!=self.envelope):
                raise VaultError('Reopen Salary Builder and verify the recovery state.')
            if replace:
                if not self.bad_wrap:
                    raise VaultError('The current password has not established that this plan needs recovery.')
                return self.new(snapshot,False,{},'replace')
            envelope=snapshot['envelope']
            try:
                key=open_key(self.scope,envelope,previous)
            except CryptoError:
                raise VaultError('That previous password did not unlock the salary plan.') from None
            self.open_plan(envelope,key)
            self.write(snapshot,{**envelope,'wrap':wrap(self.scope,envelope['vault_id'],key,self.wrapping)},'rewrap')
            self.key=key
            self.bad_wrap=False
            self.wrapping=None
            return {'revision':self.revision,**self.open_plan(self.envelope,key)}

    def password_change(self,password):
        try:
            snapshot=self.snapshot()
        except VaultError:
            # Only an explicit missing endpoint permits the older protocol.
            code,_=self.request(PATH,None)
            if code==404:
                return None,None
            raise
        envelope=snapshot['envelope']
        if envelope is None:
            return None,fresh_wrap(password)
        if not self.key or envelope!=self.envelope or snapshot['recovery_required']:
            raise VaultError('Unlock the current salary plan before changing your account password.')
        self.open_plan(envelope,self.key)
        return {'expected_revision':snapshot['revision'],
                'wrap':wrap(self.scope,envelope['vault_id'],self.key,fresh_wrap(password))},None

    def password_changed(self,change,future):
        if change:
            self.envelope={**self.envelope,'wrap':change['wrap']}
            self.revision=change['expected_revision']+1
        else:
            self.wrapping=future
