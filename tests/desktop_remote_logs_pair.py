"""Use installed Desktop signing, projection and Server HTTP with synthetic clients."""
import unittest
from unittest.mock import patch

from test_wallet_server48 import RemoteLogsHTTP as ServerFixture
from client_presence import Presence, installation_proof
from desktop_remote_logs import PATH, answer_requests, checked_export
from desktop_version import PACKAGE_VERSION
from node_health import classify

class RemotePair(ServerFixture):
    def test_installed_desktop_registration_and_download(self):
        roots=[self.root/'desktop-admin',self.root/'desktop-target']
        clients=[Presence('desktop',None,remote_logs=True) for _ in roots]
        def transport(token, path):
            return lambda body:self.call(token,path,body)
        presence_path='/api/client/v1/clients/presence'
        with patch('client_presence.socket.gethostname',return_value='same-fixture-name'):
            for client,root,token in zip(clients,roots,(self.alice,self.bob)):
                with patch('client_presence.installation_proof',side_effect=lambda msg:installation_proof(msg,root)):
                    client.touch(transport(token,presence_path))
                    self.assertTrue(client.registered)
        self.assertNotEqual(clients[0].device_id,clients[1].device_id)
        self.assertEqual(self.rows()[0]['client_version'],PACKAGE_VERSION)
        node_token,node_id=self.node()
        node=Presence('node',None)
        with patch('client_presence.installation_proof',side_effect=lambda msg:installation_proof(msg,roots[0])):
            node.touch(lambda body:self.call(node_token,'/agent/v1/client-presence',body,agent=True))
        self.registry.health.values[node_token]=classify({'chain':'main','blocks':8,'headers':8})
        merged,=self.rows()
        self.assertEqual((merged['id'],merged['node_id'],merged['kind'],merged['client_version']),
                         (clients[0].device_id,node_id,'node',PACKAGE_VERSION))
        self.assertEqual(self.call(node_token,'/agent/v1/disconnect',{},agent=True)[0],200)
        self.assertEqual(self.rows()[0]['client_version'],PACKAGE_VERSION)
        candidates=self.remote(self.alice,'targets')[1]['targets']
        self.assertEqual(candidates,[{'device_id':clients[1].device_id,'hostname':'same-fixture-name'}])
        self.assertEqual(self.remote(self.bob,'targets')[0],403)
        request=self.start(clients[1].device_id)
        event={'source':'transaction.trace','message':'operation=reconnect · outcome=restored · private=opaque-fixture'}
        with patch('desktop_remote_logs.DiagnosticLog') as log:
            log.return_value.records.return_value=[event]
            answer_requests(transport(self.bob,PATH))
        code,result=self.remote(self.alice,'result',request_id=request)
        self.assertEqual(code,200)
        self.assertTrue(checked_export(result['text']))
        self.assertIn('reconnect · restored',result['text'])
        self.assertNotIn('opaque-fixture',result['text'])
        self.assertEqual(self.remote(self.alice,'result',request_id=request)[0],409)
        self.assertEqual(self.remote(self.alice,'start',device_id=clients[1].device_id)[0],429)
        self.now+=61
        second=self.start(clients[1].device_id)
        self.now+=60
        self.assertEqual(self.remote(self.alice,'result',request_id=second)[0],409)

if __name__=='__main__':
    unittest.main(defaultTest='RemotePair.test_installed_desktop_registration_and_download')
