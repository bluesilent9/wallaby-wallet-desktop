"""Protected node review and separate send approval with safe RPC doubles."""
from copy import deepcopy
from contextlib import contextmanager
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from automatic_broadcast import Broadcasts
from desktop_transaction_preparation import string_digest
from desktop_transaction_review import ReviewError
from desktop_workflow_local import approve_binding, verify_change
from secure_worker import Workspace
import test_desktop_workflow as fixture
from test_desktop_workflow import A, B
from test_desktop_workflow_proofs import KEYS


class ProtectedWorkflow(unittest.TestCase):
    def setUp(self):
        setup=fixture.WorkflowTests()
        setup.setUp()
        setup.submit()
        snapshot=setup.remote
        self.fixture=setup
        self.binding={'version':2,'request_id':snapshot['request_id'],'intent_hash':snapshot['intent_hash'],
                      'transaction_hash':snapshot['transaction_hash'],'final_hash':None,'intent':setup.calls[0][1],
                      'resolved':snapshot['resolved'],'wallet_id':A}
        self.proposal={'kind':'sign_psbt_partial','chain':'main','wallet':'Fixture wallet A',
                       'psbt':snapshot['psbt'],'desktop_workflow':self.binding}
        self.local={'wallet':'Fixture wallet A','fee_sats':str(setup.proof.fee),'inputs':[
            {'wallets':['Fixture wallet A'] if i==0 else ['Fixture wallet B'],'txid':v.txid.hex(),
             'vout':v.vout,'sequence':v.sequence,'sats':str(u.value)}
            for i,(v,u) in enumerate(zip(setup.proof.tx.vin,setup.proof.spent))]}
        self.store=SimpleNamespace(read=lambda:{'completed':{},'pending':{}})
        self.ops=SimpleNamespace(core=Mock(),store=self.store)

    def fake_rpc(self,core,method,params=None,*args,**kwargs):
        if method=='getblockchaininfo':
            return {'chain':'main','blocks':1000,'headers':1000,'initialblockdownload':False}
        if method=='getwalletinfo':
            return {'private_keys_enabled':True,'scanning':False}
        idx=next(i for i,row in enumerate(self.local['inputs']) if row['txid']==params[0])
        spent=self.fixture.proof.spent[idx]
        return {'confirmations':20,'coinbase':False,'value':str(spent.value/100_000_000),
                'scriptPubKey':{'hex':spent.script_pubkey.data.hex()}}

    def test_signer_requires_live_prevouts_and_exact_local_wallet_scope(self):
        with patch('desktop_transaction_review.rpc',side_effect=self.fake_rpc),patch('desktop_workflow_local.rpc',side_effect=self.fake_rpc),patch('desktop_workflow_local.verify_group') as group:
            self.assertEqual(approve_binding(self.ops,self.proposal,self.local),self.binding['transaction_hash'])
            self.assertEqual(group.call_args.args[2:4],(A,[0]))
            wrong=deepcopy(self.local);wrong['inputs'][0]['wallets']=['Wrong wallet']
            with self.assertRaisesRegex(ReviewError,'control every assigned input'):
                approve_binding(self.ops,self.proposal,wrong)
            stale=deepcopy(self.local);stale['inputs'][1]['sats']='50'
            with self.assertRaisesRegex(ReviewError,'differs from local Bitcoin Core'):
                approve_binding(self.ops,self.proposal,stale)
        with patch('desktop_transaction_review.rpc',side_effect=ValueError('Disconnected Core')):
            with self.assertRaisesRegex(ValueError,'Disconnected Core'):
                approve_binding(self.ops,self.proposal,self.local)

    def test_locally_verified_future_reservation_does_not_require_cursor_equality(self):
        from vendor.embit.bip32 import HDKey
        from vendor.embit.descriptor import Descriptor
        from vendor.embit.networks import NETWORKS
        public=HDKey.from_seed(bytes(32)).to_public()
        descriptor='wpkh('+public.to_base58()+'/1/*)'
        desc=Descriptor.from_string(descriptor)
        script=desc.derive(3).script_pubkey()
        monitors={'Fixture wallet':[{'desc':descriptor,'internal':True,'active':True,'next_index':1,'range':[0,5]}]}
        derived=[desc.derive(index).script_pubkey().address(NETWORKS['main']) for index in range(1,6)]
        with patch('desktop_workflow_local.rpc',side_effect=[{'ismine':True,'ischange':True,'solvable':True,
                   'scriptPubKey':script.data.hex()},derived]):
            verify_change(self.ops.core,monitors,{'script':script.data.hex(),'sats':1000})

    def test_broadcaster_checks_all_groups_and_exact_final_witness(self):
        for index,key in ((0,KEYS[0]),(1,KEYS[1]),(1,KEYS[2])):
            self.fixture.sign_fixture(index,key)
        _,final=self.fixture.proof.inspect_signatures(self.fixture.encode())
        reference=string_digest(bytes.fromhex(final))
        binding={**self.binding,'wallet_id':None,'final_hash':reference}
        proposal={**self.proposal,'kind':'broadcast_transaction','wallet':None,
                  'psbt':self.fixture.encode(),'desktop_workflow':binding}
        with patch('desktop_transaction_review.rpc',side_effect=self.fake_rpc),patch('desktop_workflow_local.rpc',side_effect=self.fake_rpc),patch('desktop_workflow_local.verify_group') as group:
            self.assertEqual(approve_binding(self.ops,proposal,self.local),reference)
            self.assertEqual({call.args[2] for call in group.call_args_list},{A,B})
            with self.assertRaisesRegex(ReviewError,'final transaction or witness'):
                approve_binding(self.ops,{**proposal,'desktop_workflow':{**binding,'final_hash':'0'*64}},self.local)

    def raw_proposal(self):
        from desktop_automatic_send import KIND
        for index,key in ((0,KEYS[0]),(1,KEYS[1]),(1,KEYS[2])):
            self.fixture.sign_fixture(index,key)
        _,raw=self.fixture.proof.inspect_signatures(self.fixture.encode())
        return {'kind':KIND,'chain':'main','node_id':'7'*32,'request_id':'3'*64,
                'txid':self.fixture.proof.tx.txid().hex(),'raw_tx':raw,
                'desktop_workflow':{**self.binding,'wallet_id':None,
                                    'final_hash':string_digest(bytes.fromhex(raw))}}

    def test_raw_relay_verifies_real_signatures_and_policies(self):
        from desktop_automatic_send import validate, verify
        from vendor.embit.transaction import Transaction
        proposal=self.raw_proposal()
        self.assertIs(validate(proposal),proposal)
        with patch('desktop_transaction_review.rpc',side_effect=self.fake_rpc), patch(
                'desktop_automatic_send.rpc',side_effect=self.fake_rpc), patch(
                'desktop_automatic_send.verify_group') as group:
            verify(self.ops,proposal)
            self.assertEqual({call.args[2] for call in group.call_args_list},{A,B})
            tx=Transaction.parse(bytes.fromhex(proposal['raw_tx']))
            tx.vin[0].witness.items[0]=b'changed witness'
            raw=tx.serialize()
            self.assertEqual(tx.txid().hex(),proposal['txid'])
            forged={**proposal,'raw_tx':raw.hex(),
                    'desktop_workflow':{**proposal['desktop_workflow'],'final_hash':string_digest(raw)}}
            validate(forged)
            with self.assertRaises(ValueError):
                verify(self.ops,forged)

    def test_raw_relay_persists_fence_then_reconciles_exact_bytes_without_resending(self):
        import tempfile
        from pathlib import Path
        from approval_store import Store, digest
        from denial_storage import FileStore
        from desktop_automatic_send import fence_key
        proposal=self.raw_proposal()
        raw=proposal['raw_tx']
        key=digest(proposal)
        methods=[]
        observed=[None]
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            persistent=FileStore(path)
            store=Store(path/'protected',persistence=persistent)
            self.assertTrue(store.receive(proposal))
            broadcasts=Broadcasts(self.ops.core,store)

            def rpc(core,method,args,**kwargs):
                methods.append((method,args))
                if method=='testmempoolaccept':
                    return [{'allowed':True,'txid':proposal['txid']}]
                if method=='sendrawtransaction':
                    self.assertEqual(persistent.operation({'method':'read_broadcast_fences'})['fences'],{fence_key(proposal):key})
                    raise OSError('Synthetic reply lost.')
                if method=='getrawtransaction':
                    return observed[0]
                self.fail(f'Unexpected Core RPC {method}')

            with patch('automatic_broadcast.verify') as verify, patch('automatic_broadcast.rpc',side_effect=rpc):
                broadcasts.process_raw(key,'8'*32,lambda:True)
                self.assertEqual(methods,[])
                broadcasts.process_raw(key,proposal['node_id'],lambda:True)
                self.assertEqual(broadcasts.store.read()['pending'][key]['state'],'attempted')
                self.assertEqual(methods[:2],[('testmempoolaccept',[[raw]]),('sendrawtransaction',[raw])])
                verify.assert_called_once()
                # Simulate a new protected workspace with the durable fence.
                restarted=Store(path/'protected-restarted',persistence=persistent)
                self.assertTrue(restarted.receive(proposal))
                broadcasts=Broadcasts(self.ops.core,restarted)
                observed[0]=raw+'00'
                broadcasts.process_raw(key,proposal['node_id'],lambda:True)
                self.assertFalse(restarted.read()['outbox'])
                observed[0]=raw
                broadcasts.process_raw(key,proposal['node_id'],lambda:True)
                self.assertEqual(restarted.read()['completed'][key]['status'],'broadcast')
                self.assertEqual(sum(method=='sendrawtransaction' for method,_ in methods),1)

    def test_old_server_keeps_signing_capability_and_never_gets_raw_receipts(self):
        import tempfile
        from pathlib import Path
        from approval_store import Store
        from denial_storage import FileStore
        from agent_exchange import Exchange
        from node_client import HTTPFailure
        from desktop_automatic_send import CAPABILITY

        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            store=Store(path/'protected',persistence=FileStore(path))
            broadcaster=Broadcasts(self.ops.core,store)
            node=Exchange(1,'fixture-token',store)
            node.node_id='7'*32
            signed='d'*64
            raw='e'*64
            with store.edit() as saved:
                for ident,kind,proposal in ((signed,'partial_sign_result',self.proposal),
                                            (raw,'broadcast_result',self.raw_proposal())):
                    saved['outbox'][ident]={'kind':kind,'payload':{'request_hash':ident}}
                    saved['completed'][ident]={'kind':proposal['kind'],'proposal':proposal,'outbox_id':ident}
            attempts=[]
            def exchange(port,uri,body,token,**kwargs):
                self.assertEqual(uri,'/agent/v2/exchange')
                attempts.append(set(body['capabilities']))
                if CAPABILITY in body['capabilities']:
                    raise HTTPFailure(400,'capabilities')
                self.assertEqual([item['id'] for item in body['outbox']],[signed])
                return {'version':1,'accepted':[signed],'proposals':[]}
            with patch('agent_exchange.LOCAL_BROADCASTS',broadcaster), patch(
                    'agent_exchange.http_json',side_effect=exchange), patch(
                    'agent_exchange.local_ipv6',return_value=None), patch(
                    'mobile_verification.legacy_facts_available',return_value=False):
                node.once(previews=False)
            self.assertEqual(attempts[0]-attempts[1],{'desktop_workflow_withdraw_v1'})
            self.assertEqual(attempts[1]-attempts[2],{'desktop_terminal_decline_v1'})
            self.assertEqual(attempts[2]-attempts[3],{CAPABILITY})
            self.assertIn('desktop_workflow_sign_v2',attempts[3])
            self.assertEqual(set(store.read()['outbox']),{raw})

    def test_signing_uses_local_review_and_returns_one_proof_without_reference(self):
        from approval_store import digest
        from wallet_ops import WalletOps
        from test_desktop_preparation import candidate
        key=digest(self.proposal)
        self.local.update(fee_review={'requires_ack':True},tx_hash='unchanged')
        for index,row in enumerate(self.local['inputs']):
            row['address']=f'fixture-input-{index}'
        state={'pending':{key:{'proposal':deepcopy(self.proposal),'state':'pending'}},
               'completed':{},'outbox':{},'vaults':{},'approved_wallets':{}}

        @contextmanager
        def edit():
            yield state

        store=SimpleNamespace(read=lambda:deepcopy(state),edit=edit,persistence=None)
        ops=WalletOps(None,store)
        ops.prepared[key]={**deepcopy(self.proposal),'proposal_pin':key,'review':deepcopy(self.local),
                           'created':time.time(),'created_monotonic':time.monotonic()}
        self.fixture.sign_fixture(0,KEYS[0])
        signed=self.fixture.encode()
        signed_calls=[]
        enrich=[None]

        def rpc(core,method,args=None,wallet=None):
            if method=='gettxout':
                return {'confirmations':2}
            if method=='getwalletinfo':
                return {'private_keys_enabled':True}
            if method=='walletprocesspsbt':
                if not args['sign']:
                    return {'psbt':enrich[0]}
                signed_calls.append((args,wallet))
                return {'psbt':signed}
            raise AssertionError(method)

        with patch.object(ops,'review',return_value=self.local), patch.object(
             ops,'desktop_review',return_value=self.binding['transaction_hash']) as verify, patch(
             'wallet_ops.rpc',side_effect=rpc), patch('policy_refresh_backups.guard'), patch(
             'policy_refresh.verify_output_policies'), patch('transaction_requests.intents'), patch(
             'wallet_setup_signing.inventory',return_value={}), patch('wallet_setup_signing.matches',return_value=[]):
            with self.assertRaisesRegex(ValueError,'high total network fee'):
                ops.sign(key,'','partial')
            state['pending'][key]['proposal']['psbt']=candidate()[1]
            with self.assertRaisesRegex(ValueError,'changed after local review'):
                ops.sign(key,'','partial',True)
            state['pending'][key]['proposal']=deepcopy(self.proposal)
            state['approved_wallets']['monitor']={'signing_wallets':{'owner':'Fixture wallet A'},'monitor_wallet':'Fixture monitor'}
            enrich[0]=candidate()[1]
            with self.assertRaisesRegex(ValueError,'changed while preparing'):
                ops.sign(key,'','partial',True)
            self.assertEqual(signed_calls,[])
            enrich[0]=self.proposal['psbt']
            self.assertTrue(ops.sign(key,'','partial',True)['queued'])
            self.assertEqual(len(signed_calls),1)
            self.assertEqual(signed_calls[0][0]['sighashtype'],'ALL')
            self.assertEqual(signed_calls[0][1],'Fixture wallet A')
            self.assertGreaterEqual(verify.call_count,3)
            self.assertEqual(len(state['outbox']),1)
            with self.assertRaisesRegex(ValueError,'review period has expired'):
                ops.sign(key,'','partial',True)
            self.assertEqual(len(signed_calls),1)

    def test_separate_native_approval_uses_final_reference_and_no_auto_send(self):
        reference='a'*64
        proposal={'kind':'broadcast_transaction','desktop_workflow':{'final_hash':reference}}
        prepared={**proposal,'review':{'fee_review':{'requires_ack':False}},'wallet':None,'created':time.time()}
        store=SimpleNamespace(read=lambda:{'pending':{'id':{'proposal':proposal,'state':'pending'}}})
        core=Mock()
        worker=Broadcasts(core,store)
        worker.start()
        self.assertFalse(worker.active)
        core.call.assert_not_called()
        ops=SimpleNamespace(prepared={'id':prepared},core=core,sign=Mock(return_value={'txid':'b'*64}))
        workspace=SimpleNamespace(lock=threading.RLock(),configure=lambda env:None,environment={},
                                  recovery_state=lambda:{},store=store,archives=None,ops=ops)
        with patch('secure_worker.enforce'):
            with patch('secure_worker.secret_dialog',return_value='c'*64):
                with self.assertRaisesRegex(ValueError,'reference did not match'):
                    Workspace.dispatch(workspace,'wallet.sign',['id','broadcast',False],{})
                ops.sign.assert_not_called()
            with patch('secure_worker.secret_dialog',return_value=reference):
                self.assertEqual(Workspace.dispatch(workspace,'wallet.sign',['id','broadcast',False],{}),{'txid':'b'*64})
                ops.sign.assert_called_once_with('id','','broadcast',False,reference)


if __name__=='__main__':
    unittest.main()
