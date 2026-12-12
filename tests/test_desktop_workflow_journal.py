"""Encrypted local workflow continuation and comparable state after restart."""
import copy
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from desktop_broker import Broker
from desktop_transaction_review import ReviewError
from desktop_workflow import DELETE_PENDING, PATH, WorkflowConflict, WorkflowMissing, WorkflowSession, WorkflowUnconfirmed, conflict_response
from desktop_workflow_journal import WorkflowJournal
import test_desktop_workflow as fixture


class WorkflowJournalTests(unittest.TestCase):
    def setUp(self):
        directory=self.enterContext(tempfile.TemporaryDirectory())
        self.root=Path(directory)
        self.enterContext(patch.dict(os.environ,{'XDG_DATA_HOME':directory}))
        self.scope=fixture.SERVER+'/'+fixture.OWNERS[fixture.A]
        self.broker=Broker()
        self.journal=WorkflowJournal(self.scope,self.broker.dispatch,lambda:None)
        self.model=fixture.WorkflowTests()
        self.model.setUp()
        self.model.session=self.restore()

    def restore(self):
        return WorkflowSession(fixture.SERVER,self.model.call,fixture.OWNERS.__getitem__,self.journal)

    def test_resume_has_only_status_and_retains_route_and_replay_checks(self):
        self.model.submit()
        self.model.action('sign',wallet_id=fixture.A,node_id=fixture.ROUTES[0]['node_id'],
                          signer_id=fixture.ROUTES[0]['signer_id'],confirmed=True)
        self.model.sign_fixture(0,fixture.KEYS[0]);self.model.apply_proofs()
        self.model.action('status')
        self.model.session=self.restore()
        before=len(self.model.calls)
        result=self.model.session.dispatch('resume',{'id':self.model.ident})
        self.assertTrue(result['requirements'][0]['complete'])
        self.assertEqual(self.model.calls[before:],[('/api/client/v2/transaction-workflow/'+self.model.ident,None)])
        record=next(self.root.rglob('transaction-workflow-v2.json')).read_text()
        self.assertNotIn(self.model.ident,record)
        self.assertNotIn('fixture-exchange',record)
        self.model.remote['resolved']['fee_sats']=999
        with self.assertRaises(ReviewError):
            self.restore().dispatch('resume',{'id':self.model.ident})

    def test_resume_skips_a_definitively_refused_replacement(self):
        self.model.submit()
        original=self.model.ident
        newer=self.model.session.dispatch('review',self.model.review)['id']
        self.assertNotEqual(newer,original)

        def reject(path,value):
            if path==PATH:
                raise conflict_response({'code':'inputs_reserved','error':'private diagnostic'},True)
            return self.model.call(path,value)

        self.model.session.request=reject
        with self.assertRaisesRegex(WorkflowConflict,'reserves a selected input'):
            self.model.session.dispatch('prepare',{'id':newer,'confirmed':True})
        before=len(self.model.calls)
        resumed=self.restore().dispatch('resume',{'id':self.model.ident})
        self.assertEqual(resumed['id'],original)
        self.assertEqual(self.model.calls[before:],[(PATH+'/'+original,None)])

    def test_unknown_and_malformed_server_codes_stay_unresolved(self):
        for result in ({'code':'unknown','error':'private diagnostic'},
                       {'code':[],'error':'private diagnostic'}):
            conflict=conflict_response(result,True)
            self.assertEqual(conflict.code,'conflict')
            self.assertFalse(conflict.prepare_refused)
            self.assertNotIn('private diagnostic',str(conflict))
        old=conflict_response({'error':'A selected input is already reserved by another Desktop transaction.'},True)
        self.assertEqual(old.code,'input_reserved')
        self.assertTrue(old.prepare_refused)

    def test_server53_refusals_are_prepare_only_and_allow_a_fresh_review(self):
        cues = {
            'funding_node_unavailable': 'synchronised Bitcoin node',
            'funding_policy_unavailable': 'run discovery',
            'funding_view_changed': 'Refresh the funding view',
            'funding_inputs_unavailable': 'confirmed and unspent',
            'funding_parent_unavailable': 'retains that wallet transaction',
            'funding_change_unavailable': 'Refresh the funding wallet',
            'funding_plan_invalid': 'reviewed fee and change limits',
            'review_destination_changed': 'Review the destination again',
            'review_ownership_required': 'Confirm ownership',
            'review_invalid': 'Reopen the payment diagram',
        }
        session = self.model.session
        for code, cue in cues.items():
            with self.subTest(code=code):
                rejected = session.dispatch('review', self.model.review)['id']
                response = {'code':code,'error':'private diagnostic'}
                self.assertFalse(conflict_response(response,False).prepare_refused)
                self.assertFalse(conflict_response({'error':code},True).prepare_refused)
                with patch.object(session,'request',side_effect=conflict_response(response,True)) as request:
                    with self.assertRaisesRegex(WorkflowConflict,cue) as raised:
                        session.dispatch('prepare',{'id':rejected,'confirmed':True})
                    self.assertEqual(raised.exception.code,code)
                    self.assertNotIn('private diagnostic',str(raised.exception))
                    self.assertEqual(session.dispatch('pending',{})['groups'],[])
                    with self.assertRaises(ReviewError):
                        session.dispatch('prepare',{'id':rejected,'confirmed':True})
                    request.assert_called_once()
        fresh = session.dispatch('review',self.model.review)['id']
        self.assertNotEqual(fresh,rejected)
        result = session.dispatch('prepare',{'id':fresh,'confirmed':True})
        self.assertEqual(result['state'],'prepared')
        self.assertFalse(result['can_send'])
        self.assertEqual([row['id'] for row in session.dispatch('pending',{})['groups']],[fresh])

    def test_unclassified_rejection_still_allows_read_only_reconciliation(self):
        ident=self.model.session.dispatch('review',self.model.review)['id']
        calls=[]

        def server(path,value):
            calls.append((path,value is None))
            if value is None:
                raise WorkflowMissing('Missing')
            raise conflict_response({'code':'unknown'},True)

        self.model.session.request=server
        with self.assertRaises(WorkflowConflict):
            self.model.session.dispatch('prepare',{'id':ident,'confirmed':True})
        restored=WorkflowSession(fixture.SERVER,server,fixture.OWNERS.__getitem__,self.journal)
        with self.assertRaisesRegex(WorkflowConflict,'no saved result'):
            restored.dispatch('resume',{'id':ident})
        with self.assertRaisesRegex(ReviewError,'rejected this preparation'):
            restored.dispatch('prepare',{'id':ident,'confirmed':True})
        self.assertEqual(calls,[(PATH,False),(PATH+'/'+ident,True)])

    def test_cancel_reply_lost_resume_the_original_without_another_mutation(self):
        self.model.submit()
        original=self.model.ident

        def lose_reply(path,value):
            result=self.model.call(path,value)
            if path.endswith('/cancel'):
                raise WorkflowUnconfirmed('Reply lost')
            return result

        self.model.session.request=lose_reply
        with self.assertRaisesRegex(WorkflowUnconfirmed,'Reply lost'):
            self.model.action('cancel',confirmed=True)
        restored=self.restore()
        self.assertIn('Cancellation is unconfirmed',restored.dispatch('pending',{})['groups'][0]['delete_reason'])
        self.assertEqual(restored.dispatch('resume',{'id':original})['state'],'cancelled')
        self.assertEqual(len([path for path,_ in self.model.calls if path.endswith('/cancel')]),1)

    def test_ambiguous_signing_disables_close_release_even_after_restart(self):
        self.model.submit()
        original=self.model.ident
        def lose_sign(path,value):
            if path.endswith('/sign'):
                raise WorkflowUnconfirmed('Reply lost')
            return self.model.call(path,value)
        self.model.session.request=lose_sign
        with self.assertRaises(WorkflowUnconfirmed):
            self.model.action('sign',confirmed=True,wallet_id=fixture.A,node_id=fixture.ROUTES[0]['node_id'],
                              signer_id=fixture.ROUTES[0]['signer_id'])
        self.assertEqual(self.model.session.close_unsigned(),'preserved')
        restored=self.restore()
        review=restored.dispatch('resume',{'id':original})
        self.assertTrue(review['was_routed'])
        self.assertFalse(review['can_cancel'])
        with self.assertRaisesRegex(ReviewError,'may have reached'):
            restored.dispatch('cancel',{'id':original,'confirmed':True})
        self.assertFalse(any(path.endswith('/cancel') for path,_ in self.model.calls))

    def test_close_during_prepare_uses_only_the_verified_optional_intent_endpoint(self):
        session=self.model.session
        offer_started=threading.Event()
        release=threading.Event()
        ident=session.dispatch('review',self.model.review)['id']

        def server(path,value):
            if path==PATH:
                offer_started.set()
                self.assertTrue(release.wait(3))
                return self.model.call(path,value)
            self.assertEqual(path,PATH+'/'+ident+'/cancel-unconfirmed')
            self.assertEqual(set(value),{'intent_hash'})
            return {'state':'cancelled','request_id':ident,**value}

        session.request=server
        prepare=threading.Thread(target=lambda:session.dispatch('prepare',{'id':ident,'confirmed':True}))
        prepare.start()
        try:
            self.assertTrue(offer_started.wait(3))
            self.assertEqual(session.close_unsigned(),'preserved')
            session.can_close_pending=lambda:True
            self.assertEqual(session.close_unsigned(),'cancelled')
        finally:
            release.set()
            prepare.join(4)
        self.assertFalse(prepare.is_alive())

    def test_terminal_decline_cancels_only_when_every_delivered_signer_is_resolved(self):
        self.model.submit()
        session=self.model.session
        ident=self.model.ident
        route=fixture.ROUTES[0]
        session.dispatch('sign',{'id':ident,'confirmed':True,'wallet_id':fixture.A,
                                 'node_id':route['node_id'],'signer_id':route['signer_id']})
        signing=[{'request_hash':'f'*64,'node_id':route['node_id'],'state':'denied','handed_off':True}]
        receipt=[]
        def server(path,value):
            if path==PATH+'/pending':
                return {'version':1,'server_id':fixture.SERVER,'workflows':[{
                    'request_id':ident,'state':'signing','expires_utc':'2099-01-01T00:00:00Z',
                    'signing':signing,'signing_incomplete':False,'broadcast':None,
                    'cancellation_requested':False,'cancel_safe':True}]}
            if path==PATH+'/cancel-group':
                self.assertEqual(value,{'confirmed':True,'request_ids':[ident]})
                receipt.append(value)
                return {'version':1,'cancelled':[ident]}
            return self.model.call(path,value)
        session.request=server
        session.has_index=lambda:True
        session.terminal_cancel=lambda:True
        signing.append({'request_hash':'e'*64,'node_id':route['node_id'],'state':'pending','handed_off':True})
        with self.assertRaises(ReviewError):
            session.dispatch('pending.cancel',{'id':ident,'confirmed':True})
        self.assertFalse(receipt)
        signing.pop()
        self.assertEqual(session.dispatch('pending.cancel',{'id':ident,'confirmed':True}),
                         {'id':ident,'state':'cancelled'})
        self.assertEqual(len(receipt),1)
        self.assertEqual(session.dispatch('pending',{})['groups'],[])

    def test_hard_delete_keeps_other_attempt_and_retries_exact_id(self):
        self.model.submit()
        session=self.model.session
        ident=self.model.ident
        route=fixture.ROUTES[0]
        session.dispatch('sign',{'id':ident,'confirmed':True,'wallet_id':fixture.A,
                                 'node_id':route['node_id'],'signer_id':route['signer_id']})
        second=session.dispatch('review',self.model.review,'Other fixture')['id']
        other=session.items[second]
        other.attempted=True
        session.persist(other)
        requests=[]
        def server(path,data):
            requests.append((path,data))
            if len(requests)==1:
                raise WorkflowUnconfirmed('Reply lost')
            if len(requests)==2:
                return {'version':True,'deleted':ident}
            return {'version':1,'deleted':ident}
        session.request=server
        session.hard_delete=lambda:True
        for _ in range(2):
            with self.assertRaises(WorkflowUnconfirmed):
                session.dispatch('pending.cancel',{'id':ident,'confirmed':True})
            self.assertIn(ident,self.journal.read()[1])
        response=session.dispatch('pending.cancel',{'id':ident,'confirmed':True})
        self.assertEqual(requests,[(DELETE_PENDING,{'request_id':ident})]*3)
        self.assertEqual((response['id'],response['state']),(ident,'deleted'))
        self.assertEqual([row['id'] for row in response['groups']],[second])
        self.assertEqual(set(self.journal.read()[1]),{second})
        self.assertNotIn(ident,session.items)
        with self.assertRaises(ReviewError):
            self.restore().dispatch('resume',{'id':ident})

    def test_hard_delete_of_unsubmitted_local_attempt_sends_nothing(self):
        session=self.model.session
        session.hard_delete=lambda:True
        ident=session.dispatch('review',self.model.review)['id']
        self.assertEqual(session.dispatch('pending.cancel',{'id':ident,'confirmed':True}),
                         {'id':ident,'state':'deleted','groups':[]})
        self.assertEqual(self.model.calls,[])

    def test_pending_numbers_reuse_only_a_confirmed_free_number(self):
        ledger={}

        def server(path,value):
            parts=path.removeprefix(PATH).strip('/').split('/')
            ident=value['request_id'] if path==PATH else parts[0]
            self.model.remote=ledger.get(ident)
            result=self.model.call(path,value)
            ledger[ident]=self.model.remote
            return result

        current=WorkflowSession(fixture.SERVER,server,fixture.OWNERS.__getitem__,self.journal)

        def review(label):
            row=current.dispatch('review',self.model.review,label)
            current.dispatch('prepare',{'id':row['id'],'confirmed':True})
            return row['id']

        one=review('Salary Template')
        two=review('Custom')
        self.assertEqual([(row['number'],row['label']) for row in current.dispatch('pending',{})['groups']],
                         [(1,'Salary Template'),(2,'Custom')])
        with self.assertRaisesRegex(ReviewError,'Confirm cancellation'):
            current.dispatch('pending.cancel',{'id':one,'confirmed':False})
        self.assertEqual(current.dispatch('pending.cancel',{'id':one,'confirmed':True})['state'],'cancelled')
        current=WorkflowSession(fixture.SERVER,server,fixture.OWNERS.__getitem__,self.journal)
        three=review('New Template')
        pending=current.dispatch('pending',{})['groups']
        self.assertEqual([(row['id'],row['number']) for row in pending],[(three,1),(two,2)])
        with self.assertRaisesRegex(ReviewError,'no longer available'):
            current.dispatch('pending.status',{'id':one})
        with self.assertRaisesRegex(ReviewError,'no longer available'):
            current.dispatch('pending.cancel',{'id':one,'confirmed':True})
        self.assertEqual(current.dispatch('pending',{})['groups'],pending)
        self.assertEqual(len([path for path,_ in self.model.calls if path.endswith('/cancel')]),1)
        encrypted=next(self.root.rglob('transaction-workflow-v2.json')).read_text()
        self.assertNotIn('Salary Template',encrypted)
        self.assertNotIn('New Template',encrypted)
        self.assertTrue(all('label' not in body for _,body in self.model.calls if body))

    def test_lost_first_reply_reuses_reviewed_prepare_only_on_confirmed_retry(self):
        ident=self.model.session.dispatch('review',self.model.review)['id']
        def missing(path,value):
            if value is None:raise WorkflowMissing('Missing')
            raise ValueError('Reply lost')
        self.model.session.request=missing
        with self.assertRaisesRegex(ValueError,'Reply lost'):
            self.model.session.dispatch('prepare',{'id':ident,'confirmed':True})
        reloaded=WorkflowSession(fixture.SERVER,missing,fixture.OWNERS.__getitem__,self.journal)
        row=reloaded.dispatch('resume',{'id':ident})
        self.assertEqual((row['id'],row['state']),(ident,'prepare_unconfirmed'))
        reloaded.request=self.model.call
        self.assertEqual(reloaded.dispatch('prepare',{'id':ident,'confirmed':True})['state'],'prepared')
        self.assertEqual(self.model.calls[-1][1]['request_id'],ident)


if __name__=='__main__':
    unittest.main()
