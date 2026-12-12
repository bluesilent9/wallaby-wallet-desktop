"""Exercise installed Desktop presence with an isolated installed Server 45.

Usage: desktop_clients_server45.py DESKTOP_ROOT SERVER_ROOT SERVER_TESTS
The final argument supplies the Server 45 disposable-account harness only.
"""
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

DESKTOP_SCRIPT = r'''
import http.client,json,sys,threading,time
from types import SimpleNamespace
from unittest.mock import patch
from client_presence import node_presence
from desktop_http import DesktopState
from desktop_version import PACKAGE_VERSION

params=json.load(sys.stdin)
original=http.client.HTTPConnection
def application_transport(host,port,**kwargs):
    assert (host,port)==('::1',38951)
    return original('127.0.0.1',params['desktop_port'],**kwargs)
def node_transport(port,timeout=5):
    assert port==params['agent_port']
    return original('127.0.0.1',port,timeout=timeout)
desktop=DesktopState(SimpleNamespace())
desktop.server_id=params['server_id']
desktop.scope=params['server_id']+'/'+params['user']
desktop.token=params['token']
desktop.user={'id':params['user']}
desktop.vault_login=(desktop.scope,desktop.token)
with patch('desktop_http.require_tunnel'),patch('desktop_http.http.client.HTTPConnection',application_transport):
    status,caps=desktop.remote('/api/client/v1/capabilities',token=desktop.token)
    assert status==200 and caps['clients_inventory_version']==1
    deadline=time.monotonic()+12
    while time.monotonic()<deadline:
        status,result=desktop.remote('/api/client/v1/clients',token=desktop.token)
        cards=[c for c in result['clients'] if c['kind']=='desktop']
        if cards:break
        time.sleep(.15)
    else:raise AssertionError('Desktop presence did not register')
    assert len(cards)==1 and cards[0]['client_version']==PACKAGE_VERSION
    assert cards[0]['node_id'] is None
    device=cards[0]['id']
    with patch('node_client.Connection',node_transport):
        stop=threading.Event()
        thread=threading.Thread(target=node_presence,args=(params['agent_port'],params['node_token'],
              stop,threading.Event(),'02:00:00:00:00:10'))
        thread.start();thread.join(9)
        stop.set();thread.join(5)
        assert not thread.is_alive()
    status,result=desktop.remote('/api/client/v1/clients',token=desktop.token)
    assert status==200
    card,=result['clients']
    assert card['id']==device and card['kind']=='node' and card['node_rpc_verified']
    assert card['node_id']==params['node_id'] and card['client_version']==PACKAGE_VERSION
    print(json.dumps({'version':card['client_version'],'agent':card['agent_version'],
                      'ordinary_desktop':True,'merged_node':True}))
'''


def main():
    desktop, server, server_tests = [str(Path(x).resolve()) for x in sys.argv[1:]]
    sys.path[:0] = [server, server_tests]
    from test_wallet_server45 import ClientsHTTP
    from node_health import classify

    class PairedPackages(ClientsHTTP):
        def test_desktop_package_presence(self):
            _, caps=self.call(self.alice,'/api/client/v1/capabilities')
            node_token,node_id=self.node()
            self.registry.health.values[node_token]=classify({'chain':'main','blocks':155,'headers':155})
            with tempfile.TemporaryDirectory() as storage:
                process=subprocess.run([sys.executable,'-c',DESKTOP_SCRIPT],text=True,check=True,
                    input=json.dumps({'desktop_port':self.server.server_port,'agent_port':self.agent.server_port,
                        'token':self.alice,'user':self.alice_id,'server_id':caps['server_id'],
                        'node_token':node_token,'node_id':node_id}),
                    env={**os.environ,'PYTHONPATH':str(Path(desktop)/'src'),'XDG_DATA_HOME':storage},timeout=30)
                self.assertEqual(process.returncode,0)
            self.assertEqual(self.call(node_token,'/agent/v1/disconnect',{},agent=True)[0],200)
            card,=self.rows()
            self.assertEqual(card['kind'],'desktop')
            self.assertFalse(card['node_rpc_verified'])
            self.assertEqual(self.rows(self.bob),[])

    suite=unittest.defaultTestLoader.loadTestsFromTestCase(PairedPackages)
    return not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful()


if __name__=='__main__':
    sys.exit(main())
