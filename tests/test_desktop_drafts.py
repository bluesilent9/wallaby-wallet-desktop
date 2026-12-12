"""Build 22 leaves historic Desktop checkpoints and the browser workspace intact."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from desktop_broker import Broker
from desktop_drafts import PATH, seal_draft
from desktop_vault import decode
from fixture_desktop_draft_server import DraftFixture, PLAN_NAME, TEMPLATE_DIAGRAM, WEB
from fixture_template_vault_server import Opaque, SERVER, USER
from test_desktop_vault import INITIAL, ROOT, Device


LOCAL='/desktop/api/transaction-draft'
SCOPE=SERVER+'/'+USER


class DesktopDrafts(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.opaque=Opaque(self.root,ROOT/'wallet')
        self.addCleanup(self.opaque.close)
        self.fixture=DraftFixture(self.opaque,INITIAL)
        self.addCleanup(self.fixture.close)
        self.enterContext(patch('desktop_http.DASHBOARD_PORT',self.fixture.server.server_port))
        self.enterContext(patch('desktop_http.require_tunnel'))
        self.enterContext(patch('desktop_broker.data_root',return_value=self.root/'device'))
        self.broker=Broker()
        self.enterContext(patch('desktop_http.broker',side_effect=self.broker.dispatch))

    def test_retired_routes_preserve_old_local_and_server_checkpoints(self):
        desktop=Device(self)
        desktop.login(INITIAL)
        template=desktop.save(name=PLAN_NAME,diagram=TEMPLATE_DIAGRAM)
        draft={'draftId':'historical-desktop-fixture',**template['diagram'],
               'template':{key:template[key] for key in ('id','name','revision')}}
        self.fixture.drafts[USER]={'revision':1,'draft':seal_draft(
            SCOPE,'server',1,draft,desktop.state.vault.draft_master())}
        saved=copy.deepcopy(self.fixture.drafts)
        key=decode(self.broker.dispatch('draft.key',{'scope':SCOPE,'create':True})['key'],32,32)
        self.broker.dispatch('draft.write',{'scope':SCOPE,'expected_revision':0,
                                            'draft':seal_draft(SCOPE,'device',1,draft,key)})
        record=next(self.root.rglob('transaction-draft-v1.json'))
        local=record.read_bytes()
        desktop=Device(self)
        desktop.login(INITIAL)
        for supported in (True,False):
            self.fixture.draft_supported=supported
            for route in (LOCAL,'/wallet-api/client/v1/transaction-draft'):
                self.assertEqual(desktop.request(route)[0],404)
                self.assertEqual(desktop.request(route,{'draft':None})[0],404)
        self.assertEqual(self.fixture.drafts,saved)
        self.assertEqual(record.read_bytes(),local)
        self.assertEqual(self.fixture.web,WEB)
        self.assertIn(template['id'],[row['id'] for row in desktop.listing()])
        self.assertFalse(any(path==PATH for path,_ in self.fixture.wire))

    def test_desktop_cannot_use_legacy_browser_workspace_or_builder_as_fallback(self):
        desktop=Device(self)
        desktop.login(INITIAL)
        family=desktop.get('/wallet-api/family')
        self.assertNotIn('transaction',family['builders'])
        self.assertNotIn('active_transaction',family)
        legacy_routes=['/wallet-api/builders/transaction','/wallet-api/builders/transaction/export',
                       '/wallet-api/builders/transaction/save','/wallet-api/builders/transaction/cancel',
                       '/wallet-api/builder','/wallet-api/builder/estimate','/wallet-api/builder/preview',
                       '/wallet-api/builder/spendability','/wallet-api/builder/aud-amount',
                       '/wallet-api/builder/new-address','/wallet-api/builder/agent-lease',
                       '/wallet-api/builder/prepare','/wallet-api/transaction/sign']
        for path in legacy_routes:
            self.assertEqual(desktop.request(path)[0],409,path)
            self.assertEqual(desktop.request(path,{})[0],409,path)
        self.assertEqual(self.fixture.web,WEB)
        self.assertFalse(any(path.startswith(('/api/builder','/api/transaction/')) for path,_ in self.fixture.wire))


if __name__=='__main__':
    unittest.main()
