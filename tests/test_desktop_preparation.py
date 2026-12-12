"""Synthetic PSBT/transport fixtures. No Core signing or live funds."""
import base64
import copy
import unittest
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

from desktop_transaction_preparation import PATH, PreparationSession, ReviewError, canonical, signer_review, string_digest
from desktop_transaction_review import decoded_packet, verify_signer
from vendor.embit import compact
from vendor.embit.ec import PrivateKey
from vendor.embit.networks import NETWORKS
from vendor.embit.script import Script, Witness, p2pkh_from_p2wpkh, p2wpkh
from vendor.embit.transaction import Transaction, TransactionInput, TransactionOutput

SERVER = 'a' * 64
SOURCE = '["descriptor","' + 'b' * 64 + '"]'
KEY = PrivateKey(bytes.fromhex('00' * 31 + '02'))
CHANGE_KEY = PrivateKey(bytes.fromhex('00' * 31 + '03')).get_public_key()
OWN = p2wpkh(KEY.get_public_key())
CHANGE = p2wpkh(CHANGE_KEY)
DEST = Script(bytes.fromhex('0014' + '98' * 20))
ADDRESS = DEST.address(NETWORKS['main'])
FEE = 290
AMOUNT = 100_000
CHANGE_VALUE = 32_000
PREVOUT = TransactionOutput(AMOUNT + CHANGE_VALUE + FEE, OWN)
PREVIOUS = Transaction(vin=[TransactionInput(b'\x33' * 32, 0)], vout=[PREVOUT])
POINT = {'txid': PREVIOUS.txid().hex(), 'vout': 0}
CHANGE_ROW = {'script': CHANGE.data.hex(), 'sats': CHANGE_VALUE, 'index': 0}
SIGNER = {'node_id': '9' * 32, 'signer_id': '5' * 64, 'hostname': 'Fixture signing laptop'}


def record(key, value):
    return compact.to_bytes(len(key)) + key + compact.to_bytes(len(value)) + value


def candidate(pay=None, change=None, *, signed=False, bad_signature=False, bad_prev=False, metadata=False):
    tx = Transaction(vin=[TransactionInput(PREVIOUS.txid(), 0, sequence=0xfffffffd)], vout=[
        TransactionOutput(AMOUNT, DEST) if pay is None else pay,
        TransactionOutput(CHANGE_VALUE, CHANGE) if change is None else change])
    raw = tx.serialize()
    scope = record(b'\0', PREVIOUS.serialize()) + record(b'\x01', b'bad' if bad_prev else PREVOUT.serialize())
    if metadata:
        scope += record(b'\xfc', b'private unrelated data')
    if signed:
        digest = tx.sighash_segwit(0, p2pkh_from_p2wpkh(OWN), PREVOUT.value)
        # This deterministic private key exists only in the synthetic fixture.
        signature = KEY.sign(bytes(32) if bad_signature else digest).serialize() + b'\x01'
        tx.vin[0].witness = Witness([signature, KEY.get_public_key().sec()])
        scope += record(b'\x08', tx.vin[0].witness.serialize())
    packet = b'psbt\xff' + record(b'\0', raw) + b'\0' + scope + b'\0\0\0'
    return raw, base64.b64encode(packet).decode(), tx.serialize().hex()


class RemoteFixture:
    def __init__(self):
        self.calls = []
        self.row = None
        self.bad = {}
        self.dropped = False

    def __call__(self, path, value):
        self.calls.append((path, copy.deepcopy(value)))
        if path == PATH:
            raw, packet, _ = candidate()
            self.row = {'version': 1, 'server_id': SERVER, 'request_id': value['request_id'],
                        'intent_hash': string_digest(canonical(value)), 'transaction_hash': string_digest(raw),
                        'resolved': {'inputs': [POINT], 'change': CHANGE_ROW},
                        'state': 'prepared', 'psbt': packet, 'signers': [SIGNER],
                        'signed_psbt': None, 'signed_transaction': None}
        elif path.endswith('/sign'):
            self.row.update(state='awaiting_signature', signers=[])
        elif path.endswith('/cancel'):
            self.row.update(state='cancelled', signers=[])
        if self.dropped:
            self.dropped = False
            raise ValueError('Lost reply')
        return copy.deepcopy({**self.row, **self.bad})


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.remote = RemoteFixture()
        self.session = PreparationSession(SERVER, self.remote, lambda source, funding: self.assertEqual(source, SOURCE))
        self.value = {'source': SOURCE, 'payments': [{'address': ADDRESS, 'amount_sats': AMOUNT}],
                      'fee_sats': FEE}

    def review(self):
        return self.session.dispatch('review', self.value)['id']

    def submit(self, ident):
        return self.session.dispatch('submit', {'id': ident, 'confirmed': True})

    def sign(self, ident):
        return self.session.dispatch('sign', {'id': ident, 'confirmed': True,
                                               **{k: SIGNER[k] for k in ('node_id','signer_id')}})

    def test_provisional_no_node_then_routing_and_verified_final(self):
        ident = self.review()
        self.assertEqual(self.remote.calls, [])
        with self.assertRaises(ReviewError):
            self.session.dispatch('submit', {'id':ident,'confirmed':False})
        first = self.submit(ident)
        self.assertEqual(first['state'], 'prepared')
        self.assertEqual(first['input_count'], 1)
        self.assertEqual(first['change']['sats'], CHANGE_VALUE)
        self.assertEqual(first['payments'], [{'address': ADDRESS, 'sats': AMOUNT}])
        wire = self.remote.calls[0][1]
        self.assertEqual(wire, {'request_id': ident,'network':'main','wallet_id':SOURCE,'inputs':None,
                                'payments':[{'script':DEST.data.hex(),'sats':AMOUNT}],'change':'auto','fee_sats':FEE})
        self.assertEqual(self.sign(ident)['state'], 'awaiting_signature')
        self.assertEqual(set(self.remote.calls[1][1]), {'intent_hash','transaction_hash','node_id','signer_id'})
        _, packet, final = candidate(signed=True, bad_signature=True)
        self.remote.bad = {'state':'signed','signed_psbt':packet,'signed_transaction':final}
        with self.assertRaises(ReviewError):
            self.session.dispatch('status', {'id': ident})
        _, packet, final = candidate(signed=True)
        self.remote.bad.update(signed_psbt=packet,signed_transaction=final[:-2]+'02')
        with self.assertRaises(ReviewError):
            self.session.dispatch('status', {'id': ident})
        self.remote.bad.update(signed_transaction=final)
        self.assertEqual(self.session.dispatch('status', {'id': ident})['state'], 'signed')

    def test_changed_outputs_fee_metadata_and_prevout_hold_signing(self):
        ident = self.review()
        for params in ({'pay':TransactionOutput(AMOUNT+1, DEST)},
                       {'pay':TransactionOutput(AMOUNT, OWN)}, {'bad_prev':True},{'metadata':True}):
            with self.subTest(params=params):
                raw, packet, _ = candidate(**params)
                self.remote.bad = {'psbt':packet,'transaction_hash':string_digest(raw)}
                with self.assertRaises(ReviewError):
                    self.submit(ident)
        raw, packet, _ = candidate(change=TransactionOutput(CHANGE_VALUE+1, CHANGE))
        self.remote.bad = {'psbt':packet,'transaction_hash':string_digest(raw),
                           'resolved': {'inputs':[POINT],'change':{**CHANGE_ROW,'sats':CHANGE_VALUE+1}}}
        with self.assertRaisesRegex(ReviewError,'exact reviewed fee'):
            self.submit(ident)
        with self.assertRaises(ReviewError):
            self.sign(ident)

    def test_loss_uses_exact_same_id_and_cancellation_cannot_revive(self):
        ident = self.review()
        self.remote.dropped = True
        with self.assertRaisesRegex(ValueError, 'Lost reply'):
            self.submit(ident)
        self.submit(ident)
        self.assertEqual(self.remote.calls[0],self.remote.calls[1])
        self.sign(ident)
        self.assertEqual(self.session.dispatch('cancel',{'id':ident,'confirmed':True})['state'],'cancelled')
        self.remote.bad = {'state':'awaiting_signature'}
        with self.assertRaisesRegex(ReviewError,'changed or replayed'):
            self.session.dispatch('status',{'id':ident})

    def test_account_binding_and_unsupported_forms(self):
        for change in ({'fee_sats':True},{'fee_sats':100_001},
                       {'payments':[{'address':'not an address','amount_sats':AMOUNT}]},
                       {'payments':self.value['payments']*2},{'extra':'canvas position'}):
            with self.subTest(change=change), self.assertRaises(ReviewError):
                self.session.dispatch('review',{**self.value,**change})
        ident = self.review()
        for extra in ({'server_id':'f'*64},{'request_id':'7'*32},{'intent_hash':'6'*64},
                      {'state':'awaiting_signature','signers':[]}):
            self.remote.bad=extra
            with self.subTest(extra=extra), self.assertRaises(ReviewError):
                self.submit(ident)

    def test_node_signer_requires_owned_current_inputs_and_exact_change(self):
        raw, packet, _ = candidate()
        binding={'version':1,'intent_hash':'1'*64,'transaction_hash':string_digest(raw),
                 'inputs':[POINT],'payments':[{'script':DEST.data.hex(),'sats':AMOUNT}],
                 'change':CHANGE_ROW,'fee_sats':FEE}
        self.assertEqual(signer_review(binding),raw)
        with self.assertRaises(ReviewError):
            signer_review({**binding,'payments':[{'script':OWN.data.hex(),'sats':AMOUNT}]})
        trusted = {
            'getblockchaininfo': {'chain':'main','initialblockdownload':False,'blocks':100,'headers':100},
            'getwalletinfo': {'private_keys_enabled':True,'descriptors':True,'scanning':False},
            'listdescriptors': {'descriptors':[{'desc':'wpkh('+CHANGE_KEY.sec().hex()+')','active':True,'internal':True,'next_index':0}]},
            'decodepsbt': {'tx':{'txid':Transaction.parse(raw).txid().hex()},'fee':'0.00000290'},
            'listunspent': [{**POINT,'safe':True,'spendable':True,'solvable':True}],
            'gettxout': {'confirmations':4,'value':'0.00132290','scriptPubKey':{'hex':OWN.data.hex()}},
            'getrawtransaction': PREVIOUS.serialize().hex(),
        }
        def rpc(_, method, args=None, *rest, **kwargs):
            if method=='getaddressinfo':
                if args[0]==ADDRESS:return {'ismine':False,'ischange':False}
                is_change=args[0]==CHANGE.address(NETWORKS['main'])
                return {'ismine':True,'solvable':True,'ischange':is_change,
                        'scriptPubKey':(CHANGE if is_change else OWN).data.hex()}
            return trusted[method]
        with patch('desktop_transaction_review.rpc',side_effect=rpc):
            verify_signer(None,'Fixture signing wallet',binding,packet,raw)
            for key, wrong in (('gettxout',None),('listunspent',[]),('getrawtransaction','ff'),
                               ('getwalletinfo',{'private_keys_enabled':False}),
                               ('listdescriptors',{'descriptors':[{'desc':'wpkh('+CHANGE_KEY.sec().hex()+')','active':True,'internal':True,'next_index':1}]})):
                with self.subTest(key=key), patch.dict(trusted,{key:wrong}), self.assertRaises(ValueError):
                    verify_signer(None,'Fixture signing wallet',binding,packet,raw)
        with patch('desktop_transaction_review.rpc',side_effect=ValueError('local node absent')), self.assertRaises(ValueError):
            verify_signer(None,'Fixture signing wallet',binding,packet,raw)
        with self.assertRaises(ReviewError):
            decoded_packet(candidate(signed=True)[1],raw,FEE)

    def test_protected_signer_uses_only_the_wallet_prompt_for_desktop_transactions(self):
        from secure_worker import Workspace
        ops = SimpleNamespace(prepared={}, core=Mock(), sign=Mock(return_value={'queued':True}))
        workspace = SimpleNamespace(lock=threading.RLock(),configure=lambda env:None,environment={},
                                    recovery_state=lambda:{},store=SimpleNamespace(read=lambda:{'pending':{}}),
                                    archives=None,ops=ops)
        for binding in ('desktop_review','desktop_workflow'):
            ops.prepared['id']={'kind':'sign_psbt_partial','created':time.time(),'wallet':'Fixture signer',
                                binding:{'transaction_hash':'a'*64},'review':{'fee_review':{'requires_ack':True}}}
            ops.sign.reset_mock()
            with self.subTest(binding=binding), patch('secure_worker.enforce'), patch(
                    'wallet_ops.rpc',return_value={'unlocked_until':0}), patch(
                    'secure_worker.secret_dialog',return_value='fixture-only-passphrase') as prompt:
                with self.assertRaisesRegex(ValueError,'high fee'):
                    Workspace.dispatch(workspace,'wallet.sign',['id','partial',False],{})
                prompt.assert_not_called()
                self.assertEqual(Workspace.dispatch(workspace,'wallet.sign',['id','partial',True],{}),{'queued':True})
                prompt.assert_called_once()
                self.assertIn('Bitcoin Core wallet passphrase',prompt.call_args.args[0])
                self.assertNotIn('reference',prompt.call_args.args[0])
                ops.sign.assert_called_once_with('id','fixture-only-passphrase','partial',True,None)


if __name__ == '__main__':
    unittest.main()
