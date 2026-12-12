"""Trusted Core checks for the local portion of a Desktop multi-wallet approval."""
import json

from desktop_transaction_preparation import string_digest
from desktop_transaction_review import ReviewError, ready_chain
from desktop_workflow_proofs import display, unsigned_from_signed, FundingProof
from public_policy import descriptors
from vendor.embit.descriptor import Descriptor
from vendor.embit.script import Script
from wallet_ops import rpc, sats


def resource(rows, name):
    descriptors({'wallet_name': name, 'descriptors': rows})
    bodies = {row['desc'].split('#')[0] for row in rows}
    return json.dumps(['descriptor', string_digest('\n'.join(sorted(bodies)).encode())], separators=(',', ':'))


def verify_outpoints(core, proof, review):
    chain = ready_chain(core)
    if chain['chain'] != 'main':
        raise ReviewError('This workflow requires a synchronised Bitcoin mainnet node.')
    if chain['blocks'] < proof.tx.locktime:
        raise ReviewError('The selected transaction has a mandatory vault height that this node has not reached.')
    if len(review['inputs']) != len(proof.spent) or int(review['fee_sats']) != proof.fee:
        raise ReviewError('Local Bitcoin Core interpreted a different transaction or fee.')
    for txin, spent, local in zip(proof.tx.vin, proof.spent, review['inputs']):
        if (txin.txid.hex(), txin.vout, txin.sequence, spent.value) != (
                local['txid'], local['vout'], local['sequence'], int(local['sats'])):
            raise ReviewError('A PSBT input differs from local Bitcoin Core.')
        point = rpc(core, 'gettxout', [local['txid'], local['vout'], True], timeout=5)
        if (not point or type(point.get('confirmations')) is not int or not point['confirmations'] > 0
                or point.get('coinbase') and point['confirmations'] < 101
                or sats(point['value']) != spent.value or point['scriptPubKey']['hex'] != spent.script_pubkey.data.hex()):
            raise ReviewError('A selected input is no longer eligible, confirmed and unspent on this node.')


def matched_wallets(core, wallet_id):
    matches = {}
    for name in rpc(core, 'listwallets', timeout=5):
        try:
            rows = rpc(core, 'listdescriptors', [False], name, timeout=5)['descriptors']
            identity = resource(rows, name)
        except ValueError:
            continue
        if identity == wallet_id:
            matches[name] = rows
    return matches


def verify_change(core, monitors, change):
    script = Script(bytes.fromhex(change['script']))
    address = display(change['script'], change['sats'])['address']
    for monitor, rows in monitors.items():
        details = rpc(core, 'getaddressinfo', [address], monitor, timeout=5)
        if (not (details.get('ismine') or details.get('iswatchonly')) or details.get('ischange') is not True or
                details.get('scriptPubKey') != script.data.hex() or not details.get('solvable')):
            continue
        for row in rows:
            if not row.get('internal') or not row.get('active'):
                continue
            descriptor=row['desc']
            candidate=Descriptor.from_string(descriptor)
            first=row.get('next_index',row.get('next'))
            bounds=row.get('range')
            if (type(first) is not int or not isinstance(bounds,list) or len(bounds)!=2 or
                    not bounds[0]<=first<=bounds[1]<2**31 or not candidate.is_wildcard):
                continue
            # The Server can reserve more than one future index while the local
            # wallet's cursor remains unchanged. Verify against its own keypool.
            end=min(bounds[1],first+255)
            derived=rpc(core,'deriveaddresses',[descriptor,[first,end]],timeout=10)
            if address in derived and derived.count(address)==1:
                index=first+derived.index(address)
                if candidate.derive(index).script_pubkey().data==script.data:
                    return
    raise ReviewError('The reviewed change does not match a current local internal wallet policy.')


def verify_group(core, proof, wallet_id, scopes, changes, maximum):
    monitors = matched_wallets(core, wallet_id)
    if not monitors:
        raise ReviewError('Load the locally verified funding wallet policy before approving this transaction.')
    outpoints = {(proof.tx.vin[i].txid.hex(), proof.tx.vin[i].vout) for i in scopes}
    for monitor in monitors:
        available = {(row['txid'], row['vout']) for row in rpc(core, 'listunspent', [1, 9999999, [], False], monitor, timeout=10)
                     if row.get('safe') is True and row.get('solvable') is True}
        eligible = outpoints == available if maximum else outpoints <= available
        if eligible:
            break
    else:
        raise ReviewError('Bitcoin Core could not independently verify the complete selected funding requirement.')
    for change in changes:
        verify_change(core, monitors, change)


def approve_binding(ops, proposal, local_review):
    from desktop_workflow import local_binding, resolved_plan
    from policy_refresh import verify_output_policies
    core = ops.core
    signing = proposal['kind'] == 'sign_psbt_partial'
    binding = local_binding(proposal['desktop_workflow'],proposal['psbt'],proposal['kind'])
    check_packet = proposal['psbt']
    proof = FundingProof(check_packet if signing else unsigned_from_signed(check_packet))
    if string_digest(proof.binary)!=binding['transaction_hash']:
        raise ReviewError('Wallet Server changed the bound Desktop transaction.')
    _,change = resolved_plan(binding['intent'],binding['resolved'],proof)
    verify_outpoints(core,proof,local_review)
    assignments=binding['resolved']['input_wallets']
    maxima={row['from'] for row in binding['intent']['edges'] if row['max']}
    if signing:
        signer=local_review['wallet']
        info=rpc(core,'getwalletinfo',[],signer,timeout=5)
        if info.get('private_keys_enabled') is not True or info.get('scanning') is not False or info.get('external_signer'):
            raise ReviewError('The protected wallet is not ready for independent signing.')
        groups={binding['wallet_id']}
    else:
        groups=set(assignments)
    for wallet_id in groups:
        scopes=[index for index,wallet in enumerate(assignments) if wallet==wallet_id]
        if not scopes or signing and any(signer not in local_review['inputs'][i]['wallets'] for i in scopes):
            raise ReviewError('The local signing key does not control every assigned input.')
        verify_group(core,proof,wallet_id,scopes,[c for c in change if c['wallet_id']==wallet_id],wallet_id in maxima)
    verify_output_policies(ops,{**proposal,'output_policies':binding['resolved']['output_policies']},local_review)
    if signing:
        for row in ops.store.read()['completed'].values():
            previous=row.get('proposal',{})
            other=previous.get('desktop_workflow',{})
            if (previous.get('wallet')==signer and other.get('transaction_hash')==binding['transaction_hash']
                    and other.get('wallet_id')==binding['wallet_id']):
                raise ReviewError('This wallet already has a local signing receipt for the exact transaction.')
        return binding['transaction_hash']
    _,final=proof.inspect_signatures(check_packet)
    if not final or string_digest(bytes.fromhex(final))!=binding['final_hash']:
        raise ReviewError('The final transaction or witness differs from the approved broadcast reference.')
    return binding['final_hash']


def verify_signer_result(original, signed, indices):
    from desktop_multisig_proofs import verified
    from desktop_psbt_proofs import verify_input
    from desktop_workflow_proofs import packet
    proof=FundingProof(original)
    returned=packet(signed)
    if returned['global'].get(b'\0')!=proof.binary:
        raise ReviewError('Bitcoin Core returned different unsigned transaction bytes.')
    for index in indices:
        fields=returned['inputs'][index]
        if not any(key[0] in (2,7,8,19,20) for key in fields):
            continue
        validator=verified if proof.policies[index].kind=='p2wsh' else verify_input
        if validator is verified:
            validator(proof.document,index,fields,proof.spent,False)
        else:
            validator(proof.document,index,fields,proof.spent)
