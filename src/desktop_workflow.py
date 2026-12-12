"""v2 protected adapter and common transaction binding validation."""
from base64 import b64encode
from dataclasses import dataclass, field
import secrets
import threading
import time

from desktop_psbt_proofs import serialize
from desktop_transaction_preparation import canonical, hex_id, shape, string_digest
from desktop_transaction_review import ReviewError, units
from desktop_workflow_intent import canonical_script, network_script, review_inputs, source_id, verify_resolved, vsize
from desktop_workflow_proofs import FundingProof, display

PATH = '/api/client/v2/transaction-workflow'
DELETE_PENDING = PATH + '/delete-pending'
STATES = {'prepared','signing','signed','broadcast_pending','broadcast_refused','broadcast','cancelled'}
class WorkflowMissing(ReviewError):
    pass


class WorkflowUnconfirmed(ReviewError):
    """A mutating request may have arrived without a confirmed result."""


class WorkflowConflict(ReviewError):
    def __init__(self, code, message, prepare_refused=False):
        super().__init__(message)
        self.code=code
        self.prepare_refused=prepare_refused


CONFLICTS={
    'A selected input is already reserved by another Desktop transaction.':(
        'input_reserved','Another Desktop transaction already reserves a selected input. Check earlier submitted reviews for the reservation before preparing again.'),
    'A change script was reserved concurrently. Review the payment again.':(
        'change_reserved','Another transaction reserved the proposed change address. Return to the diagram and review the payment again.'),
    'Desktop workflow history is full.':(
        'history_full','Wallet Server’s Desktop transaction history is full. Review the outstanding transactions before preparing another.'),
    'Ownership changed or the Desktop workflow ledger is full.':(
        'ownership_or_history','Wallet ownership changed or the transaction history is full. Check Ownership and outstanding transactions before preparing again.'),
    'This review ID already belongs to another transaction.':(
        'request_conflict','This review ID already belongs to another transaction. Return to the diagram for a new review.'),
    'The pinned transaction binding changed.':(
        'binding_changed','The pinned transaction changed. Check the saved status and review it again before approving any action.'),
    'A signing request is already pending for this wallet.':(
        'signer_pending','A request is already waiting for local approval for this wallet. Refresh signing status.'),
    'The signer, ownership or preparation is no longer eligible.':(
        'signer_unavailable','The selected signer or wallet is no longer eligible. Refresh signing status and verify ownership and node availability.'),
    'A signing request cannot change nodes.':(
        'signer_pinned','This signing request is bound to another node. Refresh signing status to check the original request.'),
    'Send is already bound to a different node.':(
        'send_pinned','Send is already bound to another broadcast node. Check the original request and node.'),
    'The account credential changed. Sign in again.':(
        'credential_changed','The account credential changed. Sign in again and resume the saved transaction.'),
    'A signed or submitted transaction cannot be cancelled here.':(
        'cancel_unavailable','Wallet Server cannot cancel this signed or submitted transaction. Refresh its status.'),
}


TYPED_CONFLICTS={
    'inputs_held_for_approval': 'An earlier signing approval may have reached a device. Check the signing device and the earlier review. Its inputs remain reserved.',
    'cancellation_uncertain': 'An earlier signing approval may have reached a device. Its inputs remain reserved.',
    'inputs_reserved': CONFLICTS['A selected input is already reserved by another Desktop transaction.'][1],
    'review_expired': 'The signing window closed. Resolve any previously dispatched approvals before preparing again.',
    'ownership_changed': 'Funding ownership changed. Check Ownership and review the payment again.',
    'signer_unavailable': CONFLICTS['The signer, ownership or preparation is no longer eligible.'][1],
    'broadcaster_unavailable': 'The selected broadcast node is no longer eligible. Check the submitted transaction and available nodes.',
    'approval_pending': CONFLICTS['A signing request is already pending for this wallet.'][1],
    'signatures_complete': 'Signatures are already complete. Refresh signing status.',
    'funding_requirement_unavailable': 'The funding requirement changed. Refresh the submitted transaction status.',
    'change_cursor_conflict': CONFLICTS['A change script was reserved concurrently. Review the payment again.'][1],
    'credentials_changed': CONFLICTS['The account credential changed. Sign in again.'][1],
    'workflow_capacity': CONFLICTS['Desktop workflow history is full.'][1],
    'review_id_conflict': 'This review ID is already in use. Check the original reviewed transaction status.',
    'binding_changed': CONFLICTS['The pinned transaction binding changed.'][1],
    'signer_route_conflict': CONFLICTS['A signing request cannot change nodes.'][1],
    'broadcast_route_conflict': CONFLICTS['Send is already bound to a different node.'][1],
    'group_cancel_unsafe': 'Wallet Server could not safely cancel this transaction. A signing approval or Send may already have left the server.',
    'cancel_unavailable': CONFLICTS['A signed or submitted transaction cannot be cancelled here.'][1],
    'send_not_ready': 'Wallet Server declined Send. Refresh the transaction and verify signer progress.',
}
FUNDING_REFUSALS = {
    'funding_node_unavailable': "Connect a synchronised Bitcoin node that holds the funding wallet's monitor.",
    'funding_policy_unavailable': "Connected nodes could not verify the funding wallet's current public policies. Check the wallet monitors and run discovery.",
    'funding_view_changed': 'Current node data changed or disagrees. Refresh the funding view and review the payment again.',
    'funding_inputs_unavailable': 'A selected input is no longer confirmed and unspent. Refresh balances and review the payment again.',
    'funding_parent_unavailable': "A selected input's previous transaction is unavailable. Connect a node that retains that wallet transaction.",
    'funding_change_unavailable': 'The current public change policy could not be verified. Refresh the funding wallet and retry.',
    'funding_plan_invalid': 'The payment could not be funded with confirmed spendable outputs under the reviewed fee and change limits.',
    'review_destination_changed': 'The receiving address or vault policy changed or could not be verified. Review the destination again.',
    'review_ownership_required': 'Confirm ownership for the selected funding wallet before preparing.',
    'review_invalid': 'The reviewed payment or fee fields were invalid. Reopen the payment diagram and review it again.',
}
PREPARE_REFUSALS={
    'inputs_reserved','inputs_held_for_approval','input_reserved','change_cursor_conflict','change_reserved',
    'workflow_capacity','history_full','ownership_or_history','ownership_changed',
}


def conflict_response(result, preparing):
    result=result if isinstance(result,dict) else {}
    code=result.get('code')
    detail=result.get('error')
    if preparing and isinstance(code,str) and code in FUNDING_REFUSALS:
        return WorkflowConflict(code,FUNDING_REFUSALS[code],True)
    if 'code' in result:
        message=TYPED_CONFLICTS.get(code) if isinstance(code,str) else None
    elif isinstance(detail,str) and detail in CONFLICTS:
        code,message=CONFLICTS[detail]
    else:
        message=None
    if not message:
        return WorkflowConflict('conflict','Wallet Server blocked this transaction action. Check its saved status before trying again.')
    return WorkflowConflict(code,message,preparing and code in PREPARE_REFUSALS)


LIMITED_STATES = {
    'prepared': STATES,
    'signing': STATES - {'prepared'},
    'signed': {'signed','broadcast_pending','broadcast_refused','broadcast','cancelled'},
    'broadcast_pending': {'broadcast_pending','broadcast_refused','broadcast'},
    'broadcast_refused': {'broadcast_refused','broadcast'},
    'broadcast': {'broadcast'},
    'cancelled': {'cancelled'},
}


def request_edges(value):
    shape(value, 'request_id network max_fee_sats edges')
    if not hex_id(value['request_id'],32) or value['network'] != 'main':
        raise ReviewError('Invalid Desktop workflow identity.')
    maximum_fee = units(value['max_fee_sats'],'maximum fee')
    if maximum_fee>1_000_000 or not isinstance(value['edges'],list) or not 1<=len(value['edges'])<=256:
        raise ReviewError('Invalid Desktop fee limit or number of transaction edges.')
    payments,fees=[],[]
    targets={}
    pairs=set()
    for row in value['edges']:
        shape(row,'from to script amount_sats fee_rate max')
        source=source_id(row['from'])
        if not isinstance(row['to'],str) or not 1<=len(row['to'])<=256 or not row['to'].isprintable():
            raise ReviewError('Invalid Desktop destination resource.')
        pair=source,row['to']
        if pair in pairs or source==row['to'] or not row['to'].isascii():
            raise ReviewError('A payment or fee connection is duplicated or self-directed.')
        pairs.add(pair)
        if type(row['max']) is not bool or type(row['amount_sats']) is not int:
            raise ReviewError('Invalid Desktop payment amount.')
        if row['to']=='network-fee':
            if row['script'] is not None or row['amount_sats'] or row['max']:
                raise ReviewError('Invalid Desktop fee contribution.')
            fees.append({'wallet_id':source,'rate':row['fee_rate']})
            continue
        if row['fee_rate']!='0' or row['max']!=(row['amount_sats']==0):
            raise ReviewError('A Desktop payment must be a fixed amount or an explicit maximum.')
        script=canonical_script(row['script'])
        payments.append({'wallet_id':source,'address':display(row['script'],row['amount_sats'])['address'],
                         'sats':None if row['max'] else row['amount_sats']})
        previous=targets.setdefault(row['to'],script.data)
        if previous!=script.data:
            raise ReviewError('A receiving wallet has conflicting reviewed addresses.')
    checked,rates=review_inputs({'payments':payments,'fees':fees},lambda source:None)
    if len({p.wallet_id for p in checked}|set(rates))>16:
        raise ReviewError('Desktop supports up to 16 funding wallets in one transaction.')
    return checked,rates


def resolved_plan(intent, resolved, proof):
    shape(resolved,'edges input_wallets change fee_sats wallet_fees_sats vbytes output_policies')
    payments,rates=request_edges(intent)
    if (not isinstance(resolved['edges'],list) or len(resolved['edges'])!=len(intent['edges']) or
            not isinstance(resolved['change'],list) or len(resolved['change'])>16 or
            type(resolved['fee_sats']) is not int or proof.fee!=resolved['fee_sats'] or proof.fee>intent['max_fee_sats'] or
            type(resolved['vbytes']) is not int or vsize(proof)!=resolved['vbytes']):
        raise ReviewError('Wallet Server changed the reviewed fee or payment plan.')
    original={(row['from'],row['to']):row for row in intent['edges']}
    seen=set()
    funded=[]
    for item in resolved['edges']:
        shape(item,'from to script amount_sats fee_rate max')
        if not isinstance(item['from'],str) or not isinstance(item['to'],str):
            raise ReviewError('Invalid resolved payment identity.')
        key=item['from'],item['to']
        before=original.get(key)
        if (not before or key in seen or type(item['max']) is not bool or type(item['amount_sats']) is not int or
                dict(item,amount_sats=before['amount_sats'])!=before or not before['max'] and item['amount_sats']!=before['amount_sats']):
            raise ReviewError('Wallet Server changed a reviewed destination, amount or fee choice.')
        seen.add(key)
        if item['to']!='network-fee':
            funded.append({'wallet_id':item['from'],'script':item['script'],'sats':item['amount_sats']})
    changes=[]
    for row in resolved['change']:
        shape(row,'wallet_id address sats')
        changes.append({'wallet_id':row['wallet_id'],'script':network_script(row['address']).data.hex(),
                        'sats':row['sats']})
    fees=verify_resolved(proof,payments,rates,funded,changes,resolved['input_wallets'])
    if (not isinstance(resolved['wallet_fees_sats'],dict) or
            any(type(sats) is not int for sats in resolved['wallet_fees_sats'].values()) or
            resolved['wallet_fees_sats']!=fees):
        raise ReviewError('Wallet Server changed the funding wallets’ fee shares.')
    from policy_refresh import validate_output_policies
    validate_output_policies(resolved['output_policies'])
    return funded,changes


def local_binding(value, psbt, kind):
    shape(value, 'version request_id intent_hash transaction_hash final_hash intent resolved wallet_id')
    if (type(value['version']) is not int or value['version']!=2 or
            not hex_id(value['request_id'],32) or not hex_id(value['intent_hash'],64) or
            not hex_id(value['transaction_hash'],64)):
        raise ReviewError('Invalid Desktop workflow approval binding.')
    request_edges(value['intent'])
    if value['intent']['request_id']!=value['request_id'] or string_digest(canonical(value['intent']))!=value['intent_hash']:
        raise ReviewError('The approval changed the bound Desktop payment intent.')
    if kind=='sign_psbt_partial':
        source_id(value['wallet_id'])
        if value['final_hash'] is not None:
            raise ReviewError('An unsigned Desktop approval cannot carry a broadcast reference.')
    elif kind in ('broadcast_transaction','desktop_broadcast_raw_v1'):
        if value['wallet_id'] is not None or not hex_id(value['final_hash'],64):
            raise ReviewError('Invalid Desktop broadcast reference.')
    else:
        raise ReviewError('Unknown Desktop transaction approval.')
    return value


def proof_packet(funding, proofs):
    if not isinstance(proofs,dict) or len(proofs)>len(funding.spent):
        raise ReviewError('Invalid per-input signature proofs.')
    document={**funding.document,'inputs':[dict(row) for row in funding.document['inputs']]}
    for key, row in proofs.items():
        if (not isinstance(key,str) or not key.isascii() or not key.isdecimal() or len(key)>3 or
                str(int(key))!=key or not 0<=int(key)<len(funding.spent) or
                not isinstance(row,dict) or not 1<=len(row)<=16):
            raise ReviewError('Invalid signature proof index.')
        target=document['inputs'][int(key)]
        for field,value in row.items():
            if (not isinstance(field,str) or not 2<=len(field)<=132 or len(field)%2 or not hex_id(field,len(field)) or
                    not isinstance(value,str) or not 2<=len(value)<=8192 or len(value)%2 or not hex_id(value,len(value))):
                raise ReviewError('Invalid PSBT proof data.')
            raw=bytes.fromhex(field)
            if raw in target:
                if target[raw]!=bytes.fromhex(value):
                    raise ReviewError('A signing proof changed the original witness policy.')
            else:
                target[raw]=bytes.fromhex(value)
    return b64encode(serialize(document)).decode()


def checked_requirements(requirements, assignments, proof, progress):
    if not isinstance(requirements,list) or len(requirements)!=len(set(assignments)):
        raise ReviewError('Unbound Desktop signing requirements.')
    checked=[]
    seen=set()
    for row in requirements:
        shape(row, 'wallet_id owner_id complete received required inputs signers requests')
        ident=source_id(row['wallet_id'])
        if ident in seen or ident not in assignments or not hex_id(row['owner_id'],32):
            raise ReviewError('Invalid Desktop signing wallet or owner.')
        seen.add(ident)
        indices=[index for index,wallet in enumerate(assignments) if wallet==ident]
        counts=[min(progress[i],proof.policies[i].required) for i in indices]
        required=max(proof.policies[i].required for i in indices)
        verified=all(progress[i]>=proof.policies[i].required for i in indices)
        expected=[{'input':i,'received':count,'required':proof.policies[i].required,
                   'complete':count>=proof.policies[i].required} for i,count in zip(indices,counts)]
        if (canonical(row['inputs'])!=canonical(expected) or type(row['complete']) is not bool or verified!=row['complete']
                or type(row['received']) is not int or row['received']!=min(counts) or type(row['required']) is not int or row['required']!=required):
            raise ReviewError('Wallet Server signing progress disagrees with the checked signatures.')
        routes=checked_routes(row['signers'], signer=True)
        queues=row['requests']
        if not isinstance(queues,list) or len(queues)>64:
            raise ReviewError('Invalid signing request history.')
        for item in queues:
            shape(item,'node_id signer_id state')
            if (not hex_id(item['node_id'],32) or not hex_id(item['signer_id'],64) or
                    item['state'] not in ('pending','complete','denied','error','cancelled')):
                raise ReviewError('Invalid signing request receipt.')
        checked.append({'wallet_id':ident,'complete':verified,'received':min(counts),'progress':f'{min(counts)} of {required} required signatures verified',
                        'signers':routes,'requests':queues,'owner_id':row['owner_id']})
    return checked


def checked_routes(rows, *, signer=False):
    if not isinstance(rows,list) or len(rows)>64:
        raise ReviewError('Invalid Desktop node routes.')
    seen=set()
    for row in rows:
        shape(row,'node_id signer_id hostname' if signer else 'node_id hostname')
        label=row['hostname']
        key=row.get('signer_id') if signer else row['node_id']
        if (not hex_id(row['node_id'],32) or not hex_id(key,64 if signer else 32) or
                not isinstance(label,str) or not 1<=len(label)<=256 or not label.isprintable() or key in seen):
            raise ReviewError('The signing or broadcast node identity is ambiguous.')
        seen.add(key)
    return rows


@dataclass
class Review:
    intent: dict
    attempted: bool = False
    snapshot: dict | None = None
    send: tuple | None = None
    counts: tuple = ()
    pinned_final: str | None = None
    routes: set = field(default_factory=set)
    route_labels: dict = field(default_factory=dict)
    saved_state: str | None = None
    funding_pin: str | None = None
    proof_pins: dict = field(default_factory=dict)
    updated: int = 0
    refused: bool = False
    retry_blocked: bool = False
    cancel_pending: bool = False
    number: int | None = None
    label: str = 'Custom'
    requests: list = field(default_factory=list)

    def checkpoint(self):
        return {'intent':self.intent,'send':self.send,'counts':self.counts,'pinned_final':self.pinned_final,
                'routes':sorted(self.routes),'route_labels':self.route_labels,'saved_state':self.saved_state,'funding_pin':self.funding_pin,
                'proof_pins':self.proof_pins,'updated':self.updated,'refused':self.refused,'retry_blocked':self.retry_blocked,
                'cancel_pending':self.cancel_pending,'number':self.number,
                'label':self.label,'requests':self.requests}

    @classmethod
    def restore(cls,data):
        return cls(data['intent'],attempted=True,send=tuple(data['send']) if data['send'] else None,
                   counts=tuple(data['counts']),pinned_final=data['pinned_final'],
                   routes={tuple(row) for row in data['routes']},route_labels=data.get('route_labels',{}),saved_state=data['saved_state'],
                   funding_pin=data['funding_pin'],proof_pins=data['proof_pins'],updated=data['updated'],
                   refused=data.get('refused',False),retry_blocked=data.get('retry_blocked',False),
                   cancel_pending=data.get('cancel_pending',False),number=data.get('number'),
                   label=data.get('label','Custom'),requests=data.get('requests',[]))



class WorkflowSession:
    def __init__(self, server_id, request, owner, journal=None, can_close_pending=None, has_index=None, auto_send=None, terminal_cancel=None, hard_delete=None):
        self.server_id=server_id
        self.request=request
        self.owner=owner
        self.items={}
        self.lock=threading.Lock()
        self.journal=journal
        self.revision=None
        self.saved={}
        self.close_target=None
        self.preparing_close=None
        self.closing=False
        self.can_close_pending=can_close_pending or (lambda:False)
        self.has_index=has_index or (lambda:False)
        self.index={}
        self.auto_send=auto_send or (lambda:False)
        self.terminal_cancel=terminal_cancel or (lambda:False)
        self.hard_delete=hard_delete or (lambda:False)
        self.acknowledged_deletions=set()

    def load(self):
        if self.journal is not None and self.revision is None:
            self.revision,self.saved=self.journal.read()

    @staticmethod
    def pending_item(row):
        return not row.get('refused') and row['saved_state'] not in ('broadcast','cancelled')

    def pending_numbers(self):
        self.load()
        rows=[row for row in self.saved.values() if self.pending_item(row)]
        used={row['number'] for row in rows if row.get('number')}
        missing=sorted((row for row in rows if not row.get('number')),
                       key=lambda row:(row['updated'],row['intent']['request_id']))
        if missing:
            saved=dict(self.saved)
            for row in missing:
                number=next(n for n in range(1,26) if n not in used)
                used.add(number)
                saved[row['intent']['request_id']]={**row,'number':number}
            self.revision=self.journal.write(self.revision,saved)
            self.saved=saved
        return used

    def pending_groups(self):
        self.pending_numbers()
        return {'groups':sorted((self.pending_group(row) for row in self.saved.values()
                                 if self.pending_item(row)),key=lambda row:row['number'])}

    def refresh_index(self):
        self.index={}
        if not self.has_index():
            return
        data=self.request(PATH+'/pending',None)
        shape(data,'version server_id workflows')
        if data['version']!=1 or data['server_id']!=self.server_id or not isinstance(data['workflows'],list) or len(data['workflows'])>24:
            raise ReviewError('Wallet Server returned an invalid pending workflow index.')
        indexed={}
        for row in data['workflows']:
            shape(row,'request_id state expires_utc cancel_safe cancellation_requested signing signing_incomplete broadcast')
            ident=row['request_id']
            if (not hex_id(ident,32) or ident in indexed or row['state'] not in STATES
                    or any(type(row[field]) is not bool for field in ('cancel_safe','cancellation_requested','signing_incomplete'))
                    or not isinstance(row['signing'],list) or len(row['signing'])>256):
                raise ReviewError('Wallet Server returned an invalid pending transaction.')
            queued=[]
            for route in row['signing']:
                shape(route,'request_hash node_id state handed_off')
                if (not hex_id(route['request_hash'],64) or not hex_id(route['node_id'],32)
                        or type(route['handed_off']) is not bool
                        or route['state'] not in ('pending','complete','denied','error','cancelled')):
                    raise ReviewError('Wallet Server returned an invalid signing route summary.')
                queued.append(route)
            untouched=all(not entry['handed_off'] and entry['state']=='pending' for entry in queued)
            denied=bool(self.terminal_cancel()
                        and any(entry['handed_off'] for entry in queued)
                        and all(entry['state']=='denied' if entry['handed_off']
                                else entry['state'] in ('pending','error','cancelled') for entry in queued))
            indexed[ident]=(row['state'] in ('prepared','signing') and row['cancel_safe']
                            and (not row['cancellation_requested'] or denied) and not row['signing_incomplete']
                            and row['broadcast'] is None and (untouched or denied))
        self.index=indexed

    def can_cancel_group(self,row):
        return (self.has_index() and self.index.get(row['intent']['request_id']) is True
                and row['saved_state'] in ('prepared','signing') and not row.get('cancel_pending')
                and not row.get('proof_pins') and not any(row['counts']) and not row['send'])

    def pending_group(self,row):
        send=row.get('send')
        state=row['saved_state'] or 'generated'
        if send and state=='signed':
            state='broadcast_pending'
        if row.get('cancel_pending'):
            reason='Cancellation is unconfirmed. Open the review and check its status.'
        elif send or state in ('broadcast_pending','broadcast_refused','signed'):
            reason=('A broadcast may already have been submitted. Check the selected broadcast device for its receipt.'
                    if send or state!='signed' else 'Signatures already exist for this transaction. Its inputs cannot be released here.')
        elif row['routes'] and not self.can_cancel_group(row):
            reason='A signing request may have reached a device. The transaction remains recoverable while its approval is unresolved.'
        elif not row['saved_state'] and not (self.can_close_pending() and not row.get('retry_blocked')):
            reason='Preparation is unconfirmed. Open the review and check its status before cancellation.'
        else:
            reason=''
        if self.hard_delete():
            reason=''
        return {'id':row['intent']['request_id'],'number':row['number'],'label':row.get('label','Custom'),
                'state':state,'requests':row.get('requests',[]),'delete_reason':reason,
                'broadcast':row.get('route_labels',{}).get(send[0],'Selected broadcast device') if send else None,
                'broadcast_node':send[0] if send else None}

    def pending_review(self,ident):
        self.pending_numbers()
        item=self.saved.get(ident)
        if ident in self.acknowledged_deletions or not item or not self.pending_item(item):
            raise ReviewError('This pending transaction is no longer available.')
        review=self.items.get(ident)
        if review is None:
            review=self.items[ident]=Review.restore(item)
        return review

    def delete_pending(self,ident):
        if self.hard_delete() or ident in self.acknowledged_deletions:
            return self.erase_pending(ident)
        review=self.pending_review(ident)
        if review.cancel_pending:
            raise ReviewError('Check the outcome of the original cancellation before making another request.')
        if not review.saved_state and not review.retry_blocked and not review.routes and self.can_close_pending():
            review.cancel_pending=True
            self.persist(review)
            result=self.close_pending(review.intent)
            if result!='cancelled':
                raise WorkflowUnconfirmed('Wallet Server has not confirmed cancellation.')
            review.saved_state='cancelled'
            review.cancel_pending=False
            self.persist(review)
            return {'id':ident,'state':'cancelled'}
        if review.routes and self.has_index():
            self.refresh_index()
            if self.can_cancel_group(review.checkpoint()):
                review.cancel_pending=True
                self.persist(review)
                answer=self.request(PATH+'/cancel-group',{'confirmed':True,'request_ids':[ident]})
                if answer!={'version':1,'cancelled':[ident]}:
                    raise WorkflowUnconfirmed('Wallet Server did not confirm cancellation of this transaction.')
                review.saved_state='cancelled'
                review.cancel_pending=False
                self.persist(review)
                return {'id':ident,'state':'cancelled'}
        current=self.status(review)
        if current['state']=='cancelled':
            return current
        if not current.get('can_cancel'):
            raise ReviewError(self.pending_group(review.checkpoint())['delete_reason'] or
                              'Wallet Server has not confirmed this transaction can be cancelled safely.')
        return self.cancel(review)

    def erase_pending(self, ident):
        if ident not in self.acknowledged_deletions:
            self.load()
            review=self.items.get(ident)
            local_only=review is not None and not review.attempted and ident not in self.saved
            if not local_only:
                review=self.pending_review(ident)
                try:
                    receipt=self.request(DELETE_PENDING,{'request_id':ident})
                except WorkflowMissing:
                    if (review.saved_state or review.funding_pin or review.routes or review.send
                            or self.close_pending(review.intent)!='cancelled'):
                        raise
                    # The intent-bound response fences a preparation which may
                    # still have been in flight when Delete first found no row.
                    try:
                        receipt=self.request(DELETE_PENDING,{'request_id':ident})
                    except WorkflowMissing:
                        receipt={'version':1,'deleted':ident}
                if (not isinstance(receipt,dict) or type(receipt.get('version')) is not int
                        or receipt!={'version':1,'deleted':ident}):
                    raise WorkflowUnconfirmed('Wallet Server did not confirm deletion. Click Delete Transaction again to check the same attempt.')
            self.acknowledged_deletions.add(ident)
            self.items.pop(ident,None)
            self.index.pop(ident,None)
            if self.close_target==ident:
                self.close_target=None
        if self.journal is not None:
            self.revision,self.saved=self.journal.erase(ident)
        self.acknowledged_deletions.discard(ident)
        return {'id':ident,'state':'deleted',**self.pending_groups()}

    def persist(self,review):
        if self.journal is None:
            return
        if review.intent['request_id'] in self.acknowledged_deletions:
            raise ReviewError('This Desktop transaction was deleted.')
        used=self.pending_numbers()
        existing=self.saved.get(review.intent['request_id'])
        if existing and existing.get('number'):
            review.number=existing['number']
        elif not review.number or review.number in used:
            review.number=next(n for n in range(1,26) if n not in used)
        review.updated=time.time_ns()
        saved={**self.saved,review.intent['request_id']:review.checkpoint()}
        if len(saved)>24:
            done=sorted((value['updated'],key) for key,value in saved.items()
                        if value.get('refused') or value['saved_state'] in ('broadcast','cancelled'))
            if not done:
                raise ReviewError('Too many submitted Desktop transactions. Finish or cancel a saved workflow.')
            del saved[done[0][1]]
        self.revision=self.journal.write(self.revision,saved)
        self.saved=saved

    def resume(self,ident):
        return self.status(self.pending_review(ident))

    @staticmethod
    def can_cancel(review,state):
        return (state=='prepared' and not review.cancel_pending and not review.routes
                and not any(review.counts) and not review.proof_pins and review.send is None)

    def close_pending(self,intent):
        if not intent or not self.can_close_pending():
            return 'preserved'
        ident=intent['request_id']
        digest=string_digest(canonical(intent))
        result=self.request(PATH+'/'+ident+'/cancel-unconfirmed',{'intent_hash':digest})
        if result!={'state':'cancelled','request_id':ident,'intent_hash':digest}:
            raise WorkflowUnconfirmed('Wallet Server did not confirm cancellation.')
        return 'cancelled'

    def close_unsigned(self):
        self.closing=True
        if not self.lock.acquire(blocking=False):
            return self.close_pending(self.preparing_close)
        try:
            review=self.items.get(self.close_target)
            if not review:
                return 'preserved'
            if not review.saved_state and not review.retry_blocked and not review.routes:
                return self.close_pending(review.intent)
            if not self.can_cancel(review,review.saved_state):
                return 'preserved'
            return self.cancel(review)['state']
        finally:
            self.lock.release()

    def cancel(self,review):
        current=review.snapshot
        if not current or not self.can_cancel(review,current['state']):
            raise ReviewError('A signing request may have reached a device. Check its status before deciding how to proceed.')
        review.cancel_pending=True
        self.persist(review)
        data={key:current[key] for key in ('intent_hash','transaction_hash')}
        reply=self.request(PATH+'/'+review.intent['request_id']+'/cancel',data)
        if not isinstance(reply,dict) or reply.get('state')!='cancelled':
            raise WorkflowUnconfirmed('Wallet Server has not confirmed cancellation. Check the saved status.')
        return self.accept(review,reply)

    def status(self,review):
        ident=review.intent['request_id']
        try:
            return self.accept(review,self.request(PATH+'/'+ident,None))
        except WorkflowMissing:
            if review.funding_pin:
                raise
            if review.retry_blocked:
                raise WorkflowConflict('review_unresolved','Wallet Server rejected the request and has no saved result for this review. Return to templates and resolve the conflict before starting a new review.',True)
            return {'id':ident,'state':'prepare_unconfirmed','payments':[
                display(row['script'],None if row['max'] else row['amount_sats'])
                for row in review.intent['edges'] if row['to']!='network-fee'],
                'max_fee_sats':review.intent['max_fee_sats']}


    def review(self,value,label='Custom'):
        shape(value,'payments fees max_fee_sats')
        edges=[]
        for row in value['payments']:
            shape(row,'wallet_id target address sats')
            edges.append({'from':row['wallet_id'],'to':row['target'],'script':network_script(row['address']).data.hex(),
                          'amount_sats':0 if row['sats'] is None else row['sats'],'fee_rate':'0','max':row['sats'] is None})
        for row in value['fees']:
            shape(row,'wallet_id rate')
            edges.append({'from':row['wallet_id'],'to':'network-fee','script':None,
                          'amount_sats':0,'fee_rate':row['rate'],'max':False})
        ident=secrets.token_hex(16)
        intent={'request_id':ident,'network':'main','max_fee_sats':value['max_fee_sats'],'edges':edges}
        request_edges(intent)
        for row in edges:
            self.owner(row['from'])
        self.items={key:item for key,item in self.items.items() if item.attempted and not item.refused
                    and item.saved_state not in ('broadcast','cancelled')}
        if len(self.items)>=24:
            raise ReviewError('The current Desktop session has too many submitted reviews.')
        used=self.pending_numbers()
        number=next(n for n in range(1,26) if n not in used)
        self.items[ident]=Review(intent,number=number,label=label)
        return {'id':ident,'number':number,'label':label}

    def dispatch(self,action,value,label='Custom'):
        with self.lock:
            if self.closing and action not in ('status','resume','pending','pending.status','pending.index'):
                raise ReviewError('Wallaby Wallet is closing. Check the saved review after reopening.')
            if action=='review':
                return self.review(value,label)
            if action in ('pending','pending.index'):
                shape(value,'')
                if action=='pending.index':
                    self.refresh_index()
                return self.pending_groups()
            if action in ('pending.status','pending.cancel'):
                shape(value,'id confirmed' if action=='pending.cancel' else 'id')
                ident=value['id']
                if not hex_id(ident,32):
                    raise ReviewError('Select a pending transaction.')
                if action=='pending.status':
                    review=self.pending_review(ident)
                    result=self.status(review)
                    pending=self.pending_groups()
                    if result['state']=='broadcast' and result['final_txid']:
                        pending['verified_broadcast']={key:result[key] for key in ('id','state','final_txid')}
                    return pending
                if value['confirmed'] is not True:
                    raise ReviewError('Confirm cancellation of the entire transaction first.')
                return self.delete_pending(ident)
            if action=='resume':
                shape(value,'id')
                if not hex_id(value['id'],32):
                    raise ReviewError('Select a transaction from Pending Transaction Requests.')
                return self.resume(value['id'])
            fields={'prepare':'id confirmed','status':'id','sign':'id confirmed wallet_id node_id signer_id',
                    'send':'id confirmed node_id','cancel':'id confirmed'}
            shape(value,fields[action])
            ident=value['id']
            review=self.items.get(ident) if hex_id(ident,32) else None
            if review is None or action!='status' and value['confirmed'] is not True:
                raise ReviewError('An existing local review and explicit confirmation are required.')
            if action=='prepare':
                if review.retry_blocked:
                    raise ReviewError('Wallet Server rejected this preparation. Check its saved status or resolve the conflict before starting a new review.')
                for edge in review.intent['edges']:
                    self.owner(edge['from'])
                review.attempted=True
                self.persist(review)
                previous_close_target=self.close_target
                self.close_target=ident
                self.preparing_close=review.intent
                try:
                    result=self.accept(review,self.request(PATH,review.intent))
                    return result
                except WorkflowConflict as error:
                    if not (review.saved_state or review.funding_pin or review.routes or review.send):
                        review.retry_blocked=True
                        review.refused=error.prepare_refused
                        if review.refused:
                            self.close_target=previous_close_target
                        self.persist(review)
                    raise
                finally:
                    self.preparing_close=None
            route=PATH+'/'+ident
            if not review.attempted:
                raise ReviewError('Prepare the locally reviewed transaction first.')
            if action=='status':
                return self.status(review)
            current=review.snapshot
            if current is None or review.saved_state in ('cancelled','broadcast') or current['state'] in ('cancelled','broadcast'):
                raise ReviewError('The verified Desktop transaction is unavailable or closed.')
            if review.cancel_pending:
                raise ReviewError('Cancellation is unconfirmed. Check the saved status before taking another action.')
            if action=='cancel':
                return self.cancel(review)
            data={key:current[key] for key in ('intent_hash','transaction_hash')}
            if action=='sign':
                source=value['wallet_id']
                ident_pair=(value['node_id'],value['signer_id'])
                self.owner(source)
                selected=next((choice for req in current['requirements'] if req['wallet_id']==source and not req['complete']
                               for choice in req['signers'] if ident_pair==(choice['node_id'],choice['signer_id'])),None)
                if not selected or current['state'] not in ('prepared','signing'):
                    raise ReviewError('Select an eligible signer for an incomplete wallet requirement.')
                review.routes.add((source,*ident_pair))
                review.route_labels['/'.join(ident_pair)]=selected['hostname']
                data.update(wallet_id=source,node_id=ident_pair[0],signer_id=ident_pair[1])
            elif action=='send':
                node=value['node_id']
                if (not self.auto_send() or not review.pinned_final or review.send is not None
                        or current['state']!='signed'):
                    raise ReviewError('Send is unavailable. Check the current transaction status.')
                selected=next((row for row in self.automatic_nodes(review) if row['node_id']==node),None)
                if selected is None:
                    raise ReviewError('The selected broadcast node is no longer eligible.')
                review.send=(node,review.pinned_final)
                review.route_labels[node]=selected['hostname']
                data.update(node_id=node,final_hash=review.pinned_final)
                action='send-automatic'
            self.persist(review)
            return self.accept(review,self.request(route+'/'+action,data))

    def automatic_nodes(self,review):
        result=self.request(PATH+'/'+review.intent['request_id']+'/automatic-broadcast-nodes',None)
        shape(result,'version nodes')
        if type(result['version']) is not int or result['version']!=1:
            raise ReviewError('Wallet Server returned an incompatible broadcast node list.')
        return checked_routes(result['nodes'])

    def accept(self,review,row):
        shape(row,'version server_id request_id intent_hash transaction_hash state psbt resolved requirements proofs signed_psbt signed_transaction broadcast_nodes broadcast')
        state=row['state']
        if (type(row['version']) is not int or row['version']!=2 or row['server_id']!=self.server_id or
                row['request_id']!=review.intent['request_id'] or row['intent_hash']!=string_digest(canonical(review.intent)) or
                not isinstance(state,str) or state not in STATES):
            raise ReviewError('Wallet Server returned an unbound Desktop workflow response.')
        pin=string_digest(canonical({key:row[key] for key in ('psbt','resolved','transaction_hash')}))
        if ((review.saved_state and state not in LIMITED_STATES[review.saved_state]) or
                review.funding_pin and pin!=review.funding_pin):
            raise ReviewError('Wallet Server changed or replayed the pinned transaction.')
        proof=FundingProof(row['psbt'])
        if row['transaction_hash']!=string_digest(proof.binary):
            raise ReviewError('Wallet Server returned a different unsigned transaction.')
        paid,change=resolved_plan(review.intent,row['resolved'],proof)
        progress,final=proof.inspect_signatures(proof_packet(proof,row['proofs']))
        if review.counts and any(new<prev for new,prev in zip(progress,review.counts)):
            raise ReviewError('Previously verified signatures disappeared from the transaction.')
        observed={index:{key:string_digest(bytes.fromhex(signature)) for key,signature in scope.items()}
                  for index,scope in row['proofs'].items()}
        if any(observed.get(index,{}).get(key)!=signature for index,old_proofs in review.proof_pins.items()
               for key,signature in old_proofs.items()):
            raise ReviewError('Wallet Server replaced a previously verified signing proof.')
        assignments=row['resolved']['input_wallets']
        reqs=checked_requirements(row['requirements'],assignments,proof,progress)
        for req in reqs:
            ident=req['wallet_id']
            if (any((ident,route['node_id'],route['signer_id']) not in review.routes for route in req['requests']) or
                    any(count for wallet,count in zip(assignments,progress) if wallet==ident)
                    and not any(route['state']=='complete' for route in req['requests'])):
                raise ReviewError('A signing proof or receipt has no matching Desktop routing approval.')
        if any(self.owner(req['wallet_id'])!=req['owner_id'] for req in reqs):
            raise ReviewError('Wallet Server changed the assigned source owner.')
        if final is not None:
            _,encoded=proof.inspect_signatures(row['signed_psbt'])
            if final!=encoded or final!=row['signed_transaction']:
                raise ReviewError('The final signed transaction does not match the verified signature proofs.')
        elif row['signed_psbt'] is not None or row['signed_transaction'] is not None or state not in ('prepared','signing','cancelled'):
            raise ReviewError('Wallet Server claimed completion without a complete valid signature set.')
        final_hash=string_digest(bytes.fromhex(final)) if final else None
        if review.pinned_final and final_hash!=review.pinned_final:
            raise ReviewError('Wallet Server altered the pinned signed transaction.')
        checked_routes(row['broadcast_nodes'])
        receipt=row['broadcast']
        final_txid=None
        if receipt is not None:
            shape(receipt,'node_id state txid')
            expected_states={'pending':'broadcast_pending','complete':'broadcast','denied':'broadcast_refused','error':'broadcast_refused'}
            if (review.send!=(receipt['node_id'],final_hash) or not final or expected_states.get(receipt['state'])!=state or
                    receipt['txid']!=(proof.tx.txid().hex() if state=='broadcast' else None)):
                raise ReviewError('The receipt does not match the exact transaction and selected broadcast node.')
            final_txid=receipt['txid']
        elif state in ('broadcast_pending','broadcast_refused','broadcast'):
            raise ReviewError('Wallet Server omitted the bound broadcast receipt.')
        for req in reqs:
            req['requests']=[{**route,'hostname':review.route_labels.get(route['node_id']+'/'+route['signer_id'],'Selected signing device')}
                             for route in req['requests']]
        previous_checkpoint=review.checkpoint()
        review.snapshot=row
        review.counts=tuple(progress)
        review.pinned_final=final_hash
        review.saved_state=state
        review.funding_pin=pin
        review.proof_pins=observed
        tracked=[]
        for req in reqs:
            completed=sum(route['state']=='complete' for route in req['requests'])
            for route in req['requests']:
                verified=route['state']=='complete' and completed<=req['received']
                tracked.append({**route,'wallet_id':req['wallet_id'],'verified':verified})
        known={(entry['wallet_id'],entry['node_id'],entry['signer_id']) for entry in tracked}
        tracked.extend(entry for entry in review.requests
                       if (entry['wallet_id'],entry['node_id'],entry['signer_id']) not in known)
        review.requests=tracked
        if previous_checkpoint['cancel_pending']:
            review.cancel_pending=False
        if review.checkpoint()!=previous_checkpoint:
            self.persist(review)
            if previous_checkpoint['saved_state']!=state or previous_checkpoint['requests']!=review.requests:
                from workflow_diagnostics import record
                record('status','changed',workflow=review.intent['request_id'],reason=state)
        routes=[]
        send_notice=''
        if state=='signed':
            if review.send is not None:
                send_notice='Send is unconfirmed. Check its status before taking any further action.'
            elif not self.auto_send():
                send_notice='This Wallet Server version does not support one-click Send.'
            else:
                try:
                    routes=self.automatic_nodes(review)
                except (ValueError,OSError):
                    send_notice='Could not verify eligible broadcast nodes. Refresh signing status to check again.'
        return {'id':row['request_id'],'state':state,'send_notice':send_notice,
                'payments':[display(p['script'],p['sats']) for p in paid],
                'change':[display(p['script'],p['sats']) for p in change], 'fee_sats':proof.fee,
                'requirements':reqs,'broadcast_nodes':routes,'final_txid':final_txid,
                'can_send':bool(routes) and state=='signed' and final is not None,'can_cancel':self.can_cancel(review,state),
                'was_routed':bool(review.routes)}
