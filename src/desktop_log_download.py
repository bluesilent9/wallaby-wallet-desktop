"""Build a requesting-Desktop archive from bounded authenticated exports."""
import io
import re
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

from desktop_remote_logs import DEVICE, REQUEST, checked_export

SERVER_HEADER = 'Wallaby Wallet Server · redacted service diagnostics'
SERVER_LINE = re.compile(
    r'[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2} UTC · '
    r'(?:agent_registration|agent_reconnected|agent_disconnected|agent_connection_expired'
    r'|Wallet Server V[0-9]+ Build [0-9]+ listeners ready)')
MAX_TARGETS = 16


def checked_server_export(value):
    text = value.get('text')
    if (value.get('version') != 1 or not isinstance(text, str)
            or len(text) > 32768 or not text.endswith('\n')):
        raise ValueError('The Server returned an invalid redacted diagnostics export.')
    header, *rows = text[:-1].split('\n')
    if header != SERVER_HEADER or len(rows) > 256 or any(not SERVER_LINE.fullmatch(row) for row in rows):
        raise ValueError('The Server returned unexpected diagnostics fields.')
    return text.encode('utf-8')


def collect(local_name, local, requester, post, check_scope, *, detailed=False):
    code, response = post({'action': 'targets'})
    if code != 200 or not isinstance(response, dict) or response.get('version') != 1 or not isinstance(response.get('targets'), list):
        raise ValueError('The remote client list is unavailable. Try again or disconnect to export this Desktop alone.')
    targets = {}
    for row in response['targets'][:256]:
        if not isinstance(row, dict):
            continue
        device, name = row.get('device_id'), row.get('hostname')
        if (isinstance(device, str) and DEVICE.fullmatch(device) and device != requester
                and isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,62}', name)):
            targets.setdefault(device, name)
    check_scope()
    if not targets:
        return local_name, local, 'text/plain; charset=utf-8'
    action = 'collect_result' if detailed else 'result'

    def fetch(device):
        try:
            code, started = post({'action': 'start', 'device_id': device})
            request = started.get('request_id') if isinstance(started, dict) else None
            expires = started.get('expires_in_seconds') if request else None
            if (code != 200 or not isinstance(request, str) or not REQUEST.fullmatch(request)
                    or started.get('status') != 'pending' or type(expires) is not int or not 0 < expires <= 60):
                return 'unavailable', None
            deadline = min(archive_deadline, time.monotonic() + expires)
            while time.monotonic() + 2 < deadline:
                time.sleep(2)
                code, result = post({'action': action, 'request_id': request})
                if code != 200 or not isinstance(result, dict):
                    return 'unavailable', None
                status = result.get('status')
                if status == 'pending':
                    continue
                if status == 'ready' and checked_export(result.get('text')):
                    return 'included', result['text']
                return 'expired' if status == 'expired' else 'unavailable', None
            return 'expired', None
        except (OSError, ValueError):
            return 'unavailable', None

    def limited_fetch(device):
        if time.monotonic() + 5 >= archive_deadline:
            return 'unavailable (collection deadline)', None
        return fetch(device)

    ordered = sorted(targets, key=lambda device: (targets[device].casefold(), device))
    archive_deadline = time.monotonic() + 60
    output = io.BytesIO()
    with ThreadPoolExecutor(max_workers=8) as pool, zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(local_name, local)
        for index, (device, (_, body)) in enumerate(zip(ordered, pool.map(limited_fetch, ordered[:MAX_TARGETS])), 1):
            name = targets[device]
            filename = f'{index:02d}_{name}_remote_client.log'
            if body is not None:
                archive.writestr(filename, body)
    check_scope()
    return 'Wallaby_Wallet_Client_Logs.zip', output.getvalue(), 'application/zip'
