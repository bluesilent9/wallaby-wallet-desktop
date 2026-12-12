"""Private cross-process inbox/outbox. Incoming data is never an RPC command.

Content hashes, rather than remote IDs, identify denials and immutable proposals.
A disconnected/restarted session cannot silently replay a local wallet operation.
"""
import contextlib, copy, fcntl, hashlib, json, os, tempfile, time
from pathlib import Path
from configuration import Config

MAX_ITEMS=128
DESKTOP_TERMINAL_DECLINE='desktop_terminal_decline_v1'
DESKTOP_WITHDRAW='desktop_workflow_withdraw_v1'
WITHDRAW_KIND='desktop_workflow_withdraw'
WITHDRAW_RECEIPT='desktop_workflow_withdrawn'


def desktop_decline_item(key, terminal=True):
    payload={'request_hash':key,'status':'denied','message':'Denied locally.'}
    if terminal:
        payload['terminal_unattempted']=True
    return {'kind':'partial_sign_result','payload':payload}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def title(p):
    if p.get('kind')=='wallet_retire' and p.get('version')==3:
        return ('Preserve history: '+p['archive_label']+' → '+p['wallet']) if p['phase']=='preserve' else 'Delete empty copies: '+p['wallet']
    if p.get('kind')=='archive_cancel':return 'Cancel archive: '+p['wallet']
    if p.get('kind')=='destroy_disc' and p.get('version')==2:return p['label']
    return p.get('wallet',p.get('public_wallet',{}).get('wallet_name',p.get('name',p.get('proposal',{}).get('name',''))))

class Store:
    def __init__(self,root=None,persistence=None):
        from protected_memory import required,root as secure_root
        self.root=Path(root or (secure_root()/'state' if required() else Config().root));self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        from protected_memory import inside
        if inside():self.identity_root=Config().root
        self.path=self.root/'approvals.json'
        if persistence is None and required():
            from denial_storage import Client
            persistence=Client()
        self.persistence=persistence
    @contextlib.contextmanager
    def edit(self):
        with (self.root/'approvals.lock').open('a') as lock:
            os.chmod(lock.name,0o600);fcntl.flock(lock,fcntl.LOCK_EX)
            state={'pending':{},'denied':{},'completed':{},'vaults':{},'outbox':{},'sync':'Waiting for Wallet Server extension support.'}
            if self.path.exists():state.update(json.loads(self.path.read_text()))
            record=None
            if self.persistence is not None:
                from denial_storage import overlay,project
                record=self.persistence.read();overlay(state,record)
            yield state
            if record is not None:
                updated=project(state,record['revision'])
                if updated!=record:
                    updated['revision']+=1;committed=self.persistence.commit(record['revision'],updated);overlay(state,committed)
            raw=json.dumps(state,allow_nan=False)
            if len(raw.encode())>16*1024*1024:raise ValueError('Local approval storage is full. Remove completed records before continuing.')
            fd,name=tempfile.mkstemp(dir=self.root)
            try:
                with os.fdopen(fd,'w') as f:f.write(raw);f.flush();os.fsync(f.fileno())
                os.replace(name,self.path)
            finally:
                if os.path.exists(name):os.unlink(name)
    def read(self):
        with self.edit() as s:return copy.deepcopy(s)
    def receive(self,proposal,*,terminal_capable=False):
        from vault_policy import validate_proposal
        p=validate_proposal(proposal)
        if p['kind']=='wallet_sync_offers':raise ValueError('Public wallet offers are not authorisation requests. Apply their authenticated snapshot separately.')
        if p['kind']=='wallet_rename_queue':
            from rename_requests import snapshot
            snapshot(self,p);return True
        if p['kind']=='wallet_archive_queue':
            from archive_requests import snapshot
            snapshot(self,p);return True
        if p['kind']=='wallet_sync_queue':
            from sync_queue import apply_snapshot
            apply_snapshot(self,p['revision'],p['requests']);return True
        key=digest(p)
        with self.edit() as s:
            from cancellation import blocked
            from lifecycle_preferences import blocked as lifecycle_blocked
            if blocked(s,p) or lifecycle_blocked(s,p):return False
            if p['kind']=='wallet_transfer' and p['direction']=='receive':
                from sync_preferences import policy_id
                if policy_id(p) in s.get('sync_exclusions',{}):return False
            decision=s.get('desktop_signing',{}).get(key)
            if (key in s['denied'] or key in s['completed'] or key in s['pending']
                    or key in s.get('desktop_withdrawals',{}) or decision in ('declined','acknowledged')):
                return False
            if terminal_capable and self.persistence is not None and p['kind']=='sign_psbt_partial' and 'desktop_workflow' in p:
                decisions=s.setdefault('desktop_signing',{})
                if len(decisions)<4096:
                    decisions.setdefault(key,'received')
            if p['kind']=='vault_sync' and digest(p['vault']) in s['vaults']:return False
            if len(s['pending'])>=MAX_ITEMS:raise ValueError('Authorisation queue is full.')
            s['pending'][key]={'proposal':p,'received':time.time(),'state':'pending'}
        return True
    def withdraw_desktop(self, key):
        from desktop_transaction_preparation import hex_id
        if self.persistence is None or not hex_id(key,64):
            raise ValueError('Desktop withdrawal requires durable protected storage and an exact approval hash.')
        with self.edit() as saved:
            record=saved['pending'].get(key) or saved['completed'].get(key)
            if record:
                proposal=record.get('proposal',{})
                if 'desktop_workflow' not in proposal:
                    raise ValueError('Desktop withdrawal cannot change an unrelated approval.')
            saved.setdefault('desktop_withdrawals',{}).setdefault(key,False)
            saved.get('desktop_signing',{}).pop(key,None)
    def deny(self,key):
        if self.read()['pending'][key]['proposal']['kind']=='wallet_retire':
            from lifecycle_preferences import deny
            return deny(self,key)
        with self.edit() as s:
            if s['pending'][key]['proposal']['kind']=='archive_cancel':raise ValueError('Archive cancellation requires local disc cleanup confirmation.')
            if s['pending'][key]['proposal']['kind']=='builder_cancel':raise ValueError('Choose Delete and Cancel or Backup and Cancel locally.')
            if s['pending'][key]['proposal']['kind']=='wallet_retire' and s['pending'][key]['state']!='pending':raise ValueError('This extinction operation was attempted or has an uncertain outcome. Inspect Core and reconcile it; it cannot be relabelled as an unstarted denial.')
            if s.get('active_transfer')==key:raise ValueError('Cancel the active transfer on Synchronisation first.')
            if s['pending'][key]['proposal']['kind']=='wallet_transfer':raise ValueError('Only Wallet Server can remove synchronisation requests. Uncheck a wallet to leave it pending.')
            row=s['pending'][key]
            decisions=s.get('desktop_signing',{})
            if decisions.get(key)=='received' and row['state']=='pending' and not row.get('withdrawn') and key not in s['completed']:
                decisions[key]='declined'
            row=s['pending'].pop(key)
            from denial_storage import display
            kind=row['proposal']['kind'];s['denied'][key]={'proposal':{'kind':kind},'wallet_name':display(row['proposal'])}
            result_kind={'sign_psbt_partial':'partial_sign_result','broadcast_transaction':'broadcast_result','wallet_transfer':'wallet_transfer_result','wallet_retire':'wallet_retirement_result'}.get(kind)
            if result_kind:
                phase={'phase':row['proposal']['phase'],'manifest_hash':row['proposal']['manifest_hash']} if kind=='wallet_retire' and row['proposal'].get('version')==3 else {}
                if decisions.get(key)!='declined':
                    item={'kind':result_kind,'payload':{'request_hash':key,'status':'denied','message':'Denied locally.',**phase}}
                    s['outbox'][digest(item)]=item
            if len(s['denied'])>MAX_ITEMS:raise ValueError('Denied request list is full; remove a record first.')
    def forget(self,key):
        with self.edit() as s:s['denied'].pop(key,None)
    def queue(self,kind,payload):
        item={'kind':kind,'payload':payload};key=digest(item)
        with self.edit() as s:
            if len(s['outbox'])>=MAX_ITEMS:raise ValueError('Wallet Server outbox is full; connect and synchronise first.')
            s['outbox'][key]=item
        return key
