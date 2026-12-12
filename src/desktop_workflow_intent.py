"""Local review of the minimum operational transaction plan."""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import re

from desktop_multisig_proofs import witness_policy
from desktop_transaction_preparation import hex_id, shape
from desktop_transaction_review import ReviewError, units
from desktop_workflow_proofs import dust, OUTPUT_KINDS
from vendor.embit import compact
from vendor.embit.base import EmbitError
from vendor.embit.networks import NETWORKS
from vendor.embit.script import Script, address_to_scriptpubkey

RESOURCE = re.compile(r'\["descriptor","[0-9a-f]{64}"\]')
RATE = re.compile(r'(?:0|[1-9][0-9]{0,3})(?:\.[0-9]{1,8})?')


def source_id(value):
    if not isinstance(value, str) or not RESOURCE.fullmatch(value):
        raise ReviewError('Only assigned descriptor wallets can fund a Desktop transaction.')
    return value


def network_script(address):
    try:
        if not isinstance(address, str) or not 14 <= len(address) <= 90:
            raise ValueError()
        script = address_to_scriptpubkey(address)
        if script.script_type() not in OUTPUT_KINDS or script.address(NETWORKS['main']) != address:
            raise ValueError()
        return script
    except (ValueError, EmbitError, TypeError):
        raise ReviewError('Enter a supported Bitcoin mainnet receiving address.') from None


def canonical_script(value):
    if not isinstance(value, str) or len(value) not in (44, 46, 50, 68) or not hex_id(value, len(value)):
        raise ReviewError('Funding returned an invalid output script.')
    script=Script(bytes.fromhex(value))
    if script.script_type() not in OUTPUT_KINDS:
        raise ReviewError('Funding returned an unsupported output script.')
    return script


@dataclass(frozen=True)
class Payment:
    wallet_id: str
    script: str
    sats: int | None

    @property
    def key(self):
        return self.wallet_id, self.script


def review_inputs(value, permitted):
    shape(value, 'payments fees')
    payments, fees = {}, {}
    if (not isinstance(value['payments'], list) or not 1 <= len(value['payments']) <= 128 or
            not isinstance(value['fees'], list) or not 1 <= len(value['fees']) <= 32):
        raise ReviewError('Supply bounded payment and fee lists.')
    maxima = set()
    for item in value['payments']:
        shape(item, 'wallet_id address sats')
        ident = source_id(item['wallet_id'])
        permitted(ident)
        script = network_script(item['address'])
        amount = item['sats']
        payment = Payment(ident, script.data.hex(), None if amount is None else units(amount, 'payment', dust(script)))
        if payment.key in payments or (amount is None and ident in maxima):
            raise ReviewError('Payment groups must be distinct and each source can have one maximum payment.')
        payments[payment.key] = payment
        if amount is None:
            maxima.add(ident)
    for row in value['fees']:
        shape(row, 'wallet_id rate')
        ident = source_id(row['wallet_id'])
        permitted(ident)
        rate = row['rate']
        if not isinstance(rate, str) or not RATE.fullmatch(rate) or not 0 < Decimal(rate) <= 1000 or ident in fees:
            raise ReviewError('Enter a positive fee rate for each contributing wallet.')
        fees[ident] = Decimal(rate)
    if sum(fees.values()) > 1000:
        raise ReviewError('The combined fee rate is above the Desktop limit.')
    return tuple(payments.values()), fees


def vsize(proof):
    witness = []
    kinds = {'p2wpkh':273, 'p2tr':231, 'p2pkh':720, 'p2sh':365}
    weight = 4 * len(proof.binary) - 164 * len(proof.tx.vin)
    for fields, policy in zip(proof.document['inputs'],proof.policies):
        witness.append(policy.kind!='p2pkh')
        if policy.kind=='p2wsh':
            script=fields[b'\x05']
            info=witness_policy(script)
            dummy=int(info['dummy'])
            weight+=164+1+dummy+info['threshold']*74+len(compact.to_bytes(len(script)))+len(script)
        else:
            weight+=kinds[policy.kind]
    return (weight+(2+witness.count(False) if any(witness) else 0)+3)//4


def fee_shares(rates, size):
    exact={wallet:rate*size for wallet,rate in rates.items()}
    whole={wallet:int(amount.to_integral_value(rounding=ROUND_FLOOR)) for wallet,amount in exact.items()}
    residue=int(sum(exact.values()).to_integral_value(rounding=ROUND_CEILING))-sum(whole.values())
    order=sorted(exact,key=lambda wallet:(-(exact[wallet]-whole[wallet]),wallet))
    for wallet in order[:residue]:
        whole[wallet]+=1
    return whole


def verify_resolved(proof, original, rates, funded_payments, changes, assignments):
    if not isinstance(assignments,list) or len(assignments)!=len(proof.spent):
        raise ReviewError('Funding omitted a sending wallet assignment.')
    expected={(p.wallet_id,p.script):p.sats for p in original}
    maxima={p.wallet_id for p in original if p.sats is None}
    sources={p.wallet_id for p in original}|set(rates)
    if {source_id(value) for value in assignments} != sources:
        raise ReviewError('The funded transaction added or omitted a sending wallet.')
    if not isinstance(funded_payments,list) or len(funded_payments)!=len(original):
        raise ReviewError('The funded transaction added or omitted a reviewed payment.')
    payments, outputs, spending, funds, change_ids = {}, Counter(), Counter(), Counter(), set()
    for ident, prev in zip(assignments,proof.spent):
        funds[ident]+=prev.value
    for row in funded_payments:
        shape(row, 'wallet_id script sats')
        ident=source_id(row['wallet_id'])
        script=canonical_script(row['script'])
        key=ident,row['script']
        value=units(row['sats'],'resolved payment',dust(script))
        if key not in expected or key in payments or expected[key] not in (None,value):
            raise ReviewError('The funded transaction changed a reviewed recipient or payment.')
        payments[key]=value
        outputs[row['script']]+=value
        spending[ident]+=value
    for row in changes:
        shape(row,'wallet_id script sats')
        ident=source_id(row['wallet_id'])
        script=canonical_script(row['script'])
        value=units(row['sats'],'change',dust(script))
        if (ident not in sources or ident in maxima or ident in change_ids or row['script'] in outputs):
            raise ReviewError('The funded transaction contains conflicting or unsupported change.')
        change_ids.add(ident)
        outputs[row['script']]=value
        spending[ident]+=value
    proof.match_outputs([{'script':script,'sats':amount} for script,amount in outputs.items()])
    calculated=fee_shares(rates,vsize(proof))
    if proof.fee!=sum(calculated.values()) or any(funds[id]-spending[id]!=calculated.get(id,0) for id in sources):
        raise ReviewError('The funded inputs do not match the agreed payment, change and fee allocation.')
    return calculated
