"""Wallet Server v2 contract fixture with independently verified progress."""
from copy import deepcopy
from decimal import Decimal
import unittest

from desktop_transaction_preparation import canonical, string_digest
from desktop_transaction_review import ReviewError
from desktop_workflow import PATH, WorkflowSession
from desktop_workflow_intent import vsize
from desktop_workflow_proofs import FundingProof, display
from test_desktop_workflow_proofs import DEST, KEYS, pair_fixture

SERVER='a'*64
A,B=['["descriptor","'+value*64+'"]' for value in 'bc']
OWNERS={A:'1'*32,B:'2'*32}
ROUTES=[{'node_id':kind*32,'signer_id':kind*64,'hostname':'Fixture node '+kind} for kind in '456']
BROADCAST={'node_id':'7'*32,'hostname':'Fixture broadcaster'}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.doc,self.encode,self.sign_fixture=pair_fixture()
        self.proof=FundingProof(self.encode())
        self.calls=[]
        self.remote=None
        self.session=WorkflowSession(SERVER,self.call,OWNERS.__getitem__,auto_send=lambda:True)
        self.address=display(DEST.data.hex(),0)['address']
        self.size=vsize(self.proof)
        self.review={'payments':[{'wallet_id':A,'target':'fixture-exchange','address':self.address,'sats':143_000},
                                 {'wallet_id':B,'target':'fixture-exchange','address':self.address,'sats':None}],
                     'fees':[{'wallet_id':A,'rate':str(round(Decimal('999.9')/self.size,8))}],
                     'max_fee_sats':1000}

    def call(self,path,body):
        self.calls.append((path,deepcopy(body)))
        if path.endswith('/automatic-broadcast-nodes'):
            return {'version':1,'nodes':deepcopy(self.remote['broadcast_nodes'])}
        if path==PATH and self.remote is None:
            intent=body
            edges=[dict(e,amount_sats=50_000) if e['max'] else e for e in intent['edges']]
            change=display(self.proof.tx.vout[1].script_pubkey.data.hex(),6000)
            self.remote={'version':2,'server_id':SERVER,'request_id':intent['request_id'],
                         'intent_hash':string_digest(canonical(intent)),
                         'transaction_hash':string_digest(self.proof.binary),'state':'prepared',
                         'psbt':self.encode(),'resolved':{'edges':edges,'input_wallets':[A,B],
                         'change':[{'wallet_id':A,**change}],'fee_sats':1000,
                         'wallet_fees_sats':{A:1000},'vbytes':self.size,'output_policies':[]},
                         'requirements':[self.requirement(A,0,0,1,[ROUTES[0]]),self.requirement(B,1,0,2,ROUTES[1:])],
                         'proofs':{},'signed_psbt':None,'signed_transaction':None,
                         'broadcast_nodes':[],'broadcast':None}
        elif path.endswith('/cancel'):
            self.remote['state']='cancelled'
        elif path.endswith('/sign'):
            req=next(r for r in self.remote['requirements'] if r['wallet_id']==body['wallet_id'])
            if not any(row['signer_id']==body['signer_id'] for row in req['requests']):
                req['requests'].append({'node_id':body['node_id'],'signer_id':body['signer_id'],'state':'pending'})
                req['signers']=[]
            self.remote['state']='signing'
        return deepcopy(self.remote)

    def requirement(self,wallet,index,received,required,routes):
        complete=received>=required
        return {'wallet_id':wallet,'owner_id':OWNERS[wallet],'complete':complete,'received':received,
                'required':required,'inputs':[{'input':index,'received':received,'required':required,'complete':complete}],
                'signers':routes,'requests':[]}

    def submit(self):
        self.ident=self.session.dispatch('review',self.review)['id']
        self.assertEqual(self.calls,[])
        return self.action('prepare',confirmed=True)

    def action(self,kind,**value):
        return self.session.dispatch(kind,{'id':self.ident,**value})

    def apply_proofs(self,state='signing'):
        data={str(i):{key.hex():sig.hex() for key,sig in mapping.items() if key[0]==2}
              for i,mapping in enumerate(self.doc['inputs'])}
        data={index:proof for index,proof in data.items() if proof}
        self.remote.update(proofs=data,state=state)
        for i,wallet in enumerate((A,B)):
            signatures=len(data.get(str(i),{}))
            routes=self.remote['requirements'][i]['requests']
            candidates=([ROUTES[0]] if i==0 else ROUTES[1:]) if signatures<i+1 else []
            candidates=[row for row in candidates if not any(sent['signer_id']==row['signer_id'] for sent in routes)]
            self.remote['requirements'][i]=self.requirement(wallet,i,signatures,i+1,candidates)
            self.remote['requirements'][i]['requests']=[
                {**route,'state':'complete' if index<signatures else 'pending'} for index,route in enumerate(routes)]
        if state=='signed':
            _,final=self.proof.inspect_signatures(self.encode())
            self.remote.update(signed_psbt=self.encode(),signed_transaction=final,broadcast_nodes=[BROADCAST])

    def test_no_node_multi_owner_partial_verified_green_then_explicit_send(self):
        proposal=self.submit()
        request=self.calls[0][1]
        self.assertEqual(set(request),{'request_id','network','max_fee_sats','edges'})
        self.assertFalse(any(req['complete'] for req in proposal['requirements']))
        self.assertFalse(proposal['can_send'])
        with self.assertRaises(ReviewError):
            self.action('send',node_id=BROADCAST['node_id'],confirmed=True)
        with self.assertRaises(ReviewError):
            self.action('sign',wallet_id=B,node_id=ROUTES[0]['node_id'],signer_id=ROUTES[0]['signer_id'],confirmed=True)
        self.action('sign',wallet_id=A,node_id=ROUTES[0]['node_id'],signer_id=ROUTES[0]['signer_id'],confirmed=True)
        self.assertEqual(set(self.calls[-1][1]),{'intent_hash','transaction_hash','wallet_id','node_id','signer_id'})
        self.action('sign',wallet_id=B,node_id=ROUTES[1]['node_id'],signer_id=ROUTES[1]['signer_id'],confirmed=True)
        self.sign_fixture(0,KEYS[0]);self.sign_fixture(1,KEYS[1])
        self.apply_proofs()
        progress=self.action('status')
        self.assertEqual([req['complete'] for req in progress['requirements']],[True,False])
        self.assertFalse(progress['can_send'])
        self.action('sign',wallet_id=B,node_id=ROUTES[2]['node_id'],signer_id=ROUTES[2]['signer_id'],confirmed=True)
        self.sign_fixture(1,KEYS[2]);self.apply_proofs('signed')
        result=self.action('status')
        self.assertTrue(result['can_send'])
        self.assertFalse(any(path.endswith(('/send','/send-automatic')) for path,_ in self.calls))
        with self.assertRaises(ReviewError):
            self.action('send',node_id=BROADCAST['node_id'],confirmed=False)
        self.session.auto_send=lambda:False
        self.assertFalse(self.action('status')['can_send'])
        with self.assertRaises(ReviewError):
            self.action('send',node_id=BROADCAST['node_id'],confirmed=True)
        self.session.auto_send=lambda:True
        self.action('send',node_id=BROADCAST['node_id'],confirmed=True)
        self.assertTrue(self.calls[-1][0].endswith('/send-automatic'))
        self.assertEqual(self.calls[-1][1]['final_hash'],string_digest(bytes.fromhex(self.remote['signed_transaction'])))
        self.assertFalse(self.action('status')['can_send'])
        with self.assertRaises(ReviewError):
            self.action('send',node_id=BROADCAST['node_id'],confirmed=True)
        self.remote.update(state='broadcast_pending',broadcast={**{'node_id':BROADCAST['node_id']},'state':'pending','txid':None},broadcast_nodes=[])
        self.assertEqual(self.action('status')['state'],'broadcast_pending')
        self.remote.update(state='broadcast',broadcast={'node_id':'f'*32,'state':'complete','txid':self.proof.tx.txid().hex()})
        with self.assertRaises(ReviewError):
            self.action('status')
        self.remote['broadcast']['node_id']=BROADCAST['node_id']
        self.assertEqual(self.action('status')['final_txid'],self.proof.tx.txid().hex())

    def test_lie_about_green_or_cross_workflow_is_rejected(self):
        self.submit()
        self.remote['requirements'][0].update(complete=True)
        with self.assertRaises(ReviewError):self.action('status')
        self.remote['requirements'][0].update(complete=False)
        original=self.remote['request_id']
        self.remote['request_id']='0'*32
        with self.assertRaises(ReviewError):self.action('status')
        self.remote['request_id']=original
        self.action('sign',wallet_id=A,node_id=ROUTES[0]['node_id'],signer_id=ROUTES[0]['signer_id'],confirmed=True)
        self.sign_fixture(0,KEYS[0]);self.apply_proofs()
        self.action('status')
        self.remote['proofs']={}
        with self.assertRaises(ReviewError):self.action('status')

    def test_receiving_identifier_and_maximum_limit_are_pinned(self):
        self.submit()
        self.remote['resolved']['edges'][0]['to']='other-exchange'
        with self.assertRaises(ReviewError):self.action('status')
        self.remote['resolved']['edges'][0]['to']='fixture-exchange'
        self.remote['resolved']['edges'][1]['amount_sats']-=1
        with self.assertRaises(ReviewError):self.action('status')


if __name__=='__main__':
    unittest.main()
