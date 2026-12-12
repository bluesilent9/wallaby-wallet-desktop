"""Verify funded PSBTs and per-input signatures independently of Wallet Server."""
import base64
from collections import Counter
from dataclasses import dataclass

from desktop_multisig_proofs import verified, witness_policy
from desktop_psbt_proofs import MAX_BYTES, decode, serialize, utxos, verify_input, final_transaction
from desktop_transaction_review import ReviewError
from vendor.embit.base import EmbitError
from vendor.embit.hashes import hash160, sha256
from vendor.embit.networks import NETWORKS
from vendor.embit.script import Script
from wallet_ops import MAX_SATS

INPUT_KINDS = {'p2pkh', 'p2sh', 'p2wpkh', 'p2wsh', 'p2tr'}
OUTPUT_KINDS = INPUT_KINDS
RBF = 0xfffffffd


def packet(value):
    if not isinstance(value, str) or not 8 <= len(value) <= 4 * MAX_BYTES // 3:
        raise ReviewError('Invalid or oversized Desktop transaction PSBT.')
    try:
        raw = base64.b64decode(value, validate=True)
        if base64.b64encode(raw).decode() != value or not raw.startswith(b'psbt\xff'):
            raise ValueError()
        data = decode(raw)
        if len(data['inputs']) > 256 or len(data['outputs']) > 256:
            raise ValueError()
        return data
    except (ValueError, EmbitError, RuntimeError, IndexError, OverflowError):
        raise ReviewError('The Desktop transaction PSBT is not a bounded canonical packet.') from None


def display(script, sats):
    return {'address': Script(bytes.fromhex(script)).address(NETWORKS['main']), 'sats': sats}


def dust(script):
    return 3 * (8 + 1 + len(script.data) + (67 if script.script_type() in ('p2wpkh', 'p2wsh', 'p2tr') else 148))


@dataclass(frozen=True)
class InputPolicy:
    kind: str
    required: int
    height: int


def input_policy(txout, fields):
    script = txout.script_pubkey
    kind = script.script_type()
    related = {b'\0'} if b'\0' in fields else set()
    if b'\x01' in fields:
        related.add(b'\x01')
    if kind == 'p2sh':
        redeem = fields.get(b'\x04', b'')
        if redeem and (Script(redeem).script_type() != 'p2wpkh' or hash160(redeem) != script.data[2:-1]):
            raise ReviewError('Only standard wrapped single-key SegWit inputs are supported.')
        if redeem:
            related.add(b'\x04')
    if kind == 'p2wsh':
        witness = fields.get(b'\x05', b'')
        if sha256(witness) != script.data[2:]:
            raise ReviewError('The witness policy differs from its funding output.')
        related.add(b'\x05')
        policy = witness_policy(witness)
        for key,path in fields.items():
            if len(key)==34 and key[0]==6 and key[1:] in policy['keys'] and valid_origin(path):
                related.add(key)
        result = InputPolicy(kind, policy['threshold'], policy['height'] or 0)
    else:
        result = InputPolicy(kind, 1, 0)
    if kind not in INPUT_KINDS or set(fields) != related:
        raise ReviewError('Unsupported input policy or unrelated PSBT metadata.')
    return result


def valid_origin(path):
    return 4<=len(path)<=132 and len(path)%4==0


def output_metadata(fields, script):
    kind=script.script_type()
    for key,value in fields.items():
        if key==b'\x00' and kind=='p2sh' and hash160(value)==script.data[2:-1]:
            continue
        if key==b'\x01' and kind=='p2wsh' and sha256(value)==script.data[2:]:
            continue
        if len(key) in (34,66) and key[0]==2 and valid_origin(value):
            continue
        if kind=='p2tr' and (key==b'\x05' and len(value)==32 or
                            len(key)==33 and key[0]==7 and value[:1]==b'\x00' and valid_origin(value[1:])):
            continue
        raise ReviewError('The funded transaction contains unrelated output metadata.')


class FundingProof:
    def __init__(self, psbt):
        self.psbt = psbt
        self.document = packet(psbt)
        if set(self.document['global']) != {b'\0'}:
            raise ReviewError('The funded transaction contains unrelated PSBT metadata.')
        tx = self.document['tx']
        for fields,output in zip(self.document['outputs'],tx.vout):
            output_metadata(fields,output.script_pubkey)
        self.spent = utxos(self.document)
        self.check_funding()

    @classmethod
    def from_verified_prevouts(cls, tx, spent, inputs):
        proof=cls.__new__(cls)
        proof.document={'global':{b'\x00':tx.serialize()},'tx':tx,'inputs':inputs}
        proof.spent=spent
        proof.check_funding()
        return proof

    def check_funding(self):
        tx=self.tx
        self.policies = [input_policy(output, fields) for output, fields in zip(self.spent, self.document['inputs'])]
        points = {(row.txid, row.vout) for row in tx.vin}
        if (tx.version != 2 or len(points) != len(tx.vin) or any(row.sequence != RBF for row in tx.vin)
                or tx.locktime != max(policy.height for policy in self.policies)):
            raise ReviewError('The funded transaction uses unexpected inputs, sequence or locktime.')
        if any(output.script_pubkey.script_type() not in OUTPUT_KINDS or
               not dust(output.script_pubkey) <= output.value <= MAX_SATS for output in tx.vout):
            raise ReviewError('The funded transaction contains an unsupported or dust output.')
        funding = sum(output.value for output in self.spent)
        paid = sum(output.value for output in tx.vout)
        self.fee = funding - paid
        if not 0 < self.fee <= 1_000_000 or funding > MAX_SATS or self.fee > 1000 * len(tx.serialize()):
            raise ReviewError('The transaction fee exceeds Desktop funding limits.')

    @property
    def tx(self):
        return self.document['tx']

    @property
    def binary(self):
        return self.document['global'][b'\0']

    def match_outputs(self, outputs):
        expected = Counter((row['script'], row['sats']) for row in outputs)
        actual = Counter((output.script_pubkey.data.hex(), output.value) for output in self.tx.vout)
        if expected != actual:
            raise ReviewError('A recipient, change output or amount changed in the funded transaction.')

    def inspect_signatures(self, signed_psbt):
        if signed_psbt is None:
            return [0] * len(self.spent), None
        signed = packet(signed_psbt)
        if signed['global'] != self.document['global'] or signed['outputs']!=self.document['outputs']:
            raise ReviewError('A signing result changed the transaction or added PSBT metadata.')
        progress = []
        for index, (original, updated, policy) in enumerate(zip(self.document['inputs'], signed['inputs'], self.policies)):
            if any(updated.get(key) != val for key, val in original.items()):
                raise ReviewError('A signing result changed previous-output or script data.')
            extra = {key: val for key, val in updated.items() if key not in original}
            if not extra:
                progress.append(0)
            elif policy.kind == 'p2wsh':
                if any(key not in (b'\x08', b'\x03') and not (len(key) == 34 and key[0] == 2) for key in extra):
                    raise ReviewError('Unexpected multisig signature data.')
                signatures = verified(self.document, index, updated, self.spent, False)
                progress.append(len([key for key in signatures if key[0] == 2]))
            else:
                if any(key not in (b'\x07', b'\x08', b'\x13', b'\x03') and not
                       (len(key) in (34, 66) and key[0] == 2) for key in extra):
                    raise ReviewError('Unexpected signature data.')
                verify_input(self.document, index, updated, self.spent)
                progress.append(1)
        complete = all(count >= policy.required for count, policy in zip(progress, self.policies))
        return progress, final_transaction(base64.b64encode(serialize(signed))).serialize().hex() if complete else None

def unsigned_from_signed(signed_psbt):
    document=packet(signed_psbt)
    for index, fields in enumerate(document['inputs']):
        document['inputs'][index]={key:value for key,value in fields.items()
                                   if key[0] not in (2,3,7,8,19,20)}
    return base64.b64encode(serialize(document)).decode()
