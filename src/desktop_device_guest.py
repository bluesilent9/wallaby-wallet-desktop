"""Authenticate the installation for narrowly scoped signed-out Server reads."""
import json
import re
import subprocess
import threading
import time

from client_presence import GUEST_NAMESPACE, installation_proof

PATH = '/api/client/v1/device-guest'
MEMPOOL = PATH + '/mempool'
PUBLIC_MEMPOOL = '/api/client/v1/pinned-tunnel-mempool'
LOGS = PATH + '/logs'
ROUTES = (PATH, MEMPOOL, LOGS, PUBLIC_MEMPOOL)
DEVICE = re.compile(r'desktop-[a-f0-9]{64}')
HEX = re.compile(r'[a-f0-9]{64}')
TOKEN = re.compile(r'[A-Za-z0-9_-]{43}')


class DeviceGuest:
    def __init__(self, desktop, broker):
        self.desktop = desktop
        self.broker = broker
        self.lock = threading.Lock()
        self.capability = None
        self.public_mempool_capability = None
        self.enrolled = None
        self.next_enrollment = 0
        self.bearer = None

    def observe(self, tunnel, value, public_mempool=None):
        self.capability = tunnel if type(value) is int and value == 1 else None
        self.public_mempool_capability = tunnel if type(public_mempool) is int and public_mempool == 1 else None

    def public_mempool_available(self, tunnel):
        # Reuse capabilities for the same pinned profile after reconnect; remote()
        # still verifies the live tunnel generation both before and after I/O.
        capability = self.public_mempool_capability
        return bool(tunnel and capability and capability[0] == tunnel[0])

    def enrolled_device(self, profile):
        return self.broker('guest-device.read', {'profile': profile}).get('device_id')

    def enroll(self, session, device_id, tunnel):
        if tunnel is None or not DEVICE.fullmatch(device_id or ''):
            return
        key = (session, device_id, tunnel)
        if self.capability != tunnel or self.enrolled == key or time.monotonic() < self.next_enrollment:
            return
        self.next_enrollment = time.monotonic() + 15
        code, value = self.desktop.remote(PATH, b'{"action":"enroll"}', 'POST',
                                          token=session[1], guest_tunnel=tunnel)
        if (code == 200 and value == {'version': 1, 'device_id': device_id}
                and self.desktop.vault_login == session and (self.desktop.scope, self.desktop.token) == session):
            self.broker('guest-device.save', {'profile': tunnel[0], 'device_id': device_id})
            self.enrolled = key

    def authenticate(self, tunnel):
        if self.bearer and self.bearer[0] == tunnel and time.monotonic() < self.bearer[2]:
            return self.bearer[1]
        self.bearer = None
        device_id = self.enrolled_device(tunnel[0])
        if not isinstance(device_id, str) or not DEVICE.fullmatch(device_id):
            raise ValueError('Sign in once on this Desktop to enable trusted Server access while signed out.')
        code, response = self.desktop.remote(PATH, json.dumps({'action': 'challenge', 'device_id': device_id}).encode(),
                                             'POST', guest_tunnel=tunnel)
        if code != 200 or not isinstance(response, dict):
            raise ValueError('Trusted device access was refused. Sign in again to renew enrollment.')
        message = response.get('message')
        if (response.get('namespace') != GUEST_NAMESPACE or type(response.get('version')) is not int or response['version'] != 1
                or response.get('expires_in_seconds') != 30
                or not isinstance(message, dict) or message.get('device_id') != device_id):
            raise ValueError('The Server returned an invalid device challenge.')
        try:
            proof = installation_proof(message)
        except (OSError, subprocess.SubprocessError, ValueError):
            raise ValueError('Desktop installation could not prove its device identity.') from None
        code, response = self.desktop.remote(PATH, json.dumps({'action': 'prove', 'proof': proof}).encode(),
                                             'POST', guest_tunnel=tunnel)
        token = response.get('guest_token') if isinstance(response, dict) else None
        if (code != 200 or not isinstance(token, str) or not TOKEN.fullmatch(token)
                or type(response.get('version')) is not int or response['version'] != 1 or response.get('expires_in_seconds') != 900):
            raise ValueError('Trusted device access was refused. Sign in again to renew enrollment.')
        self.bearer = (tunnel, token, time.monotonic() + 875)
        return token

    def request(self, path, body, tunnel):
        if path not in (MEMPOOL, LOGS):
            raise ValueError('Invalid trusted device operation.')
        with self.lock:
            if self.desktop.user:
                raise ValueError('This operation requires a signed-out Desktop.')
            public_mempool = path == MEMPOOL and self.public_mempool_available(tunnel)
            if public_mempool:
                path, token = PUBLIC_MEMPOOL, None
            else:
                if not tunnel or not self.capability or self.capability[0] != tunnel[0]:
                    raise ValueError('Connect to a Wallet Server with trusted device support.')
                token = self.authenticate(tunnel)
        code, result = self.desktop.remote(path, json.dumps(body).encode(), 'POST',
                                           guest_token=token, guest_tunnel=tunnel)
        if self.desktop.user or (not self.public_mempool_available(tunnel) if public_mempool else
                not self.capability or self.capability[0] != tunnel[0]):
            raise ValueError('The Wallet Server connection changed.')
        if public_mempool and code in (401, 403):
            raise ValueError('Public Mempool access through this Wallet Server was refused.')
        if code in (401, 403):
            with self.lock:
                if self.bearer and self.bearer[1] == token:
                    self.bearer = None
            raise ValueError('The device session expired or was refused. Try again or sign in to renew enrollment.')
        if code != 200 or not isinstance(result, dict):
            raise ValueError('The Wallet Server is busy. Try again shortly.' if code == 429
                             else 'This data is unavailable through Wallet Server.')
        return result


def track_result(result, txid):
    status = result.get('status')
    if result.get('txid') != txid or status not in ('confirmed', 'mempool'):
        raise ValueError('The lookup did not return the requested transaction.')
    if status == 'confirmed':
        height, block = result.get('block_height'), result.get('block_hash')
        if type(height) is not int or height < 0 or not isinstance(block, str) or not HEX.fullmatch(block):
            raise ValueError('Invalid confirmed transaction status.')
        return {'txid': txid, 'status': status, 'block_height': height, 'block_hash': block}
    return {'txid': txid, 'status': status}


def snapshot_result(result):
    if result.get('node_connected') is not True:
        raise ValueError('Wallet Server has no connected node for Mempool.')
    groups = {
        'rates': ('label', 'sat_per_vbyte'),
        'projected_blocks': ('index', 'vsize', 'weight', 'tx_count', 'fees_sats', 'median_rate',
                             'minimum_rate', 'maximum_rate', 'estimated_minutes'),
        'recent_blocks': ('hash', 'height', 'timestamp', 'size', 'weight', 'tx_count'),
    }
    snapshot = {'node_connected': True, 'source': 'Bitcoin Core'}
    for group, fields in groups.items():
        rows = result.get(group)
        if not isinstance(rows, list) or len(rows) > 8 or any(not isinstance(row, dict) for row in rows):
            raise ValueError('Wallet Server returned an invalid Mempool snapshot.')
        snapshot[group] = [{key: row[key] for key in fields if key in row and type(row[key]) in (str,int,float)}
                           for row in rows]
    for key in ('cached','stale','loading','waiting','block_error','projection_error','warning',
                'tip_height','mempool_transactions','retrieved_utc','cache_seconds'):
        if type(result.get(key)) in (str,int,float,bool):
            snapshot[key] = result[key]
    progress = result.get('projection_progress')
    if isinstance(progress,dict) and all(type(progress.get(key)) is int for key in ('received','total')):
        snapshot['projection_progress'] = {key:progress[key] for key in ('received','total')}
    return snapshot
