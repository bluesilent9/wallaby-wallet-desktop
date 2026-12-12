"""Optional Agent v2 exchange; v1 Wallet Server remains usable with read-only RPC.

The transport stores proposals and public results. It never imports or signs.
No retry ever repeats a wallet operation; only content-addressed data is retried.
"""
import time,threading

LOCAL_CANCELLATIONS=None
LOCAL_RETIREMENT=None
LOCAL_ARCHIVES=None
LOCAL_BROADCASTS=None
from peer_wallet import local_ipv6,active
from approval_store import (Store, DESKTOP_TERMINAL_DECLINE, DESKTOP_WITHDRAW,
                            WITHDRAW_KIND, WITHDRAW_RECEIPT, desktop_decline_item, digest)
from node_client import http_json,HTTPFailure

class Exchange:
    def __init__(self,port,token,store=None):self.port=port;self.token=token;self.store=store;self.unsupported=False;self.phase='local_outbox';self.proposal_kind='none';self.cancelled=lambda:False;self.node_id=None
    def once(self,previews=True,flush_preferences=True):
        if self.cancelled():return
        self.phase='local_outbox';self.proposal_kind='none'
        from protected_memory import required,inside
        if required() and not inside():
            from secure_bridge import call
            return call('exchange',self.port,self.token,timeout=40)
        if self.store is None:self.store=Store()
        if self.unsupported:return
        from transaction_requests import has_signatures
        with self.store.edit() as saved:
            for key,item in list(saved['outbox'].items()):
                old=item['kind']=='sign_result'
                if item['kind']=='transaction_builder_psbt':
                    try:old=has_signatures(item['payload']['psbt'])
                    except (ValueError,KeyError):old=True
                if old:saved.setdefault('legacy_exports',{})[key]=saved['outbox'].pop(key)
        state=self.store.read()
        from cancellation import held_item,blocked
        ordered=sorted(state['outbox'].items(),key=lambda pair:0 if pair[1]['kind']=='wallet_setup_identity' else 1 if pair[1]['kind'] in ('partial_sign_result','broadcast_result') else 2)
        items=[{'id':key,**row} for key,row in ordered if not held_item(state,row)][:8]
        body={'version':1,'outbox':items,'known_vaults':sorted(state['vaults'])[:128],'capabilities':['node_identity','partial_signing','desktop_preparation_sign_v1','broadcast','automatic_broadcast_v1','wallet_transfer','wallet_retirement_v3','archive_inventory_v1','wallet_retirement_cancel_v1','builder_cancellation_v1','wallet_archive_queue_v1','wallet_archive_cancel_v1','wallet_policy_refresh_v1','wallet_policy_refresh_batch_v1','wallet_policy_refresh_cancel_v1','wallet_rename_v1']}
        workflow_caps={'desktop_workflow_sign_v2','desktop_workflow_send_v2'}
        terminal_capable=self.store.persistence is not None and not getattr(self,'terminal_decline_unsupported',False)
        if terminal_capable:
            body['capabilities'].append(DESKTOP_TERMINAL_DECLINE)
        def include_declines(terminal):
            generic=getattr(self,'unpinned_declines',set())
            declines=[]
            for key,value in state.get('desktop_signing',{}).items():
                if value!='declined':
                    continue
                item=desktop_decline_item(key,terminal and key not in generic)
                declines.append({'id':digest(item),**item})
                if declines:
                    break
            return declines

        withdrawal_items=[]
        if self.store.persistence is not None and not getattr(self,'withdrawal_unsupported',False):
            body['capabilities'].append(DESKTOP_WITHDRAW)
            for key,acknowledged in state.get('desktop_withdrawals',{}).items():
                if not acknowledged:
                    item={'kind':WITHDRAW_RECEIPT,'payload':{'request_hash':key}}
                    withdrawal_items.append({'id':digest(item),**item})
                    break
        ordinary_items=items
        terminal_items=include_declines(terminal_capable)
        items=body['outbox']=(withdrawal_items+terminal_items+ordinary_items)[:8]
        from desktop_automatic_send import KIND as RAW_BROADCAST, CAPABILITY as AUTO_SEND
        from desktop_transaction_preparation import hex_id
        if (hex_id(self.node_id,32) and LOCAL_BROADCASTS is not None
                and LOCAL_BROADCASTS.store.path==self.store.path and self.store.persistence is not None):
            if getattr(self,'auto_send_supported',None) is None:
                try:
                    self.store.persistence.operation({'method':'read_broadcast_fences'})
                    self.auto_send_supported=True
                except (ValueError,OSError):
                    self.auto_send_supported=False
            if self.auto_send_supported and time.monotonic()>=getattr(self,'auto_send_retry',0):
                workflow_caps.add(AUTO_SEND)
        workflow_items={item['id'] for item in items if state['completed'].get(
            item['payload'].get('request_hash'),{}).get('proposal',{}).get('desktop_workflow')}
        raw_items={item['id'] for item in items if
                   state['completed'].get(item['payload'].get('request_hash'),{}).get(
                       'proposal',{}).get('kind')==RAW_BROADCAST}
        if AUTO_SEND not in workflow_caps:
            items=[item for item in items if item['id'] not in raw_items]
            body['outbox']=items
        if time.monotonic()>=getattr(self,'workflow_capability_retry',0):
            body['capabilities']+=sorted(workflow_caps)
        else:
            items=[item for item in items if item['id'] not in workflow_items]
            body['outbox']=items
        if time.monotonic()>=getattr(self,'offer_capability_retry',0):body['capabilities'].append('wallet_sync_offers_v1')
        if getattr(self.store,'peers',None):body['capabilities']+=['wallet_relay_v1','wallet_policy_refresh_relay_v1']
        from mobile_verification import legacy_facts_available
        if legacy_facts_available():body['capabilities'].append('wallet_mobile_verification_v1')
        if time.monotonic()-getattr(self,'address_checked',-60)>=30:
            self.address=local_ipv6();self.address_checked=time.monotonic()
        address=getattr(self,'address',None)
        if address:body['node_info']={'ipv6':address}
        from activity_log import event
        from workflow_diagnostics import approval_trace
        def delivery(item,outcome,**fields):
            request=item['payload'].get('request_hash')
            proposal=state['completed'].get(request,{}).get('proposal',{})
            operation='sign_delivery' if item['kind']=='partial_sign_result' else 'broadcast_delivery'
            approval_trace(proposal,request,operation,outcome,**fields)
        for item in items:
            if item['kind'] in ('partial_sign_result','broadcast_result') and item['id'] not in getattr(self,'signing_sent',set()):
                self.signing_sent=(getattr(self,'signing_sent',set()) if len(getattr(self,'signing_sent',set()))<128 else set())|{item['id']}
                if item['id'] in workflow_items:delivery(item,'requested')
                else:event('transaction.delivery','Sending '+('signed result' if item['kind']=='partial_sign_result' else 'broadcast result')+' · request='+item['payload']['request_hash'][:12])
        peers=getattr(self.store,'peers',None)
        if peers is not None:
            port,token=self.port,self.token
            peers.connect(lambda data:http_json(port,'/agent/v1/relay',data,token,timeout=10,response_limit=2*1024*1024),
                          binding=(port,token))
        self.phase='http'
        while True:
            started=time.monotonic()
            try:
                r=http_json(self.port,'/agent/v2/exchange',body,self.token,timeout=10)
                break
            except HTTPFailure as error:
                for item in items:
                    if item['id'] in workflow_items:
                        delivery(item,'refused',reason='http_status',http_status=error.status,started=started,quiet=True)
                if error.status==400 and error.safe_reason=='terminal_decline_unpinned':
                    unpinned={item['payload']['request_hash'] for item in items
                              if item['payload'].get('terminal_unattempted') is True}
                    if unpinned:
                        markers={item['id'] for item in terminal_items}
                        self.unpinned_declines=getattr(self,'unpinned_declines',set()) | unpinned
                        terminal_items=include_declines(terminal_capable)
                        items=body['outbox']=(terminal_items+[item for item in items if item['id'] not in markers])[:8]
                        continue
                if error.status==400 and error.safe_reason=='capabilities':
                    if DESKTOP_WITHDRAW in body['capabilities']:
                        body['capabilities'].remove(DESKTOP_WITHDRAW)
                        self.withdrawal_unsupported=True
                        withdrawal_ids={item['id'] for item in withdrawal_items}
                        withdrawal_items=[]
                        items=body['outbox']=[item for item in items if item['id'] not in withdrawal_ids]
                        continue
                    if DESKTOP_TERMINAL_DECLINE in body['capabilities']:
                        body['capabilities'].remove(DESKTOP_TERMINAL_DECLINE)
                        terminal_capable=False
                        self.terminal_decline_unsupported=True
                        markers={item['id'] for item in terminal_items}
                        terminal_items=include_declines(False)
                        items=body['outbox']=(terminal_items+[item for item in items if item['id'] not in markers])[:8]
                        continue
                    # A Server that supports v2 signing can still predate the
                    # automatic Send extension. Keep its signer interface live.
                    if AUTO_SEND in body['capabilities']:
                        body['capabilities'].remove(AUTO_SEND)
                        items=[item for item in items if item['id'] not in raw_items]
                        body['outbox']=items
                        self.auto_send_retry=time.monotonic()+60
                        continue
                    if workflow_caps.intersection(body['capabilities']):
                        body['capabilities']=[cap for cap in body['capabilities'] if cap not in workflow_caps]
                        items=[item for item in items if item['id'] not in workflow_items]
                        body['outbox']=items
                        self.workflow_capability_retry=time.monotonic()+60
                        continue
                    if 'wallet_sync_offers_v1' in body['capabilities']:
                        body['capabilities'].remove('wallet_sync_offers_v1')
                        self.offer_capability_retry=time.monotonic()+60
                        with self.store.edit() as saved:saved['sync_offer_server_support']=False;saved['sync_offers_received']=False;saved.pop('sync_offers',None)
                        continue
                if error.status in (404,405,501):
                    self.unsupported=True
                    with self.store.edit() as s:s['sync']='Wallet Server does not yet support vault/signing exchange. Public data and unsigned PSBT exports remain queued locally.'
                    return
                raise
            except (ValueError,OSError) as error:
                for item in items:
                    if item['id'] in workflow_items:
                        delivery(item,'unconfirmed',reason='timeout' if isinstance(error,TimeoutError) else 'transport',
                                 started=started,quiet=True)
                raise
        if 'wallet_sync_offers_v1' in body['capabilities']:
            with self.store.edit() as saved:saved['sync_offer_server_support']=True
        if self.cancelled():return
        self.phase='response'
        if not isinstance(r,dict) or set(r)!={'version','accepted','proposals'} or type(r['version']) is not int or r['version']!=1 or not isinstance(r['accepted'],list) or not isinstance(r['proposals'],list) or len(r['proposals'])>16:raise ValueError('Invalid Wallet Server exchange response.')
        sent={i['id'] for i in items}
        if any(not isinstance(k,str) or k not in sent for k in r['accepted']):raise ValueError('Wallet Server acknowledged an item that was not sent.')
        for item in items:
            if item['id'] in workflow_items and item['id'] not in r['accepted']:
                delivery(item,'unconfirmed',reason='unacknowledged',started=started,quiet=True)
        # A valid acknowledgement is independent of unrelated proposals in this
        # response. Record delivery before processing a new proposal can fail.
        with self.store.edit() as saved:
            for key in r['accepted']:
                withdrawn=next((item for item in withdrawal_items if item['id']==key),None)
                if withdrawn:
                    request=withdrawn['payload']['request_hash']
                    if request in saved['desktop_withdrawals']:
                        saved['desktop_withdrawals'][request]=True
                    continue
                terminal=next((item for item in terminal_items if item['id']==key),None)
                if terminal:
                    request=terminal['payload']['request_hash']
                    if saved['desktop_signing'].get(request)=='declined':
                        saved['desktop_signing'][request]='acknowledged'
                    continue
                item=saved['outbox'].pop(key,None)
                if item and item['kind']=='transaction_builder_psbt':saved.setdefault('delivered_artifacts',{})[key]=item
                if item and item['kind'] in ('partial_sign_result','broadcast_result'):
                    request=item['payload']['request_hash'];record=saved['completed'].get(request)
                    if record and record.get('outbox_id')==key:record.update(delivery='acknowledged',acknowledged_at=time.time())
                    if key in workflow_items:delivery(item,'acknowledged',started=started)
                    else:event('transaction.delivery','Wallet Server acknowledged '+('signed result' if item['kind']=='partial_sign_result' else 'broadcast result')+' · request='+request[:12])
        # List membership belongs to Wallet Server. Signed previews never grant local authority.
        from vault_policy import validate_proposal
        proposals=[]
        self.phase='proposal_validation'
        for p in r['proposals']:
            if isinstance(p,dict) and p.get('kind')==WITHDRAW_KIND:
                if (DESKTOP_WITHDRAW not in body['capabilities'] or set(p)!={'kind','version','request_hash'}
                        or type(p['version']) is not int or p['version']!=1 or not hex_id(p['request_hash'],64)):
                    raise ValueError('Invalid or unnegotiated Desktop workflow withdrawal.')
                continue
            from direct_wallet_catalogue import SERVER_KINDS
            if self.store.read().get('direct_wallet_discovery') and isinstance(p,dict) and p.get('kind') in SERVER_KINDS and p.get('kind')!='wallet_sync_offers':continue
            # Record only a fixed known kind, never remote strings or payloads.
            known={'wallet_sync_offers','wallet_mobile_verification','wallet_rename','wallet_rename_queue','builder_cancel','wallet_retire_cancel','wallet_sync_queue','wallet_archive_queue','wallet_transfer_preview','wallet_sync_preferences','wallet_setup_complete','wallet_setup_identity','node_identity','wallet_transfer','vault_sync','wallet_retire','wallet_setup','wallet_setup_policy','wallet_policy_refresh','sign_psbt_partial','broadcast_transaction','archive_wallet','destroy_disc','archive_cancel',RAW_BROADCAST}
            self.proposal_kind=p.get('kind') if isinstance(p,dict) and p.get('kind') in known else 'unknown'
            if self.proposal_kind=='wallet_retire':
                from retirement_phases import require_current
                require_current(p)
            checked=validate_proposal(p)
            if 'desktop_workflow' in checked:
                required={'sign_psbt_partial':'desktop_workflow_sign_v2',
                          RAW_BROADCAST:AUTO_SEND}.get(checked['kind'],'desktop_workflow_send_v2')
                if checked['kind']==RAW_BROADCAST and checked['node_id']!=self.node_id:
                    raise ValueError('Desktop broadcast relay is addressed to a different registered node.')
                if required not in body['capabilities']:
                    raise ValueError('Unnegotiated Desktop transaction workflow proposal.')
            from peer_compatibility import require_current
            require_current(self.store,checked)
            proposals.append(checked)
        self.phase='proposal_application'
        preference_reply=False
        # Apply control messages before any normal proposal from the same reply.
        for p in r['proposals']:
            if isinstance(p,dict) and p.get('kind')==WITHDRAW_KIND:
                self.store.withdraw_desktop(p['request_hash'])
        for p in proposals:
            self.proposal_kind=p['kind']
            if p['kind']=='builder_cancel':
                if LOCAL_CANCELLATIONS is None:raise ValueError('Protected cancellation handler is unavailable.')
                LOCAL_CANCELLATIONS.receive(p)
            elif p['kind']=='wallet_retire_cancel':
                if LOCAL_RETIREMENT is None:raise ValueError('Protected retirement handler is unavailable.')
                LOCAL_RETIREMENT.cancel_remote(p['request_hash'])
        for p in proposals:
            self.proposal_kind=p['kind']
            if p['kind']=='wallet_sync_offers':
                from sync_offers import apply
                apply(self.store,p,digest({'token':self.token}))
            if p['kind']=='wallet_sync_queue':
                from sync_queue import apply_snapshot
                apply_snapshot(self.store,p['revision'],p['requests'],session=digest({'token':self.token}))
            elif p['kind'] in ('wallet_archive_queue','wallet_rename_queue'):self.store.receive(p)
        if LOCAL_ARCHIVES is not None and LOCAL_ARCHIVES.store.path==self.store.path:LOCAL_ARCHIVES.cancellations.observe(mark_only=True)
        for p in proposals:
            self.proposal_kind=p['kind']
            if p['kind'] in ('builder_cancel','wallet_retire_cancel','wallet_sync_offers') or blocked(self.store.read(),p):continue
            if p['kind']=='wallet_mobile_verification':
                from mobile_verification import facts
                self.store.queue('wallet_mobile_verification_record',facts(self.store,p['challenge']))
            elif p['kind']=='wallet_transfer_preview':
                from wallet_preview import receive
                receive(self.store,{k:p[k] for k in ('preview','public_key','signature')})
            elif p['kind']=='wallet_sync_preferences':
                from sync_preferences import exchange
                exchange(self.store,p);preference_reply=True
            elif p['kind']=='wallet_setup_complete':
                from setup_completion import apply
                from configuration import Config,discover_cookie
                from node_client import Core
                config=Config().values;config['cookie']=config['cookie'] or discover_cookie();apply(Core(config),self.store,p)
            elif p['kind']=='wallet_setup_identity':
                from setup_messages import sign
                from wallet_preview import fingerprint
                from pathlib import Path
                import socket
                key=getattr(self.store,'identity_root',self.store.root)/'preview_identity.pub'
                if not key.exists():sign(self.store,{'purpose':'identity-initialisation','version':1})
                public=' '.join(key.read_text().split()[:2]);self.store.queue('wallet_setup_identity',sign(self.store,{'version':1,'challenge':p['challenge'],'public_key':public,'fingerprint':fingerprint(public),'hostname':socket.gethostname()}))
            elif p['kind']=='node_identity':
                if address:self.store.queue('node_identity',{'ipv6':address})
            elif p['kind'] not in ('wallet_sync_queue','wallet_archive_queue','wallet_rename_queue'):
                if self.store.receive(p,terminal_capable=terminal_capable) and 'desktop_workflow' in p:
                    approval_trace(p,digest(p),'sign_delivery' if p['kind']=='sign_psbt_partial' else 'broadcast_delivery','queued')
                if p['kind']=='wallet_policy_refresh':
                    from policy_refresh_group import received
                    received(self.store,p)
        if LOCAL_BROADCASTS is not None and LOCAL_BROADCASTS.store.path==self.store.path:LOCAL_BROADCASTS.start(self.node_id if AUTO_SEND in body['capabilities'] else None,lambda:not self.cancelled())
        if previews:self.prepare_preview()
        self.phase='acknowledgement';self.proposal_kind='none'
        with self.store.edit() as s:
            self.preview_ready=not s.get('sync_batch') and not s.get('active_transfer') and any(row['proposal']['kind']=='wallet_transfer' and row['proposal']['direction']=='send' and row['proposal'].get('preview_challenge') and key not in s.get('transfer_previews',{}) for key,row in s['pending'].items())
            s['sync']='Wallet Server exchange connected. Pending changes require local authorisation.';s['last_exchange']=time.time();s.pop('exchange_error',None)
        if preference_reply and flush_preferences and not self.cancelled():self.once(previews=False,flush_preferences=False)
    def prepare_preview(self):
        if self.cancelled():return
        saved=self.store.read()
        self.preview_due={k:v for k,v in getattr(self,'preview_due',{}).items() if k in saved['pending']}
        if not saved.get('sync_batch') and not saved.get('active_transfer'):
            from configuration import Config,discover_cookie
            from node_client import Core
            from wallet_preview import prepare
            for key,row in saved['pending'].items():
                p=row['proposal']
                if p['kind']!='wallet_transfer' or p['direction']!='send' or not p.get('preview_challenge') or key in saved.get('transfer_previews',{}):continue
                if time.monotonic()<getattr(self,'preview_due',{}).get(key,0):continue
                if self.cancelled():return
                if not hasattr(self,'preview_due'):self.preview_due={}
                self.preview_due[key]=time.monotonic()+30
                try:
                    c=Config().values;c['cookie']=c['cookie'] or discover_cookie();prepare(Core(c),self.store,key,p)
                except Exception as error:
                    with self.store.edit() as state:state.setdefault('preview_errors',{})[key]=str(error) if isinstance(error,ValueError) else 'Sender node verification failed. Check the local node and wallet.'
                break
    def start_preview(self):
        if not getattr(self,'preview_ready',False):return
        if getattr(self,'preview_thread',None) and self.preview_thread.is_alive():return
        def work():
            try:self.prepare_preview()
            except Exception:
                from activity_log import event
                event('sync.preview','Background public preview deferred; control exchange remains active.')
        self.preview_thread=threading.Thread(target=work,daemon=True,name='sender-public-preview');self.preview_thread.start()
    def failure(self,error):
        from diagnostics import describe,ConnectionFailure
        failure=describe('dashboard',error)
        if isinstance(error,HTTPFailure):
            reason=getattr(error,'safe_reason',None)
            advice={'agent_version':'Wallet Server rejected the Agent version. Check both installed Development builds and restart the Agent only after safely finishing active work.','capabilities':'Wallet Server rejected the Agent capability list. Update Wallet Server to the matching build; do not disable local security validation.','identity_conflict':'Wallet Server reports a node identity conflict. Resolve it on the Wallet Server Nodes page.','session_expired':'Wallet Server exchange session expired. The public node connection may need to register again.'}.get(reason)
            return ConnectionFailure('dashboard','exchange_'+(reason or 'http_'+str(error.status)),advice or str(failure))
        if isinstance(error,ValueError):
            from sync_queue import RevisionError
            if isinstance(error,RevisionError):
                from activity_log import event
                event('sync.queue.reject','Revision refused · previous='+str(error.previous)+' · incoming='+str(error.incoming)+' · same_authenticated_session=true')
            reason={'Invalid public descriptor fields.':'descriptor_fields','Invalid descriptor timestamp or activity.':'descriptor_metadata','Descriptor ranges exceed the safe automatic import limit.':'descriptor_range','Only checksummed public descriptors are accepted.':'descriptor_checksum','Private material is forbidden in Wallet Server messages.':'private_material','Invalid synchronisation list.':'sync_list','A revision cannot change contents.':'sync_revision','Stale synchronisation list.':'sync_revision','Authorisation queue is full.':'queue_full','Only an Ed25519 Agent identity is supported.':'identity_format','No unique paired receiving request.':'unpaired_preview'}.get(str(error),'invalid_data')
            if self.phase in ('local_outbox','acknowledgement'):return ConnectionFailure('workspace','exchange_local_state','Protected workspace exchange storage was refused at '+self.phase+'. Queued data retained; inspect local workspace diagnostics.')
            return ConnectionFailure('dashboard','exchange_'+reason,'Agent rejected Wallet Server exchange data at '+self.phase+' ('+self.proposal_kind+'); category '+reason+'. Queued data retained. Compare the Wallet Server protocol log; no rejected request authorised a wallet operation.')
        return failure
    def run(self,stop):
        # A temporary local-store/diagnostic failure outside the normal HTTP
        # try block must not silently kill the only result-delivery thread.
        while not stop.is_set() and not self.unsupported and not self.cancelled():
            try:self._run(stop)
            except Exception:
                from activity_log import event
                event('dashboard.exchange','Exchange worker interrupted by a local failure; queued results retained. Retrying data delivery only; no wallet operation is replayed.')
                stop.wait(2)
    def _run(self,stop):
        transport_delay=1
        while not stop.is_set() and not self.unsupported and not self.cancelled():
            delay=2
            try:
                self.once(previews=False);transport_delay=1
                if not self.cancelled() and not self.unsupported:self.start_preview()
            except Exception as error:
                if self.cancelled():return
                from activity_log import event
                failure=self.failure(error);delay=transport_delay if failure.code in ('timeout','transport','io') else 30
                transport_delay=min(30,transport_delay*2)
                event('dashboard.exchange','Exchange failed · endpoint=/agent/v2/exchange · phase='+self.phase+' · kind='+self.proposal_kind+' · '+failure.stage+' · '+failure.code+' · retry_s='+str(delay)+' · '+str(failure))
                if self.store is None:
                    stop.wait(delay);continue
                with self.store.edit() as s:s.pop('sync_offer_observed_at',None);s['sync']=str(failure)+' Queued data retained; retry in '+str(delay)+' seconds.';s['exchange_error']={'stage':failure.stage,'code':failure.code,'phase':self.phase,'kind':self.proposal_kind}
            if self.store is not None and not self.cancelled():
                if delay==2 and any(v['kind']=='wallet_setup_identity' for v in self.store.read()['outbox'].values()):delay=.1
            stop.wait(delay)
