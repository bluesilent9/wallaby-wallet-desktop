"""Publish already signed transactions; never create signatures or unlock keys."""
import threading,time
from approval_store import digest,MAX_ITEMS
from wallet_ops import rpc
from diagnostics import LocalActionFailure
from desktop_automatic_send import KIND, fence_key, verify
from workflow_diagnostics import approval_trace

class Broadcasts:
    def __init__(self,core,store,can_run=lambda:True):self.core=core;self.store=store;self.can_run=can_run;self.lock=threading.Lock();self.thread=None
    @property
    def active(self):return bool(self.thread and self.thread.is_alive())
    def start(self,node_id=None,session_active=lambda:False):
        with self.lock:
            if self.active or not self.can_run():return
            keys=[]
            for key,row in self.store.read()['pending'].items():
                proposal=row['proposal']
                if (proposal['kind']=='broadcast_transaction' and 'desktop_workflow' not in proposal
                        and row['state']=='pending'):
                    keys.append((key,False))
                elif (proposal['kind']==KIND and proposal['node_id']==node_id and session_active()
                      and row['state'] in ('pending','attempted')
                      and row.get('next_check',0)<=time.monotonic()):
                    keys.append((key,True))
                if len(keys)==4:
                    break
            if not keys:return
            self.thread=threading.Thread(target=self.run,args=(keys,node_id,session_active),daemon=True,name='signed-transaction-broadcast');self.thread.start()
    def run(self,keys,node_id,session_active):
        for key,automatic in keys:
            try:
                if automatic:
                    self.process_raw(key,node_id,session_active)
                else:
                    self.process(key)
            except Exception:
                # A storage failure retains the attempted request. It must not
                # result in an invisible retry of an uncertain send RPC.
                from activity_log import event
                event('transaction.broadcast','Automatic broadcast stopped; local outcome retained. No uncertain send was repeated.')
    def known(self,txid):
        try:
            if isinstance(rpc(self.core,'getmempoolentry',[txid]),dict):return True
        except (ValueError,OSError):pass
        try:
            result=rpc(self.core,'getrawtransaction',[txid,True])
            return isinstance(result,dict) and result.get('txid')==txid and result.get('confirmations',0)>0
        except (ValueError,OSError):return False
    def finish(self,key,p,status,message):
        payload={'request_hash':key,'status':status,'txid':p['txid'],**({'message':message} if status=='error' else {})}
        item={'kind':'broadcast_result','payload':payload};ident=digest(item)
        with self.store.edit() as saved:
            if len(saved['outbox'])>=MAX_ITEMS:raise ValueError('Wallet Server outbox is full; broadcast outcome retained for reconciliation.')
            saved['outbox'][ident]=item
            saved['completed'][key]={'kind':'broadcast_transaction','at':time.time(),'proposal':p,'artifact_psbt':p.get('psbt'),'artifact_txid':p['txid'],'status':status,'message':message,'automatic':True,'outbox_id':ident,'delivery':'queued'}
            saved['pending'].pop(key,None)
        if p['kind']==KIND:
            approval_trace(p,key,'local_broadcast','confirmed' if status=='broadcast' else 'refused',
                           reason='broadcast' if status=='broadcast' else 'core_rpc_refused')
            return payload
        from activity_log import event
        event('transaction.broadcast',('Core confirmed broadcast' if status=='broadcast' else 'Broadcast refused or uncertain')+' · request='+key[:12])
        return payload
    def process(self,key):
        from cancellation import blocked
        with self.store.edit() as saved:
            row=saved['pending'].get(key)
            if not self.can_run() or not row or row['proposal']['kind']!='broadcast_transaction' or 'desktop_workflow' in row['proposal'] or row.get('withdrawn') or blocked(saved,row['proposal']):return
            p=row['proposal']
            if row['state']!='pending':return # Never repeat an attempted send.
            if len(saved['outbox'])>=MAX_ITEMS:return
            row['state']='attempted'
        sending=False
        try:
            if rpc(self.core,'getblockchaininfo')['chain']!=p['chain']:raise LocalActionFailure('broadcast_network','The signed transaction network does not match this node.')
            final=rpc(self.core,'finalizepsbt',[p['psbt']])
            if not isinstance(final,dict) or final.get('complete') is not True or not isinstance(final.get('hex'),str):raise LocalActionFailure('broadcast_unsigned','The PSBT is not fully signed. No transaction was broadcast.')
            if rpc(self.core,'decoderawtransaction',[final['hex']]).get('txid')!=p['txid']:raise LocalActionFailure('broadcast_identity','The completed transaction does not match the requested TXID. Nothing was broadcast.')
            if self.known(p['txid']):return self.finish(key,p,'broadcast','Core already has this exact transaction.')
            verdict=rpc(self.core,'testmempoolaccept',[[final['hex']]])
            if not isinstance(verdict,list) or len(verdict)!=1 or verdict[0].get('allowed') is not True:
                if self.known(p['txid']):return self.finish(key,p,'broadcast','Core already has this exact transaction.')
                raise LocalActionFailure('broadcast_refused','Bitcoin Core did not accept the completed transaction. Check its inputs, fee and locktime; no send was made.')
            # Honour a cancellation received during preflight, before submission.
            current=self.store.read()
            if not self.can_run() or blocked(current,p) or current['pending'].get(key,{}).get('withdrawn'):raise LocalActionFailure('broadcast_cancelled','This broadcast was cancelled before submission. Nothing was sent.')
            sending=True;txid=rpc(self.core,'sendrawtransaction',[final['hex']])
            if txid!=p['txid']:raise ValueError('Unexpected send result.')
        except Exception as error:
            if sending:
                if self.known(p['txid']):return self.finish(key,p,'broadcast','Core confirmed this exact transaction after an interrupted reply.')
                message='Broadcast outcome is uncertain. No send was retried. Check this TXID on the node or Mempool before any new attempt.'
            else:message=str(error) if isinstance(error,LocalActionFailure) else 'Core could not verify the completed transaction. No send was made. Check node readiness and retry from Wallet Server when resolved.'
            return self.finish(key,p,'error',message)
        return self.finish(key,p,'broadcast','Core accepted this exact transaction for broadcast.')

    def known_raw(self,proposal):
        try:
            result=rpc(self.core,'getrawtransaction',[proposal['txid'],False],timeout=5)
            return result==proposal['raw_tx']
        except (ValueError,OSError):
            return False

    def process_raw(self,key,node_id,session_active):
        from cancellation import blocked
        from types import SimpleNamespace

        current=self.store.read()
        row=current['pending'].get(key)
        if not row or not self.can_run() or not session_active() or len(current['outbox'])>=MAX_ITEMS:
            return
        proposal=row['proposal']
        if proposal['kind']!=KIND or proposal['node_id']!=node_id or row.get('withdrawn') or blocked(current,proposal):
            return
        fence=fence_key(proposal)
        previous=self.store.persistence.operation({'method':'read_broadcast_fences'})['fences'].get(fence)
        if previous and previous!=key:
            return self.finish(key,proposal,'error','The relay differs from a previously pinned broadcast attempt.')
        if previous==key:
            with self.store.edit() as saved:
                saved['pending'][key].update(state='attempted',next_check=time.monotonic()+20)
            if self.known_raw(proposal):
                return self.finish(key,proposal,'broadcast','Core independently returned the exact broadcast bytes.')
            return

        raw=proposal['raw_tx']
        try:
            verify(SimpleNamespace(core=self.core,store=self.store),proposal)
            verdict=rpc(self.core,'testmempoolaccept',[[raw]],timeout=10)
            if (not isinstance(verdict,list) or len(verdict)!=1 or not isinstance(verdict[0],dict)
                    or verdict[0].get('allowed') is not True or verdict[0].get('txid')!=proposal['txid']):
                raise ValueError('Core preflight refused the bound transaction.')
        except Exception:
            # No submission occurred. Do not expose a Core error containing private data.
            if session_active():
                return self.finish(key,proposal,'error','The selected node did not verify this transaction for broadcast.')
            return

        with self.store.edit() as saved:
            pending=saved['pending'].get(key)
            if (not pending or pending['state']!='pending' or pending.get('withdrawn')
                    or not session_active() or blocked(saved,proposal)
                    or len(saved['outbox'])>=MAX_ITEMS):
                return
            self.store.persistence.operation({'method':'pin_broadcast','key':fence,'proposal':key})
            pending.update(state='attempted',next_check=time.monotonic()+20)

        # Persist the exact replay fence before calling Core. On any uncertain
        # exit subsequent passes only reconcile by exact raw bytes.
        if not session_active() or not self.can_run() or key not in self.store.read()['pending']:
            return
        approval_trace(proposal,key,'local_broadcast','started',reason='attempted')
        try:
            result=rpc(self.core,'sendrawtransaction',[raw],timeout=20)
            if result==proposal['txid']:
                return self.finish(key,proposal,'broadcast','Core accepted the exact finalized transaction.')
        except (ValueError,OSError):
            pass
        if self.known_raw(proposal):
            return self.finish(key,proposal,'broadcast','Core independently returned the exact broadcast bytes.')
        else:
            approval_trace(proposal,key,'local_broadcast','unconfirmed',reason='response',quiet=True)
