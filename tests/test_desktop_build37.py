"""Focused shutdown, inventory and transaction review regressions."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from approval_store import Store, digest
from client_presence import installation_proof
from denial_storage import FileStore
from desktop_broker import Broker
from desktop_version import PACKAGE_VERSION
from wallet_ops import review_wallet_balances


class Build37Tests(unittest.TestCase):
    def test_wallet_projection_counts_change_and_owned_receipt_once(self):
        inputs = [
            {'wallets': ['fixture'], 'txid': 'a'*64, 'vout': 0, 'address': 'a', 'sats': '10000000'},
            {'wallets': ['fixture'], 'txid': 'b'*64, 'vout': 0, 'address': 'b', 'sats': '2000000'},
        ]
        outputs = [
            {'address': 'change', 'sats': '7700000'},
            {'address': 'same-wallet', 'sats': '93005'},
            {'address': 'external', 'sats': '4206895'},
            {'address': 'Script abcd', 'sats': '0'},
        ]
        review = {'inputs': inputs, 'outputs': outputs, 'fee_sats': '100'}
        pinned = copy.deepcopy(review)
        amounts = {row['txid']: int(row['sats']) / 100_000_000 for row in inputs}

        def reply(_core, method, params=None, wallet=None, timeout=0):
            self.assertGreater(timeout, 0)
            if method == 'getbestblockhash':
                return 'tip'
            if method == 'getwalletinfo':
                return {'scanning': False}
            if method == 'getbalances':
                return {'lastprocessedblock': {'hash': 'tip'}, 'mine': {
                    'trusted': '1.20', 'untrusted_pending': '0.04516685', 'immature': '0'}}
            if method == 'gettxout':
                return {'value': amounts[params[0]]}
            if method == 'getaddressinfo':
                self.assertNotEqual(params[0], 'Script abcd')
                return {'ismine': params[0] != 'external'}
            self.fail(method)

        with patch('wallet_ops.rpc', side_effect=reply):
            self.assertEqual(review_wallet_balances(object(), review),
                             {'fixture': {'current_sats': '124516685', 'projected_sats': '120309690'}})
        self.assertEqual(review, pinned)

    def test_missing_wallet_projection_is_separate_from_the_review(self):
        review = {'inputs': [{'wallets': ['fixture']}], 'outputs': []}
        with patch('wallet_ops.rpc', side_effect=TimeoutError):
            self.assertEqual(review_wallet_balances(object(), review), {})
        self.assertEqual(review['inputs'], [{'wallets': ['fixture']}])

    def test_inventory_identity_uses_fixed_challenge_signer_in_protected_mode(self):
        with tempfile.TemporaryDirectory() as fixture:
            root = Path(fixture)
            message = dict(protocol='wallaby-clients', version=1, role='desktop', challenge='a'*64,
                           hostname='Fixture laptop', mac=None, client_version=PACKAGE_VERSION)
            broker = Broker()
            with patch('protected_memory.inside', return_value=True), patch('desktop_broker.data_root', return_value=root):
                with patch('desktop_broker.call', side_effect=broker.dispatch) as channel:
                    desktop = installation_proof(message)
                    channel.assert_called_once_with('identity.client-proof', message)
                node = broker.dispatch('identity.client-proof', {**message, 'role': 'node'})
                self.assertEqual(node['public_key'], desktop['public_key'])
                self.assertEqual(desktop['message']['client_version'], PACKAGE_VERSION)
                with self.assertRaises(ValueError):
                    broker.dispatch('identity.client-proof', {**message, 'unrelated': 'clearly rejected'})

    def test_denial_survives_worker_restart_and_attempt_never_becomes_terminal(self):
        with tempfile.TemporaryDirectory() as fixture:
            root = Path(fixture)
            private = root/'persistent'
            private.mkdir(mode=0o700)
            storage = FileStore(private)
            a = {'kind': 'sign_psbt_partial', 'desktop_workflow': {}, 'wallet': 'unsigned fixture'}
            b = {**a, 'wallet': 'attempted fixture'}
            first = Store(root/'worker1', persistence=storage)
            with patch('vault_policy.validate_proposal', side_effect=lambda value: value):
                self.assertTrue(first.receive(a, terminal_capable=True))
                self.assertTrue(first.receive(b, terminal_capable=True))
                with first.edit() as saved:
                    saved['desktop_signing'][digest(b)] = 'attempted'
                    saved['pending'][digest(b)]['state'] = 'attempted'
                first.deny(digest(a))
                first.deny(digest(b))
                second = Store(root/'worker2', persistence=storage)
                self.assertFalse(second.receive(a, terminal_capable=True))
                self.assertTrue(second.receive(b, terminal_capable=True))
                second.deny(digest(b))
                saved = second.read()
            self.assertEqual(saved['desktop_signing'], {digest(a): 'declined', digest(b): 'attempted'})
            payloads = [item['payload'] for item in saved['outbox'].values()]
            self.assertTrue(payloads)
            self.assertTrue(all('terminal_unattempted' not in item for item in payloads))

    def test_withdrawal_is_durable_and_preserves_signed_history(self):
        with tempfile.TemporaryDirectory() as fixture:
            root=Path(fixture)
            private=root/'disk'
            private.mkdir(mode=0o700)
            persistent=FileStore(private)
            store=Store(root/'before',persistence=persistent)
            proposal={'kind':'sign_psbt_partial','desktop_workflow':{},'wallet':'fixture'}
            key=digest(proposal)
            result={'kind':'partial_sign_result','payload':{'request_hash':key,'status':'signed','psbt':'fixture'}}
            with patch('vault_policy.validate_proposal',side_effect=lambda value:value):
                store.receive(proposal,terminal_capable=True)
                with store.edit() as saved:
                    saved['completed'][key]={'proposal':proposal,'artifact_psbt':'fixture'}
                    saved['outbox'][digest(result)]=result
                store.withdraw_desktop(key)
                after=store.read()
                self.assertNotIn(key,after['pending'])
                self.assertEqual(after['outbox'],{})
                self.assertEqual(after['completed'][key]['artifact_psbt'],'fixture')
                new=Store(root/'restarted',persistence=persistent)
                self.assertFalse(new.receive(proposal,terminal_capable=True))
                self.assertEqual(persistent.read()['desktop_withdrawals'],{key:False})


if __name__ == '__main__':
    unittest.main()
