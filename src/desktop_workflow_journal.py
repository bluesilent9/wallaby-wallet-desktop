"""Device-only encrypted continuation records for explicitly submitted workflows."""
import json

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from nacl.exceptions import CryptoError

from desktop_drafts import checked_record
from desktop_transaction_preparation import canonical
from desktop_transaction_review import ReviewError
from desktop_vault import MAX_CLEAR, decode, decrypt, seal, sealed_parts


class JournalConflict(ReviewError):
    pass


class WorkflowJournal:
    def __init__(self, scope, broker, verify):
        self.scope=scope
        self.broker=broker
        self.verify=verify
        self.purpose=('wallaby-desktop-transaction-workflow/v2/'+scope).encode('ascii')

    def key(self, create):
        master=self.broker('workflow.key',{'scope':self.scope,'create':create})['key']
        return HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=self.purpose+b'/key').derive(decode(master,32,32))

    def associated(self, revision):
        return self.purpose+b'/revision/'+str(revision).encode('ascii')

    def read(self):
        self.verify()
        row=checked_record(self.broker('workflow.read',{'scope':self.scope}))
        if row['draft'] is None:
            return row['revision'],{}
        nonce,encrypted=sealed_parts(row['draft'],2,MAX_CLEAR)
        try:
            value=json.loads(decrypt(encrypted,self.associated(row['revision']),nonce,self.key(False)))
            if not isinstance(value,dict) or len(value)>24:
                raise ValueError()
        except (CryptoError,ValueError,TypeError,RecursionError):
            raise ReviewError('The encrypted Desktop transaction continuation could not be verified.') from None
        return row['revision'],value

    def write(self, revision, value):
        self.verify()
        raw=canonical(value)
        if len(raw)>MAX_CLEAR:
            raise ReviewError('Desktop transaction continuation exceeds its local storage limit.')
        box=seal(self.key(revision==0),raw,self.associated(revision+1))
        row=self.broker('workflow.write',{'scope':self.scope,'expected_revision':revision,'draft':box})
        if row!={'revision':revision+1,'draft':box}:
            raise JournalConflict('This Desktop transaction changed in another session. Resume it before retrying.')
        return revision+1

    def erase(self, ident):
        """Drop only one checkpoint, preserving concurrent writes to other attempts."""
        for _ in range(3):
            revision, saved = self.read()
            existing = saved.get(ident)
            if existing is None or existing['saved_state'] == 'broadcast':
                return revision, saved
            del saved[ident]
            try:
                return self.write(revision, saved), saved
            except JournalConflict:
                continue
        raise JournalConflict('Wallet Server deleted the attempt, but Desktop storage changed. Click Delete Transaction again to finish removing the local review.')
