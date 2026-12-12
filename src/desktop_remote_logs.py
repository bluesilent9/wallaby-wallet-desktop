"""Remote diagnostics on the authenticated Wallet tunnel, with fixed vocabulary."""
import re

from activity_log import DiagnosticLog

PATH = '/api/client/v1/remote-logs'
DEVICE = re.compile(r'desktop-[0-9a-f]{64}')
REQUEST = re.compile(r'[0-9a-f]{32}')
REMOTE_OPERATIONS = {'prepare','status','sign','send','cancel','first_review','review_again',
                     'local_sign','local_broadcast','sign_delivery','broadcast_delivery','pending','reconnect','poll'}
OUTCOMES = {'queued','requested','acknowledged','confirmed','refused','unconfirmed','changed','restored','started'}


def projected_events():
    # Only the first two fields of a structured app event are exportable.
    pattern = re.compile(r'operation=([a-z_]+) · outcome=([a-z_]+)(?: · |$)')
    result = []
    for row in reversed(DiagnosticLog().records()):
        if row['source'] != 'transaction.trace':
            continue
        match = pattern.match(row['message'])
        if not match:
            continue
        operation, outcome = match.groups()
        if operation in REMOTE_OPERATIONS and outcome in OUTCOMES:
            result.append({'operation':operation,'outcome':outcome})
            if len(result) == 256:
                break
    return list(reversed(result))


def answer_requests(post):
    status, response = post({'action':'poll'})
    if status != 200 or not isinstance(response,dict):
        return
    requests = response.get('requests')
    if not isinstance(requests,list) or len(requests)>32:
        return
    targets = dict.fromkeys(row.get('request_id') for row in requests
        if isinstance(row,dict) and isinstance(row.get('request_id'),str)
        and REQUEST.fullmatch(row['request_id'])
        and type(row.get('expires_in_seconds')) is int and 0<row['expires_in_seconds']<=60)
    if not targets:
        return
    try:
        events = projected_events()
    except (ValueError,OSError):
        return  # Do not pretend that an unreadable log is empty.
    for request in targets:
        post({'action':'submit','request_id':request,'events':events})


def checked_export(text):
    if not isinstance(text,str) or len(text)>16384 or not text.endswith('\n'):
        return False
    header,*rows=text.splitlines()
    if header!='Wallaby Wallet Desktop · remote diagnostic events' or len(rows)>256:
        return False
    for row in rows:
        operation,separator,outcome=row.partition(' · ')
        if not separator or operation not in REMOTE_OPERATIONS or outcome not in OUTCOMES:
            return False
    return True
