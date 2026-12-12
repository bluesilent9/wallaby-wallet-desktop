"""Remote diagnostics export allows only structured app operations and outcomes."""
import unittest
from unittest.mock import patch

from desktop_remote_logs import answer_requests, checked_export, projected_events


class RemoteLogs(unittest.TestCase):
    def test_projection_drops_all_details_and_unknown_events(self):
        def trace(message):
            return {'source':'transaction.trace','message':message}
        rows=[
            trace('operation=reconnect · outcome=restored · wallet=fixture-private'),
            trace('operation=send · outcome=confirmed · txid=fixture-secret'),
            trace('operation=cancel-group · outcome=confirmed'),
            trace('operation=poll · outcome=unknown'),
            {'source':'local-service','message':'operation=send · outcome=confirmed'},
        ]
        with patch('desktop_remote_logs.DiagnosticLog') as log:
            log.return_value.records.return_value=rows
            self.assertEqual(projected_events(),[
                {'operation':'reconnect','outcome':'restored'},
                {'operation':'send','outcome':'confirmed'}])

    def test_polls_and_submits_only_valid_delivered_requests_once(self):
        ident='a'*32
        calls=[]
        def post(body):
            calls.append(body)
            if body['action']=='poll':
                return 200,{'requests':[
                    {'request_id':ident,'expires_in_seconds':30},
                    {'request_id':ident,'expires_in_seconds':29},
                    {'request_id':'b'*32,'expires_in_seconds':0},
                    {'request_id':'injected-local-path','expires_in_seconds':10}]}
            return 200,{'status':'accepted'}
        with patch('desktop_remote_logs.projected_events',return_value=[]) as events:
            answer_requests(post)
            events.assert_called_once()
        self.assertEqual(calls,[{'action':'poll'},{'action':'submit','request_id':ident,'events':[]}])

    def test_receipt_requires_exact_server_projection(self):
        header='Wallaby Wallet Desktop · remote diagnostic events\n'
        self.assertTrue(checked_export(header+'send · confirmed\n'))
        self.assertFalse(checked_export(header+'send · confirmed · fixture-key\n'))
        self.assertFalse(checked_export(header+'send · confirmed\n'*257))
