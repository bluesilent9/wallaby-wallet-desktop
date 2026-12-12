"""Private estimation with the authenticated account snapshot contract."""
import copy
import tempfile
import time
from pathlib import Path
import unittest
from unittest.mock import patch

from desktop_transaction_preview import PREVIEW_PATH, checked_snapshot, plan
from fixture_desktop_draft_server import DraftFixture, preview_snapshot
from fixture_template_vault_server import Opaque
from test_desktop_vault import Device, INITIAL, ROOT
from test_desktop_workflow import A, B, SERVER
import test_desktop_workflow as workflow_fixture
from test_desktop_workflow_proofs import DEST
from desktop_workflow_proofs import display

TARGET = 'fixture-local-receiver'
ADDR = display(DEST.data.hex(), 0)['address']


def edge(source=A, to=TARGET, sats=0, rate='0', maximum=False):
    return {'from':source,'to':to,'amount_sats':str(sats),'fee_rate':rate,'max':maximum}


def draft(*rows):
    return {'edges':list(rows),'receivers':{TARGET:ADDR}}


class PreviewPlanner(unittest.TestCase):
    def setUp(self):
        self.state,_,self.wallets=checked_snapshot(preview_snapshot(),SERVER)

    def calculate(self,*rows):
        return plan(list(rows),{TARGET:ADDR},self.wallets)

    def test_fixed_multi_input_change_fee_and_manual_adjustment(self):
        first=self.calculate(edge(sats=143_000),edge(to='network-fee',rate='2.5'))
        self.assertEqual((first['state'],first['input_count'],first['vbytes'],first['fee_sats']),
                         ('ready',2,209,523))
        self.assertEqual(first['available'][A],172_000)
        self.assertEqual(first['locked'][A],1_000)
        self.assertEqual(first['changes'],{A:10_477})
        changed=self.calculate(edge(sats=152_000),edge(to='network-fee',rate='10'))
        self.assertEqual((changed['input_count'],changed['fee_sats'],changed['changes'][A]),(3,2780,17_220))
        insufficient=self.calculate(edge(sats=172_000),edge(to='network-fee',rate='2.5'))
        self.assertEqual(insufficient['state'],'insufficient')
        self.assertGreater(insufficient['shortfall_sats'],0)

    def test_maximum_and_multi_wallet_fee_shares(self):
        total=self.calculate(edge(sats=143_000),edge(to='network-fee',rate='2.5'),
                             edge(source=B,maximum=True),edge(source=B,to='network-fee',rate='1'))
        self.assertEqual((total['input_count'],total['vbytes'],total['fee_sats']),(4,346,1211))
        self.assertEqual(total['changes'],{A:10_135})
        self.assertEqual(total['maximums'],{B:51_654})
        self.assertEqual(self.calculate(edge(maximum=True))['state'],'fee_needed')
        self.assertEqual(self.calculate(edge(sats=2000))['state'],'fee_needed')

    def test_duplicate_inputs_dust_and_unavailable(self):
        self.wallets[B]['coins']=[*self.wallets[A]['coins']]
        with self.assertRaisesRegex(ValueError,'Overlapping'):
            self.calculate(edge(sats=1000),edge(source=B,sats=1000))
        self.wallets[A]['change_script_size']=None
        self.assertEqual(self.calculate(edge(sats=1000))['state'],'change_unavailable')
        self.wallets[A]['coins']=self.wallets[A]['coins'][:1]
        self.wallets[A]['change_script_size']=22
        self.assertEqual(self.calculate(edge(sats=89_600),edge(to='network-fee',rate='1'))['state'],'dust_change')
        self.assertEqual(self.calculate(edge(sats=200),edge(to='network-fee',rate='1'))['state'],'payment_dust')

    def test_malformed_freshness_and_inconsistent_totals_fail_closed(self):
        edge_of_expiry=preview_snapshot()
        edge_of_expiry['age_seconds']=59
        self.assertEqual(checked_snapshot(edge_of_expiry,SERVER),('stale',0,{}))
        for modify in (lambda row:row.update(age_seconds=60),
                       lambda row:row.update(server_id='0'*64),
                       lambda row:row['wallets'][0].update(available_sats=0),
                       lambda row:row['wallets'][0]['coins'][0].update(weight=True),
                       lambda row:row['wallets'][0]['coins'].reverse()):
            value=preview_snapshot()
            modify(value)
            with self.assertRaises(ValueError):
                checked_snapshot(value,SERVER)


class PreviewPrivacy(unittest.TestCase):
    def setUp(self):
        directory=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.opaque=Opaque(directory,ROOT/'wallet')
        self.addCleanup(self.opaque.close)
        self.fixture=DraftFixture(self.opaque,INITIAL)
        self.addCleanup(self.fixture.close)
        self.fixture.workflow_fixture=workflow_fixture.WorkflowTests()
        self.fixture.workflow_fixture.setUp()
        self.enterContext(patch('desktop_http.DASHBOARD_PORT',self.fixture.server.server_port))
        self.enterContext(patch('desktop_http.require_tunnel'))
        self.client=Device(self)
        self.client.login(INITIAL)
        self.client.get('/wallet-api/family')
        self.client.get('/wallet-api/client/v1/capabilities')

    def test_estimate_uses_fresh_read_only_snapshot_and_never_sends_draft(self):
        refresh='/desktop/api/transaction-preview.refresh'
        calculate='/desktop/api/transaction-preview.calculate'
        self.assertEqual(self.client.request(refresh,token=False)[0],400)
        self.assertEqual(self.client.get(refresh),{'state':'ready'})
        # No local Core is connected and the generic proxy cannot select or mutate this namespace.
        self.assertFalse(self.client.state.core_connected)
        for path in (PREVIEW_PATH, PREVIEW_PATH+'?wallet=selected'):
            self.assertEqual(self.client.request('/wallet-api'+path)[0],404)
        for sats in (143_000,172_000):
            result=self.client.get(calculate,draft(edge(sats=sats),edge(to='network-fee',rate='2.5')))
            self.assertEqual(result['state'],'ready' if sats==143_000 else 'insufficient')
        self.assertEqual([(path,body) for path,body in self.fixture.wire if path==PREVIEW_PATH],[(PREVIEW_PATH,b'')])
        self.assertFalse(any(path.startswith(('/api/builder','/api/transaction','/api/client/v2/transaction'))
                             for path,_ in self.fixture.wire))
        self.assertFalse(any(b'143000' in body or ADDR.encode() in body or TARGET.encode() in body
                             for _,body in self.fixture.wire))
        before=self.client.state.preview_snapshot
        self.client.state.preview_snapshot=(before[0],time.monotonic()-4,before[2],time.monotonic()-1,before[4])
        self.fixture.preview_data['wallets'][0]['coins'][0]['sats']+=10_000
        self.fixture.preview_data['wallets'][0]['available_sats']+=10_000
        self.assertEqual(self.client.get(calculate,draft(edge(sats=143_000))),{'state':'stale'})
        self.assertEqual(self.client.get(refresh),{'state':'ready'})
        updated=self.client.get(calculate,draft(edge(sats=143_000)))
        self.assertEqual(updated['available'][A],182_000)
        self.fixture.preview_supported=False
        self.client.get('/wallet-api/client/v1/capabilities')
        self.assertEqual(self.client.get(refresh),{'state':'unsupported'})
        self.assertEqual(self.client.get(calculate,draft(edge(sats=143_000))),{'state':'unsupported'})
        self.assertEqual(len([path for path,_ in self.fixture.wire if path==PREVIEW_PATH]),2)


if __name__=='__main__':
    unittest.main()
