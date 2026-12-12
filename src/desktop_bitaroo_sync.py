"""Protected Desktop adapter for the server's owner-scoped Bitaroo sync."""
import json
import re

PATH = '/api/bitaroo/sync'
KINDS = ('personal', 'smsf')
STATUSES = ('green', 'red', 'pending', 'disabled')
WIRE_LIMIT = 64 * 1024 * 1024
MAX_FILE = 16 * 1024 * 1024
MAX_FILES = 100
MAX_COMBINED = 45 * 1024 * 1024

def checked_update(data):
    if not isinstance(data, dict) or data.get('kind') not in KINDS or set(data)-{'kind','enabled','api_key','files','timezone'}:
        raise ValueError('Choose a valid Bitaroo account.')
    if not set(data)&{'enabled','api_key','files'}:
        raise ValueError('No Bitaroo account update supplied.')
    if 'enabled' in data and (type(data['enabled']) is not bool or set(data)!= {'kind','enabled'}):
        raise ValueError('Invalid Bitaroo account toggle.')
    if 'api_key' in data:
        key=data['api_key']
        if not isinstance(key,str) or not 1<=len(key)<=4096 or not key.isascii() or any(ord(c)<=32 or ord(c)>=127 for c in key):
            raise ValueError('Enter a valid read-only Bitaroo key.')
    if 'files' not in data:
        if 'timezone' in data:
            raise ValueError('A timezone only applies to a Bitaroo PDF import.')
        return data
    zone=data.get('timezone')
    if not isinstance(zone,str) or not re.fullmatch(r'[A-Za-z0-9_+\-/]{1,100}',zone):
        raise ValueError('Invalid Bitaroo statement timezone.')
    files=data['files']
    if not isinstance(files,list) or not 1<=len(files)<=MAX_FILES:
        raise ValueError('Select between 1 and 100 Bitaroo PDFs.')
    total=0
    for file in files:
        if not isinstance(file,dict) or set(file)!={'name','base64'}:
            raise ValueError('Invalid Bitaroo PDF selection.')
        name,encoded=file['name'],file['base64']
        if (not isinstance(name,str) or not 5<=len(name)<=255 or not name.lower().endswith('.pdf')
                or any(c in name for c in '/\\') or any(ord(c)<32 for c in name)
                or not isinstance(encoded,str) or not encoded or len(encoded)>(MAX_FILE+2)//3*4):
            raise ValueError('Invalid Bitaroo PDF selection.')
        total+=len(encoded)
    if total>(MAX_COMBINED+2)//3*4+4*MAX_FILES:
        raise ValueError('The selected Bitaroo PDFs exceed the upload limit.')
    return data

def view(raw):
    if not isinstance(raw,dict) or not isinstance(raw.get('accounts'),dict) or set(raw['accounts'])!=set(KINDS):
        raise ValueError('Invalid Wallet Server Bitaroo sync response.')
    accounts={}
    for kind in KINDS:
        row=raw['accounts'][kind]
        if not isinstance(row,dict) or row.get('status') not in STATUSES:
            raise ValueError('Invalid Wallet Server Bitaroo sync status.')
        accounts[kind]={
            'status':row['status'],
            'configured':row.get('configured') is True,
            'ready':row.get('ready') is True,
            'enabled':row.get('enabled',row['status']!='disabled') is True,
            'message':safe_text(row.get('message')),
        }
    activity=raw.get('activity')
    if not isinstance(activity,dict):
        activity={}
    return {'accounts':accounts,'activity':{'active':activity.get('active') is True,
        'phase':safe_text(activity.get('phase')),'lines':[safe_text(line) for line in
            (activity.get('lines') if isinstance(activity.get('lines'),list) else [])[-40:]]}}

def safe_text(value):
    if not isinstance(value,str):
        return ''
    return ''.join(c for c in value[:280] if ord(c)>=32 and ord(c)!=127)

def request(desktop, token, payload=None):
    desktop.verified_vault(token)
    scope=desktop.scope
    wire=None if payload is None else json.dumps(checked_update(payload),separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    if wire is not None and len(wire)>WIRE_LIMIT:
        raise ValueError('The selected Bitaroo PDFs exceed the upload limit.')
    try:
        code,raw=desktop.remote(PATH,wire,'GET' if wire is None else 'POST',token=token)
    except (ValueError,OSError,TypeError):
        return 503,{'error':'Wallet Server could not be reached.'}
    if desktop.scope!=scope or desktop.token!=token:
        return 409,{'error':'Your Wallet session changed.'}
    desktop.verified_vault(token)
    if code not in (200,202):
        return (404 if code==404 else 503 if code>=500 else 400),{'error':'Wallet Server did not accept the Bitaroo request.'}
    return 200,view(raw)
