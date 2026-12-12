"""Correlation uses opaque derived references and a fixed diagnostic schema."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from activity_log import DiagnosticLog
from workflow_diagnostics import approval_trace, record, reference


class DiagnosticCorrelation(unittest.TestCase):
    def test_correlated_export_has_no_original_identifiers_or_payload(self):
        workflow='f'*32
        approval='a'*64
        secret='private-template bc1qsecret 7310092 avoid-this-message'
        proposal={'desktop_workflow':{'request_id':workflow,'psbt':secret},'address':secret}
        with tempfile.TemporaryDirectory() as temp:
            log=DiagnosticLog(Path(temp)/'diagnostics')
            with patch('activity_log.DiagnosticLog',return_value=log):
                record('prepare','acknowledged',workflow=workflow,http_status=200)
                approval_trace(proposal,approval,'first_review','requested')
                approval_trace(proposal,approval,'sign_delivery','acknowledged')
                record('status','unconfirmed',workflow=workflow,reason=secret,quiet=True)
                record('status','unconfirmed',workflow=workflow,reason=secret,quiet=True)
                record(secret,'unconfirmed',workflow=secret,reason=secret)
                record('send',secret,workflow=secret,reason=secret)
            exported=log.text()
        self.assertEqual(exported.count(reference('workflow',workflow)),4)
        self.assertEqual(exported.count(reference('approval',approval)),2)
        self.assertIn('UTC',exported)
        self.assertIn('reason=unspecified',exported)
        for value in (workflow,approval,secret,'bc1qsecret','7310092'):
            self.assertNotIn(value,exported)


if __name__=='__main__':
    unittest.main()
