"""Verify the Desktop automatic relay with local Core facts and raw bytes."""
import re

from approval_store import digest
from desktop_psbt_proofs import bounded_transaction, verify_input
from desktop_transaction_preparation import hex_id, shape, string_digest
from desktop_transaction_review import ReviewError, ready_chain
from desktop_workflow import local_binding, resolved_plan
from desktop_workflow_local import verify_group
from desktop_workflow_proofs import FundingProof
from policy_refresh import verify_output_policies
from vendor.embit.script import Script
from vendor.embit.transaction import Transaction, TransactionInput, TransactionOutput
from wallet_ops import rpc, sats

KIND='desktop_broadcast_raw_v1'
CAPABILITY='desktop_workflow_auto_send_v1'


def validate(proposal):
    shape(proposal,'kind request_id chain node_id raw_tx txid desktop_workflow')
    raw=proposal['raw_tx']
    if (proposal['kind']!=KIND or proposal['chain']!='main' or not hex_id(proposal['request_id'],64)
            or not hex_id(proposal['node_id'],32) or not hex_id(proposal['txid'],64)
            or not isinstance(raw,str) or not 0<len(raw)<=768*1024 or len(raw)%2
            or not re.fullmatch('[0-9a-f]+',raw)):
        raise ReviewError('Invalid Desktop broadcast relay.')
    binding=local_binding(proposal['desktop_workflow'],None,KIND)
    if string_digest(bytes.fromhex(raw))!=binding['final_hash']:
        raise ReviewError('The exact raw transaction does not match the final hash.')
    return proposal


def fence_key(proposal):
    # Workflows use random IDs. Changing the relay ID cannot reopen this fence.
    return digest({'desktop_raw_send':proposal['desktop_workflow']['request_id']})


def verify(ops, proposal):
    core=ops.core
    chain=ready_chain(core)
    if chain['chain']!=proposal['chain']:
        raise ReviewError('This workflow requires a synchronised node on the bound network.')
    final=bounded_transaction(bytes.fromhex(proposal['raw_tx']))
    if (final.txid().hex()!=proposal['txid'] or len(final.vin)>256 or len(final.vout)>256
            or chain['blocks']<final.locktime):
        raise ReviewError('The raw transaction identity, dimensions or locktime are invalid.')
    tx=Transaction(final.version,[TransactionInput(item.txid,item.vout,sequence=item.sequence)
                                  for item in final.vin],final.vout,final.locktime)
    binding=proposal['desktop_workflow']
    if string_digest(tx.serialize())!=binding['transaction_hash']:
        raise ReviewError('Raw transaction differs from the bound unsigned transaction.')

    spent=[]
    policies=[]
    signatures=[]
    for item in final.vin:
        point=rpc(core,'gettxout',[item.txid.hex(),item.vout,True],timeout=5)
        if (not point or type(point.get('confirmations')) is not int or point['confirmations']<=0
                or point.get('coinbase') and point['confirmations']<101):
            raise ReviewError('An input is no longer confirmed and unspent on this node.')
        output=TransactionOutput(sats(point['value']),Script(bytes.fromhex(point['scriptPubKey']['hex'])))
        spent.append(output)
        metadata={}
        if output.script_pubkey.script_type()=='p2wsh':
            if not item.witness.items:
                raise ReviewError('Native SegWit witness policy is missing.')
            metadata[b'\x05']=item.witness.items[-1]
        policies.append(metadata)
        fields={}
        if item.script_sig.data:
            fields[b'\x07']=item.script_sig.data
        if item.witness.items:
            fields[b'\x08']=item.witness.serialize()
        signatures.append(fields)

    proof=FundingProof.from_verified_prevouts(tx,spent,policies)
    for index,fields in enumerate(signatures):
        if verify_input(proof.document,index,fields,spent)!=fields:
            raise ReviewError('The raw transaction has a noncanonical or invalid signature.')
    _,change=resolved_plan(binding['intent'],binding['resolved'],proof)
    assignments=binding['resolved']['input_wallets']
    maximum={edge['from'] for edge in binding['intent']['edges'] if edge['max']}
    for wallet in set(assignments):
        indices=[index for index,owner in enumerate(assignments) if owner==wallet]
        verify_group(core,proof,wallet,indices,[row for row in change if row['wallet_id']==wallet],wallet in maximum)
    outputs=[{'n':i,'script':out.script_pubkey.data.hex(),'sats':out.value} for i,out in enumerate(tx.vout)]
    verify_output_policies(ops,{**proposal,'output_policies':binding['resolved']['output_policies']},{'outputs':outputs})
