"""Isolated Client inventory signing and renewal tests."""
import base64
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from client_presence import NAMESPACE, Presence, installation_proof
from desktop_version import PACKAGE_VERSION


def challenge(role):
    return {'namespace':NAMESPACE,'message':{
        'protocol':'wallaby-clients','version':1,'role':role,'challenge':'c'*64}}


class DesktopClientPresence(unittest.TestCase):
    def test_dedicated_installation_key_and_real_signature(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)/'first'
            metadata={'hostname':'fixture','mac':None,'client_version':PACKAGE_VERSION}
            account=installation_proof({**challenge('desktop')['message'],**metadata},root)
            node=installation_proof({**challenge('node')['message'],**metadata},root)
            other=installation_proof({**challenge('node')['message'],**metadata},Path(work)/'second')
            self.assertEqual(account['public_key'],node['public_key'])
            self.assertNotEqual(node['public_key'],other['public_key'])
            self.assertEqual((root/'identity').stat().st_mode & 0o777,0o600)
            allow=root/'allow'
            allow.write_text('fixture '+node['public_key']+'\n')
            signature=root/'proof.sig'
            signature.write_bytes(base64.b64decode(node['signature']))
            check=['/usr/bin/ssh-keygen','-Y','verify','-f',str(allow),'-I','fixture',
                   '-n',NAMESPACE,'-s',str(signature)]
            message=json.dumps(node['message'],sort_keys=True,separators=(',',':')).encode()
            self.assertEqual(subprocess.run(check,input=message,capture_output=True).returncode,0)
            self.assertNotEqual(subprocess.run(check,input=message.replace(b'node',b'desktop'),
                                               capture_output=True).returncode,0)

    def test_renewal_on_expired_registration_and_current_version(self):
        presence=Presence('desktop','02:00:00:00:00:01')
        actions=[]
        def post(body):
            actions.append(body)
            if body['action']=='challenge':
                return 200,challenge('desktop')
            if body['action']=='heartbeat':
                return 409,{}
            return 200,{'device_id':'desktop-'+hashlib.sha256(b'fixture').hexdigest()}
        with patch('client_presence.installation_proof',side_effect=lambda value:value), \
             patch('client_presence.time.monotonic',return_value=10) as time:
            presence.touch(post)
            presence.touch(post)
            self.assertEqual([a['action'] for a in actions],['challenge','register'])
            self.assertTrue(presence.registered)
            self.assertEqual(actions[-1]['proof']['client_version'],PACKAGE_VERSION)
            time.return_value=25
            presence.touch(post)
        self.assertEqual([a['action'] for a in actions[2:]],['heartbeat','challenge','register'])

    def test_legacy_and_wrong_role_do_not_sign(self):
        with patch('client_presence.installation_proof') as sign:
            Presence('desktop',None).touch(lambda _: (404,{}))
            Presence('node',None).touch(lambda _: (200,challenge('desktop')))
        sign.assert_not_called()


if __name__=='__main__':
    unittest.main()
