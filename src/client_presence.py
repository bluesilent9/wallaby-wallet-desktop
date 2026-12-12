"""Installation identity and presence for the read-only Clients inventory."""

import base64
import fcntl
import json
import os
import re
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from desktop_version import PACKAGE_VERSION

LIST_PATH = '/api/client/v1/clients'
DESKTOP_PATH = LIST_PATH + '/presence'
NODE_PATH = '/agent/v1/client-presence'
NAMESPACE = 'wallaby-wallet-clients-v1'
GUEST_NAMESPACE = 'wallaby-wallet-device-guest-v1'
SSH_KEYGEN = '/usr/bin/ssh-keygen'


def installation_proof(message, root=None):
    """Sign the fixed inventory challenge with the dedicated installation key."""
    guest = isinstance(message, dict) and message.get('protocol') == 'wallaby-device-guest'
    namespace = GUEST_NAMESPACE if guest else NAMESPACE
    if guest:
        if (set(message) != {'protocol', 'version', 'device_id', 'challenge'}
                or type(message['version']) is not int or message['version'] != 1
                or not isinstance(message['device_id'], str)
                or not re.fullmatch(r'desktop-[a-f0-9]{64}', message['device_id'])
                or not isinstance(message['challenge'], str)
                or not re.fullmatch(r'[a-f0-9]{64}', message['challenge'])):
            raise ValueError('Invalid guest device challenge.')
    else:
        fields = {'protocol', 'version', 'role', 'challenge', 'hostname', 'mac', 'client_version'}
        if (not isinstance(message, dict) or set(message) not in (fields, fields | {'remote_logs_version'})
                or message['protocol'] != 'wallaby-clients' or type(message['version']) is not int
                or message['version'] != 1 or message['role'] not in ('desktop', 'node')
                or not isinstance(message['challenge'], str) or not re.fullmatch('[0-9a-f]{64}', message['challenge'])
                or not isinstance(message['hostname'], str) or not 1 <= len(message['hostname']) <= 253
                or any(ord(c) < 32 or ord(c) == 127 for c in message['hostname'])
                or message['mac'] is not None and (not isinstance(message['mac'], str)
                    or not re.fullmatch(r'[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}', message['mac']))
                or message['client_version'] != PACKAGE_VERSION
                or 'remote_logs_version' in message and (type(message['remote_logs_version']) is not int
                    or message['remote_logs_version'] != 1)):
            raise ValueError('Invalid installation presence challenge.')
    if root is None:
        from protected_memory import inside
        from desktop_broker import call, data_root
        if inside():
            return call('identity.client-proof', message)
        root = data_root() / 'client-inventory'
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = root / 'identity'
    with (root / 'key.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not key.exists():
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                generated = Path(tmp) / 'identity'
                subprocess.run([SSH_KEYGEN, '-q', '-t', 'ed25519', '-N', '', '-C', '', '-f', str(generated)],
                               check=True, capture_output=True, timeout=5)
                os.replace(generated, key)
    public = subprocess.run([SSH_KEYGEN, '-y', '-f', str(key)], check=True,
                            capture_output=True, timeout=5).stdout.decode('ascii').strip()
    payload = json.dumps(message, sort_keys=True, ensure_ascii=True, separators=(',', ':')).encode('ascii')
    signature = subprocess.run([SSH_KEYGEN, '-Y', 'sign', '-f', str(key), '-n', namespace],
                               input=payload, check=True, capture_output=True, timeout=5).stdout
    return {'message':message,'public_key':' '.join(public.split()[:2]),
            'signature':base64.b64encode(signature).decode('ascii')}


class Presence:
    """A serial presence loop scoped to one authenticated server connection."""

    def __init__(self, role, mac, remote_logs=False):
        self.role = role
        self.mac = mac
        self.registered = False
        self.device_id = None
        self.remote_logs = remote_logs
        self.next_report = 0
        self.next_check = 0

    def touch(self, post):
        """Register when needed. The caller serializes calls and checks its session."""
        if time.monotonic() < self.next_check:
            return
        self.next_check = time.monotonic() + 15
        if self.registered:
            status, reply = post({'action':'heartbeat'})
            if status == 200:
                return
            self.registered = False
            self.device_id = None
            if status != 409:
                return
        status, reply = post({'action':'challenge'})
        if status != 200 or not isinstance(reply,dict) or reply.get('namespace') != NAMESPACE:
            return
        message = reply.get('message')
        if (not isinstance(message,dict) or set(message) != {'protocol','version','role','challenge'}
                or message['protocol'] != 'wallaby-clients' or type(message['version']) is not int
                or message['version'] != 1 or message['role'] != self.role
                or not re.fullmatch('[0-9a-f]{64}',str(message['challenge']))):
            return
        hostname = socket.gethostname().split('.')[0]
        message = {**message,'hostname':hostname,'mac':self.mac,'client_version':PACKAGE_VERSION}
        if self.remote_logs:
            message['remote_logs_version'] = 1
        proof = installation_proof(message)
        status, reply = post({'action':'register','proof':proof})
        self.registered = (status == 200 and isinstance(reply,dict)
                           and re.fullmatch('desktop-[0-9a-f]{64}',str(reply.get('device_id'))) is not None)
        self.device_id = reply['device_id'] if self.registered else None
        if self.registered:
            self.next_check = time.monotonic() + 15


def node_presence(port, token, stop, failed, mac, first_attempt=None):
    from node_client import HTTPFailure, http_json
    from desktop_remote_logs import answer_requests

    presence = None
    endpoint='/agent/v1/remote-logs'
    def post(path, body):
        if stop.is_set() or failed.is_set():
            return 403,{}
        try:
            return 200,http_json(port,path,body,token,timeout=4,response_limit=16384)
        except HTTPFailure as error:
            return error.status,{}

    supported=False
    next_health=0
    while not stop.is_set() and not failed.is_set():
        try:
            if time.monotonic()>=next_health:
                next_health=time.monotonic()+30
                code,health=post('/agent/v1/health',None)
                supported=(code==200 and isinstance(health,dict)
                           and type(health.get('remote_client_logs_node_version')) is int
                           and health['remote_client_logs_node_version']==1
                           and health.get('remote_client_logs_policy')=='authenticated_peers')
            if presence is None or presence.remote_logs!=supported:
                presence=Presence('node',mac,remote_logs=supported)
            if not presence.registered:
                presence.touch(lambda body:post(NODE_PATH,body))
            if supported and presence.registered:
                def diagnostic(body):
                    code,reply=post(endpoint,body)
                    if code in (403,409) and body['action']=='poll':
                        presence.registered=False
                    return code,reply
                answer_requests(diagnostic)
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
            pass
        finally:
            if first_attempt is not None:
                first_attempt.set()
                first_attempt=None
        if stop.wait(4):
            return
