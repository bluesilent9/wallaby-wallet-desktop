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

ZIP_LIMIT = 12 * 1024 * 1024
ANNUAL_FIELDS = {'upload':{'year','zip'}, 'accept':{'review_id','discrepancy_id'},
                 'page':{'review_id','page'}}


def checked_annual(data):
    action=data['annual_action']
    if (not isinstance(action,str) or action not in ANNUAL_FIELDS or data.get('kind') not in KINDS
            or set(data)!=ANNUAL_FIELDS[action]|{'kind','annual_action'}):
        raise ValueError('Invalid annual review request.')
    if action=='upload':
        if (type(data['year']) is not int or not 2020<=data['year']<=2200
                or not isinstance(data['zip'],str) or not 0<len(data['zip'])<=((ZIP_LIMIT+2)//3)*4):
            raise ValueError('Select one Bitaroo ZIP up to 12 MiB.')
    elif (any(not isinstance(data[k],str) or not re.fullmatch('[0-9a-f]{32}',data[k])
              for k in ANNUAL_FIELDS[action]-{'page'})
          or action=='page' and (type(data['page']) is not int or not 0<=data['page']<=10000)):
        raise ValueError('Invalid annual review request.')
    return data


def review(value):
    if not isinstance(value,dict) or not isinstance(value.get('id'),str) or not re.fullmatch('[0-9a-f]{32}',value['id']):
        return None
    if any(type(value.get(k)) is not int for k in ('year','pending','page')) or not isinstance(value.get('rows'),list):
        return None
    rows=[]
    for row in value['rows'][:20]:
        if isinstance(row,dict) and isinstance(row.get('id'),str) and re.fullmatch('[0-9a-f]{32}',row['id']):
            rows.append({'id':row['id'],**{k:safe_text(row.get(k)) for k in ('when','kind','before','after')}})
    return {'id':value['id'],'year':value['year'],'pending':value['pending'],'page':value['page'],'rows':rows}


def checked_update(data):
    if isinstance(data,dict) and 'annual_action' in data:
        return checked_annual(data)
    if isinstance(data,dict) and set(data)=={'kind','reveal_key'} and data.get('kind') in KINDS and data['reveal_key'] is True:
        return data
    if not isinstance(data, dict) or data.get('kind') not in KINDS or set(data)-{'kind','enabled','api_key','files','timezone','verify'}:
        raise ValueError('Choose a valid Bitaroo account.')
    if not set(data)&{'enabled','api_key','files'}:
        raise ValueError('No Bitaroo account update supplied.')
    if 'enabled' in data and (type(data['enabled']) is not bool or set(data)!= {'kind','enabled'}):
        raise ValueError('Invalid Bitaroo account toggle.')
    if 'api_key' in data:
        key=data['api_key']
        if not isinstance(key,str) or len(key)>4096 or not key.isascii() or any(ord(c)<=32 or ord(c)>=127 for c in key):
            raise ValueError('Enter a valid read-only Bitaroo key.')
    if 'verify' in data and (data['verify'] is not True or 'files' not in data):
        raise ValueError('Select matching AUD and BTC statements to verify.')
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
            'verified':row.get('verified') is True,
            'key_health':safe_text(row.get('key_health')),
            'history_details': safe_lines(row.get('history_details')),
            'verification': verification(row.get('verification')),
            'verification_result': verification(row.get('verification_result')),
            'annual_review':review(row.get('annual_review')),
        }
    activity=raw.get('activity')
    if not isinstance(activity,dict):
        activity={}
    return {'accounts':accounts,'annual_zip_version':1 if raw.get('annual_zip_version')==1 else None,'key_controls_version':1 if raw.get('key_controls_version') == 1 else None,'verification_version':1 if raw.get('verification_version') == 1 else None,
        'verification_result':verification(raw.get('verification_result')),'activity':{'active':activity.get('active') is True,
        'phase':safe_text(activity.get('phase')),'lines':[safe_text(line) for line in
            (activity.get('lines') if isinstance(activity.get('lines'),list) else [])[-40:]]}}

def safe_lines(value):
    return [safe_text(line) for line in value[:40] if isinstance(line,str)] if isinstance(value,list) else []


def verification(value):
    if not isinstance(value,dict) or value.get('status') not in ('due','verified','disabled','partial','discrepancy'):
        return None
    result = {'financial_year':safe_text(value.get('financial_year')),
              'status':value['status'], 'due':value.get('due') is True,
              'details':safe_lines(value.get('details'))}
    rows = value.get('years')
    if isinstance(rows, list):
        years = {row['year']:row['verified'] for row in rows[:128]
                 if isinstance(row, dict) and type(row.get('year')) is int
                 and 2009 <= row['year'] <= 2200 and type(row.get('verified')) is bool}
        result['years'] = [{'year':year, 'verified':verified} for year, verified in sorted(years.items())]
    return result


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
    if payload and payload.get('annual_action'):
        if code in (400,409):
            return code,{'error':safe_text(raw.get('error')) if isinstance(raw,dict) else 'The annual review could not be completed.'}
        if code==200 and payload['annual_action']=='page':
            return 200,{'annual_review':review(raw.get('annual_review'))}
        if code==200 and (not isinstance(raw,dict) or raw.get('annual_zip_version')!=1):
            return 400,{'error':'Update Wallet Server to use annual ZIP verification.'}
    if code == 409 and payload and payload.get('verify'):
        changed=raw.get('error') if isinstance(raw,dict) else None
        if changed == 'Bitaroo records changed during verification. Select the same PDFs again.':
            return 409,{'error':changed}
    if code == 400 and payload and payload.get('verify'):
        return 400,{'error':'Select readable Bitaroo AUD and BTC PDFs from the same statement period.'}
    if code not in (200,202):
        return (404 if code==404 else 503 if code>=500 else 400),{'error':'Wallet Server did not accept the Bitaroo request.'}
    if payload and payload.get('reveal_key'):
        if not isinstance(raw,dict) or set(raw)!={'api_key'}:
            return 503,{'error':'Wallet Server could not open the saved Bitaroo key.'}
        key=raw['api_key']
        if key is not None and (not isinstance(key,str) or not re.fullmatch(r'[!-~]{1,128}\.[!-~]{1,384}',key)):
            return 503,{'error':'Wallet Server returned an invalid saved key.'}
        return 200,{'api_key':key}
    return 200,view(raw)
