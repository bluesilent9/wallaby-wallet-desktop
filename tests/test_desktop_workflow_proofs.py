"""Deterministic synthetic transactions for the multi-wallet proof verifier."""
from base64 import b64encode
import unittest

from desktop_multisig_proofs import witness_policy
from desktop_psbt_proofs import serialize
from desktop_transaction_review import ReviewError
from desktop_workflow_proofs import FundingProof
from vendor.embit.ec import PrivateKey
from vendor.embit.hashes import sha256
from vendor.embit.script import Script, p2wpkh, p2pkh_from_p2wpkh
from vendor.embit.transaction import Transaction, TransactionInput, TransactionOutput

KEYS = [PrivateKey(bytes(31) + bytes([index])) for index in (7, 8, 9)]
DEST = Script(b'\x00\x14' + b'\xa7' * 20)


def pair_fixture(*, vault=False, locktime=None):
    first, second, third = [key.get_public_key().sec() for key in KEYS]
    witness_script = (b'\x01\x65\xb1\x69' if vault else b'') + b'\x52\x21' + second + b'\x21' + third + b'\x52\xae'
    spent = [TransactionOutput(150_000, p2wpkh(KEYS[0].get_public_key())),
             TransactionOutput(50_000, Script(b'\x00\x20'+sha256(witness_script)))]
    prior = [Transaction(vin=[TransactionInput(bytes([i+1])*32,0)],vout=[prev]) for i,prev in enumerate(spent)]
    tx = Transaction(version=2,vin=[TransactionInput(t.txid(),0,sequence=0xfffffffd) for t in prior],
                     vout=[TransactionOutput(193_000,DEST),TransactionOutput(6_000,spent[0].script_pubkey)],
                     locktime=(101 if vault else 0) if locktime is None else locktime)
    maps = [{b'\0':t.serialize(),b'\x01':out.serialize()} for t,out in zip(prior,spent)]
    maps[1][b'\x05']=witness_script
    document={'global':{b'\0':tx.serialize()},'tx':tx,'inputs':maps,'outputs':[{},{}]}
    def encoded():
        return b64encode(serialize(document)).decode()
    def signature(index,key):
        script=p2pkh_from_p2wpkh(spent[0].script_pubkey) if index==0 else Script(witness_script)
        digest=tx.sighash_segwit(index,script,spent[index].value)
        maps[index][b'\x02'+key.get_public_key().sec()]=key.sign(digest).serialize()+b'\x01'
    return document,encoded,signature


class ProofTests(unittest.TestCase):
    def test_two_wallets_threshold_and_exact_final_transaction(self):
        _, encoded, sign=pair_fixture()
        funded=FundingProof(encoded())
        self.assertEqual(funded.fee,1000)
        self.assertEqual([policy.required for policy in funded.policies],[1,2])
        self.assertEqual(funded.inspect_signatures(encoded()),([0,0],None))
        sign(0,KEYS[0]);sign(1,KEYS[1])
        self.assertEqual(funded.inspect_signatures(encoded()),([1,1],None))
        sign(1,KEYS[1])
        self.assertEqual(funded.inspect_signatures(encoded()),([1,1],None))
        sign(1,KEYS[2])
        progress,hex_tx=funded.inspect_signatures(encoded())
        self.assertEqual(progress,[1,2])
        final=Transaction.parse(bytes.fromhex(hex_tx))
        self.assertEqual(final.txid(),funded.tx.txid())
        self.assertEqual(final.vout[0].script_pubkey.data,DEST.data)

    def test_different_key_or_altered_funding_never_counts(self):
        doc, encoded, sign=pair_fixture()
        funded=FundingProof(encoded())
        sign(1,KEYS[0])
        with self.assertRaises(ValueError):
            funded.inspect_signatures(encoded())
        doc['inputs'][1].pop(b'\x02'+KEYS[0].get_public_key().sec())
        doc['inputs'][0][b'\x01']=b'altered'
        with self.assertRaises(ReviewError):
            funded.inspect_signatures(encoded())

    def test_explicit_vault_lock_and_no_unrelated_metadata(self):
        doc, encoded, _=pair_fixture(vault=True)
        self.assertEqual(witness_policy(doc['inputs'][1][b'\x05'])['height'],101)
        self.assertEqual(FundingProof(encoded()).tx.locktime,101)
        _, wrong,_=pair_fixture(vault=True,locktime=100)
        with self.assertRaises(ReviewError):
            FundingProof(wrong())
        doc['outputs'][0][b'\xfc']=b'unrelated'
        with self.assertRaises(ReviewError):
            FundingProof(encoded())

    def test_payment_change_and_amounts_are_verified_against_bytes(self):
        _, encoded,_=pair_fixture()
        funded=FundingProof(encoded())
        outputs=[{'script':value.script_pubkey.data.hex(),'sats':value.value} for value in funded.tx.vout]
        funded.match_outputs(outputs)
        for change in ({'sats':999},{'script':'00'},{'sats':193001}):
            with self.subTest(change=change),self.assertRaises(ReviewError):
                funded.match_outputs([outputs[0],{**outputs[1],**change}])


if __name__=='__main__':
    unittest.main()
