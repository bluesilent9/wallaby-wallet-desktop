"""The former local and paired-device review routes refuse transactions."""
import json
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from mobile_verification import respond
from peer_actions import action


class TransactionMobileGate(unittest.TestCase):
    def test_transaction_operations_cannot_mint_mobile_verification(self):
        key='a'*64
        for kind in ('sign_psbt_partial','broadcast_transaction'):
            store=SimpleNamespace(read=lambda:{'pending':{key:{'proposal':{'kind':kind},'state':'pending'}}})
            workspace=SimpleNamespace(peers=SimpleNamespace(),store=store)
            channel=Mock()
            with self.subTest(kind=kind), patch('mobile_verification.sign') as signer:
                with self.assertRaisesRegex(ValueError,'unavailable for transaction approval'):
                    action(workspace,'review',{'id':key})
                with self.assertRaisesRegex(ValueError,'unavailable for transaction approval'):
                    respond(workspace,channel,{'payload_type':'verification_request','operation_hash':key,
                                               'body':{'request_digest':key}})
                signer.assert_not_called()
                channel.send.assert_not_called()

    def test_authenticated_former_transaction_http_route_is_refused(self):
        from app import Handler
        from loopback import Connection, IPv6HTTPServer
        key='a'*64
        workspace=SimpleNamespace(peers=SimpleNamespace(),store=SimpleNamespace(read=lambda:{
            'pending':{key:{'proposal':{'kind':'sign_psbt_partial'},'state':'pending'}}}))
        with IPv6HTTPServer(('::1',0),Handler) as server:
            server.token='fixture-only-token'
            server.preview=False
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            try:
                with patch('protected_memory.inside',return_value=True), patch(
                        'secure_bridge.call',side_effect=lambda method,name,data,**kw:action(workspace,name,data)):
                    connection=Connection(server.server_port,timeout=5)
                    try:
                        connection.request('POST','/api/peers/review',json.dumps({'id':key}),{
                            'Content-Type':'application/json','Authorization':'Bearer '+server.token})
                        reply=connection.getresponse()
                        self.assertEqual(reply.status,400)
                        self.assertIn('unavailable for transaction approval',json.loads(reply.read())['error'])
                    finally:
                        connection.close()
            finally:
                server.shutdown()
                worker.join(2)

    def test_wallet_review_and_facts_routes_remain_available(self):
        key='a'*64
        store=SimpleNamespace(read=lambda:{'pending':{key:{'proposal':{'kind':'archive_wallet'},'state':'pending'}}})
        workspace=SimpleNamespace(peers=SimpleNamespace(),store=store)
        route={'ssh_host_public_key':None,'ssh_host_fingerprint':None,'ipv6':None,'hostname':'fixture'}
        with patch('mobile_verification.sign',side_effect=[{'public_key':'fixture-key'},{'message':{'kind':'operation_review'}}]), \
             patch('mobile_verification.facts',return_value={'message':route}), \
             patch('mobile_verification.fingerprint',return_value='fixture-key'), \
             patch('mobile_verification.qr',return_value='synthetic QR'):
            self.assertEqual(action(workspace,'review',{'id':key})['envelope']['message']['kind'],'operation_review')
            self.assertEqual(action(workspace,'facts',{})['envelope']['message'],route)


if __name__=='__main__':
    unittest.main()
