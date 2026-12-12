import os
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from desktop_local import test_wallet_password as check_password
from desktop_mempool import GuestMempool, transaction, projected


class GuestMempoolTests(unittest.TestCase):
    def fixture(self, count=1):
        def read(core, method, params=None, timeout=5):
            if method == 'getblockchaininfo':
                return {'blocks': 1, 'bestblockhash': 'tip', 'initialblockdownload': False}
            if method == 'getmempoolinfo':
                return {'size': count, 'loaded': True, 'mempoolminfee': '0.00001000',
                        'minrelaytxfee': '0.00001000'}
            if method == 'estimatesmartfee':
                return {}
            if method == 'getblockheader':
                return {'height': 1, 'time': 123, 'nTx': 1}
            if method == 'getblock':
                return {'size': 200, 'weight': 680}
            self.fail(f'Unexpected Core method {method}')
        return read

    def wait(self, signal):
        self.assertTrue(signal.wait(3), 'fixture did not advance')

    def settled(self, service, core):
        for _ in range(300):
            snapshot = service.snapshot(core, False)
            if not snapshot['loading']:
                return snapshot
            time.sleep(.01)
        self.fail('snapshot did not settle')

    def test_delayed_projection_is_loading_until_it_finishes(self):
        core, service = object(), GuestMempool()
        started, release = threading.Event(), threading.Event()

        def projection(_):
            started.set()
            if not release.wait(3):
                raise RuntimeError('fixture timeout')
            return {'projected_blocks': [{'weight': 300}], 'mempool_transactions': 1}

        with patch('desktop_mempool.read', side_effect=self.fixture()), patch('desktop_mempool.projected', side_effect=projection):
            self.assertTrue(service.snapshot(core, False)['loading'])
            self.wait(started)
            pending = service.snapshot(core, False)
            self.assertTrue(pending['loading'])
            self.assertEqual(pending['mempool_transactions'], 1)
            self.assertEqual(pending['recent_blocks'][0]['weight'], 680)
            release.set()
            ready = self.settled(service, core)
            self.assertEqual(ready['projected_blocks'][0]['weight'], 300)
            self.assertNotIn('projection_error', ready)

    def test_projection_failure_and_known_empty_are_distinct(self):
        core, service = object(), GuestMempool()
        with patch('desktop_mempool.read', side_effect=self.fixture()), patch('desktop_mempool.projected', side_effect=ValueError):
            service.snapshot(core, False)
            failed = self.settled(service, core)
            self.assertIn('projection_error', failed)
            self.assertEqual(failed['mempool_transactions'], 1)
        another = object()
        with patch('desktop_mempool.read', side_effect=self.fixture(0)), patch('desktop_mempool.projected') as projection:
            service.snapshot(another, False)
            empty = self.settled(service, another)
            self.assertEqual(empty['mempool_transactions'], 0)
            self.assertNotIn('projection_error', empty)
            projection.assert_not_called()

    def test_parent_package_and_incomplete_pages(self):
        parent, child = 'a'*64, 'b'*64
        page = {'snapshot': 'example', 'total': 2, 'offset': 0, 'next_offset': None,
                'entries': {parent: {'vsize': 100, 'fees': {'modified': '0'}, 'depends': []},
                            child: {'vsize': 150, 'fees': {'modified': '0.00001000'}, 'depends': [parent]}}}
        with patch('desktop_mempool.read', return_value=page):
            block = projected(object())['projected_blocks'][0]
            self.assertEqual((block['weight'], block['fees_sats'], block['tx_count']), (1000, 1000, 2))
        with patch('desktop_mempool.read', return_value={**page, 'total': 3}):
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                projected(object())

    def test_transaction_requires_exact_id_and_verified_presence(self):
        txid = 'a'*64
        tx = {'txid': txid, 'vsize': 100, 'size': 100, 'weight': 400, 'version': 2,
              'locktime': 0, 'vin': [], 'vout': []}
        with patch('desktop_mempool.read', side_effect=[tx, {}, {**tx, 'blockhash': 'tip'},
                {'height': 5, 'time': 123, 'confirmations': 1}, tx, ValueError]) as rpc:
            with self.assertRaises(ValueError):
                transaction(None, txid+':0')
            self.assertFalse(transaction(None, txid)['transaction']['status']['confirmed'])
            self.assertTrue(transaction(None, txid)['transaction']['status']['confirmed'])
            self.assertFalse(transaction(None, txid)['available'])
            self.assertEqual([call.args[1] for call in rpc.call_args_list],
                             ['getrawtransaction','getmempoolentry','getrawtransaction','getblockheader',
                              'getrawtransaction','getmempoolentry'])

    def test_not_found_requires_a_synced_index_and_finished_chain(self):
        from wallet_ops import CoreRPCRejected
        for index,chain,missing in [
            ({'txindex':{'synced':True,'best_block_height':123}},
             {'blocks':123,'initialblockdownload':False},True),
            ({},{'blocks':123,'initialblockdownload':False},False),
            ({'txindex':{'synced':False,'best_block_height':123}},
             {'blocks':123,'initialblockdownload':False},False),
            ({'txindex':{'synced':True,'best_block_height':123}},
             {'blocks':124,'initialblockdownload':False},False),
            ({'txindex':{'synced':True,'best_block_height':123}},
             {'blocks':123,'initialblockdownload':True},False)]:
            with self.subTest(index=index,chain=chain), patch('desktop_mempool.read',side_effect=[
                    CoreRPCRejected('getrawtransaction',-5),index,chain]):
                result=transaction(object(),'a'*64)
                self.assertEqual(result.get('status')=='not_found',missing)

    def test_watch_only_and_unencrypted_reject_before_native_prompt(self):
        workspace = SimpleNamespace(ops=SimpleNamespace(core=None), rename_guard=lambda: None, environment={})
        for info, reason in [({'private_keys_enabled': False}, 'no local private'),
                             ({'private_keys_enabled': True}, 'does not use')]:
            with patch('desktop_local.rpc', side_effect=[['example'], info]), patch('wallet_setup.secret_dialog') as prompt:
                with self.assertRaisesRegex(ValueError, reason):
                    check_password(workspace, 'example', None)
                prompt.assert_not_called()


    @unittest.skipUnless(os.environ.get('WALLABY_TEST_BITCOIND'), 'isolated Core binary required')
    def test_regtest_pending_transaction_projects_then_confirms_in_exact_block(self):
        from regtest_support import Regtest
        from wallet_ops import rpc

        node = Regtest()
        self.addCleanup(node.close)
        core = node.core
        rpc(core, 'createwallet', ['guest-fixture'])
        address = rpc(core, 'getnewaddress', wallet='guest-fixture')
        rpc(core, 'generatetoaddress', [101, address])
        txid = rpc(core, 'sendtoaddress', [address, '0.001'], 'guest-fixture')
        pending = projected(core)
        self.assertEqual(pending['mempool_transactions'], 1)
        self.assertGreater(pending['projected_blocks'][0]['weight'], 0)
        status = transaction(core, txid)['transaction']['status']
        self.assertFalse(status['confirmed'])
        [block_hash] = rpc(core, 'generatetoaddress', [1, address])
        for _ in range(60):
            result = transaction(core, txid)
            if result['available'] and result['transaction']['status']['confirmed']:
                break
            time.sleep(.05)
        self.assertTrue(result['available'])
        self.assertEqual(result['transaction']['status']['block_hash'], block_hash)
        self.assertEqual(projected(core)['mempool_transactions'], 0)
