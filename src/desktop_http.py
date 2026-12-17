"""Installed UI assets and a data-only Wallet Server adapter, in protected RAM."""
import http.client,json,mimetypes,re,socket,subprocess,threading,time
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from app import Handler
from desktop_broker import call as broker
from desktop_bitaroo_sync import PATH as BITAROO_SYNC_PATH, WIRE_LIMIT as BITAROO_LIMIT, request as bitaroo_sync_request
from desktop_version import BUILD_LABEL, PACKAGE_VERSION, render_home, dashboard_release
from desktop_transport import require_tunnel
from desktop_device_guest import DeviceGuest, HEX as GUEST_TXID, LOGS as GUEST_LOGS, MEMPOOL as GUEST_MEMPOOL, PATH as GUEST_PATH, PUBLIC_MEMPOOL, ROUTES as GUEST_ROUTES, snapshot_result, track_result
from desktop_vault import PATH as VAULT_PATH, MAX_WIRE, PREFIX as SYNC_ID, VaultConflict, VaultError, VaultSession
from desktop_drafts import PATH as DRAFT_PATH, PREPARE_UNAVAILABLE
from desktop_transaction_preparation import PATH as PREP_PATH, PreparationSession, canonical
from desktop_transaction_review import ReviewError
from desktop_workflow import DELETE_PENDING, PATH as FLOW_PATH, WorkflowConflict, WorkflowMissing, WorkflowSession, WorkflowUnconfirmed, conflict_response
from desktop_workflow_journal import WorkflowJournal
from desktop_transaction_preview import PREVIEW_PATH, checked_snapshot, plan as preview_plan
from desktop_templates import clean_diagram
from desktop_salary_vault import PATH as SALARY_PATH, SalaryVault

from client_presence import DESKTOP_PATH as CLIENT_PRESENCE_PATH, LIST_PATH as CLIENT_LIST_PATH, Presence


ROOT=Path(__file__).resolve().parent.parent/'wallet'
LIMIT=64*1024*1024
DASHBOARD_PORT=38951
from desktop_remote_logs import PATH as REMOTE_LOGS_PATH, answer_requests
CAPABILITIES_PATH='/api/client/v1/capabilities'
CAPABILITIES_TIMEOUT=5
WORKFLOW_TIMEOUT=45
CANCEL_TIMEOUT=3
SUITE='opaque-serenity-1.1.0-argon2id-m65536-t3-p1'

def client_log_filename(hostname):
    safe=re.sub(r'[^A-Za-z0-9_.-]+','-',hostname).strip('.-_')[:100].rstrip('.-_')
    return (safe or 'wallaby')+'_client.log'

class DesktopState:
    def __init__(self,owner):
        from desktop_chain import ChainStatus
        self.chain_status=ChainStatus()
        self.device_guest=DeviceGuest(self,broker)
        self.inventory_lock=threading.Lock()
        self.inventory_presence=None
        self.inventory_session=None
        self.owner=owner;self.lock=threading.RLock();self.token=None;self.user=None;self.server_id=None;self.online=False;self.connectivity_observation=0;self.core_connected=False;self.scope=None;self.last_report=None;self.report_revision=0;self.public_users=[];self.server_release=None
        self.vault=None;self.vault_login=None;self.preparation=None;self.preparation_ready=False;self.workflow=None;self.workflow_ready=False;self.workflow_unconfirmed_cancel=False;self.workflow_index=False;self.workflow_terminal_cancel=False;self.workflow_hard_delete=False;self.workflow_auto_send=False;self.ownership=[]
        self.preview_supported=False;self.preview_snapshot=None;self.loaded_templates={};self.salary=None
    def clear_vault(self):
        self.vault_login=None;self.vault=None;self.preparation=None;self.preparation_ready=False;self.workflow=None;self.workflow_ready=False;self.workflow_unconfirmed_cancel=False;self.workflow_index=False;self.workflow_terminal_cancel=False;self.workflow_hard_delete=False;self.workflow_auto_send=False;self.ownership=[]
        self.preview_supported=False;self.preview_snapshot=None;self.loaded_templates={};self.salary=None

    def refresh_preview(self,token):
        self.verified_vault(token)
        with self.lock:
            current=self.preview_snapshot
            if current and current[0]==token and time.monotonic()-current[1]<3:
                return {'state':current[2]}
            supported=self.preview_supported
        if not supported:
            return {'state':'unsupported'}
        started=time.monotonic()
        state,valid_for,wallets='unavailable',0,{}
        try:
            response,data=self.remote(PREVIEW_PATH,token=token)
            if response==200:
                state,valid_for,wallets=checked_snapshot(data,self.server_id)
        except (ValueError,TypeError,KeyError):
            pass
        with self.lock:
            self.verified_vault(token)
            if not self.online or not self.preview_supported:
                state,valid_for,wallets='unavailable',0,{}
            current=self.preview_snapshot
            if not current or current[1]<=started:
                self.preview_snapshot=(token,started,state,started+valid_for,wallets)
        return {'state':state}

    def preview(self,token,body):
        self.verified_vault(token)
        if not isinstance(body,dict) or set(body)!={'edges','receivers'}:
            raise ValueError('Invalid local transaction estimate request.')
        with self.lock:
            snapshot=self.preview_snapshot
            if not self.preview_supported:
                return {'state':'unsupported'}
            if not self.online:
                return {'state':'unavailable'}
            if not snapshot or snapshot[0]!=token or snapshot[2]!='ready':
                return {'state':snapshot[2] if snapshot and snapshot[0]==token else 'checking'}
            if time.monotonic()>=snapshot[3]:
                return {'state':'stale'}
            owned={row['id'] for row in self.ownership if isinstance(row.get('id'),str)
                   and row.get('confirmed') is True and not row.get('external') and row.get('owner_id')}
        wallets={uid:row for uid,row in snapshot[4].items() if uid in owned}
        result=preview_plan(body['edges'],body['receivers'],wallets)
        with self.lock:
            self.verified_vault(token)
            remaining_ms=int((snapshot[3]-time.monotonic())*1000)
            if self.preview_snapshot is not snapshot or not self.online or remaining_ms<=0:
                return {'state':'stale'}
        result['valid_ms']=remaining_ms
        return result

    def bind_vault(self):
        scope,token=self.scope,self.token
        def verify():
            if not (self.vault_login==(scope,token) and self.scope==scope and self.token==token):
                raise VaultError('The verified account session changed. Sign in again.')
        def request(path,data):
            verify()
            body=None if data is None else json.dumps(data,separators=(',',':'),allow_nan=False).encode()
            if body is not None and len(body)>MAX_WIRE:
                raise VaultError('The encrypted request exceeds its size limit.')
            try:
                result=self.remote(path,body,'GET' if data is None else 'POST',token=token)
            except ValueError:
                raise VaultError('Wallet Server did not confirm the encrypted request. Reconnect and reload before retrying.') from None
            verify()
            return result
        self.vault_login=scope,token
        self.vault=VaultSession(scope,request)
        self.salary=SalaryVault(scope,request)

        def preparation_request(path,data):
            verify()
            from workflow_diagnostics import record
            started=time.monotonic()
            parts=path.removeprefix(FLOW_PATH).strip('/').split('/')
            ident=data.get('request_id') if path==FLOW_PATH and isinstance(data,dict) else parts[0]
            operation='prepare' if path==FLOW_PATH else 'pending' if path==FLOW_PATH+'/pending' else 'send' if parts[-1]=='send-automatic' else parts[-1] if len(parts)==2 or parts[0]=='cancel-group' else 'status'
            traced=path==FLOW_PATH or path.startswith(FLOW_PATH+'/')
            try:
                code,result=self.remote(path,None if data is None else canonical(data),
                                        'GET' if data is None else 'POST',token=token)
            except (ReviewError,ValueError,OSError):
                if traced:
                    record(operation,'unconfirmed',workflow=ident,reason='transport',started=started,quiet=data is None)
                raise
            verify()
            if traced:
                reason=conflict_response(result,path==FLOW_PATH).code if code==409 else None
                record(operation,'acknowledged' if code==200 else 'refused',workflow=ident,reason=reason,
                       started=started,http_status=code,quiet=data is None)
            if code==404 and path==FLOW_PATH:
                self.workflow_ready=False
                raise ReviewError('Wallet Server does not support the separate Desktop transaction workflow.')
            if code==404 and path==PREP_PATH:
                self.preparation_ready=False
                raise ReviewError('Wallet Server does not support this Desktop preparation protocol.')
            if code==404 and path.startswith(FLOW_PATH+'/') and path.count('/')==FLOW_PATH.count('/')+1:
                raise WorkflowMissing('Wallet Server could not find this submitted transaction.')
            if data is not None and (code in (408,429) or code>=500):
                raise WorkflowUnconfirmed('Wallet Server did not confirm the transaction request. Check its status before retrying.')
            if path==DELETE_PENDING and code==409:
                raise ReviewError('Wallet Server refused deletion. Check whether this attempt already has a verified broadcast.')
            if code==410 and (path==FLOW_PATH or path.startswith(FLOW_PATH+'/')):
                raise WorkflowConflict('review_retired','Wallet Server closed and archived this transaction. Return to templates to start a new review.',True)
            if code==409:
                conflict=conflict_response(result,path==FLOW_PATH)
                from activity_log import event
                operation='prepare' if path==FLOW_PATH else 'status' if data is None else path.rsplit('/',1)[-1]
                if operation not in ('prepare','status','sign','send','cancel','cancel-unconfirmed'):
                    operation='workflow'
                event('desktop.transaction',f'Transaction rejected · operation={operation} · reason={conflict.code}')
                raise conflict
            if code!=200:
                raise ReviewError('Wallet Server could not verify the funding or signing request.')
            return result

        def check_account(source,funding):
            verify()
            if not funding:return
            if not self.preparation_ready:
                raise ReviewError('A compatible Wallet Server and a synchronised server-connected node are required.')
            if not isinstance(source,str) or not re.fullmatch(r'\["descriptor","[0-9a-f]{64}"\]',source):
                raise ReviewError('Select a supported sending wallet.')
            rows=[row for row in self.ownership if row.get('id')==source]
            if (len(rows)!=1 or rows[0].get('confirmed') is not True or rows[0].get('owner_id')!=scope.split('/')[1]
                    or rows[0].get('external')):
                raise ReviewError('Select one confirmed wallet owned by this account.')

        def assigned_owner(source):
            verify()
            rows=[row for row in self.ownership if row.get('id')==source]
            if (len(rows)!=1 or rows[0].get('confirmed') is not True or rows[0].get('external') or
                    not re.fullmatch('[0-9a-f]{32}',str(rows[0].get('owner_id')))):
                raise ReviewError('Confirm the family ownership of each funding wallet.')
            return rows[0]['owner_id']

        self.preparation=PreparationSession(self.server_id,preparation_request,check_account)
        self.workflow=WorkflowSession(self.server_id,preparation_request,assigned_owner,WorkflowJournal(scope,broker,verify),
                                      lambda:self.workflow_unconfirmed_cancel,lambda:self.workflow_index,
                                      lambda:self.workflow_ready and self.workflow_auto_send,
                                      lambda:self.workflow_terminal_cancel,lambda:self.workflow_hard_delete)

    def verified_vault(self, token=None, native=False):
        if not self.scope or not self.token or self.vault_login!=(self.scope,self.token) or not (native or token==self.token):
            raise VaultError('Sign in to the verified Wallet Server account first.')
        return self.vault

    def review_label(self,metadata):
        if (not isinstance(metadata,dict) or set(metadata)!={'id','revision','diagram'}
                or not isinstance(metadata['id'],str) or type(metadata['revision']) is not int):
            return 'Custom'
        original=self.loaded_templates.get(metadata['id'])
        try:
            if original and original['revision']==metadata['revision'] and clean_diagram(metadata['diagram'])==original['diagram']:
                return original['name']
        except ValueError:
            pass
        return 'Custom'

    def remember_template(self,row):
        if len(self.loaded_templates)>=16 and row['id'] not in self.loaded_templates:
            del self.loaded_templates[next(iter(self.loaded_templates))]
        self.loaded_templates[row['id']]={**row,'diagram':clean_diagram(row['diagram'])}
        return row

    def template_request(self,token,action,value):
        vault=self.verified_vault(token)
        ident=value.get('id')
        if ident is not None and not isinstance(ident,str):
            raise VaultError('Invalid template ID.')
        if action=='list':
            local=broker('templates.list',{'scope':vault.scope})['templates']
            result={'templates':[dict(t,device_only=True) for t in local]}
            try:result['templates'].extend(vault.listing())
            except VaultError as error:result['vault_error']=str(error)
            result['vault']=vault.status()
            return result
        if (ident and ident.startswith(SYNC_ID)) or (action=='save' and not ident and vault.mode!='local'):
            if action=='read':return self.remember_template(vault.read(ident))
            if action=='delete':return vault.delete(ident,value.get('revision'))
            return vault.save(value)
        result=broker('templates.'+action,{'scope':vault.scope,'id':ident,
                      'revision':value.get('revision'),'value':value})
        return self.remember_template(result) if action=='read' else result

    def credentials(self,action,data):
        from desktop_credentials import Credentials
        from configuration import Config
        store=Credentials(Config().values)
        if action=='forget':store.delete();return {'forgotten':True}
        if action=='save':
            if not self.server_id or not self.user or set(data)!={'user_id','password'} or data['user_id']!=self.user['id']:raise ValueError('Log in successfully before saving a credential.')
            store.save(self.server_id,self.user['id'],data['password']);return {'saved':True}
        row=store.read()
        if action=='status':return {'user_id':row['user_id'] if row else None}
        if action=='read':
            if set(data)!={'user_id'} or not self.server_id or getattr(self,'auth_user_id',None)!=data['user_id']:raise ValueError('Verify this server and account first.')
            if row and row['user_id']==data['user_id'] and row['server_id']==self.server_id:return {'password':row['password']}
            return {'password':None}
        raise ValueError('Invalid credential operation.')
    def logout(self):
        self.credentials('forget',{})
        result={'users':self.public_users,'user':None,'ownership':[],'builders':{},'descriptors':{'wallets':[]},'password_authentication':True,'report_ready':False}
        try:
            code,value=self.remote('/api/logout',b'{}','POST',token=self.token)
            if code==200 and isinstance(value,dict):result=value
        except ValueError:pass # Forgetting and local logout also work while offline.
        self.user=None;self.scope=None;self.token=None;self.clear_vault()
        result['user']=None;result.pop('session_token',None)
        return result
    def observe_server(self,online,started):
        with self.lock:
            if started>=self.connectivity_observation:
                self.online=online
                if not online:
                    self.server_release=None
                    self.preparation_ready=self.workflow_ready=False
                    self.preview_snapshot=None
                self.connectivity_observation=started

    def touch_inventory(self, session, remote_logs=False, tunnel=None):
        if not self.inventory_lock.acquire(blocking=False):
            return
        def update():
            try:
                if self.vault_login!=session or (self.scope,self.token)!=session:
                    return
                if self.inventory_session!=session or self.inventory_presence.remote_logs!=remote_logs:
                    from node_client import adapter_mac
                    try:mac=adapter_mac()
                    except (OSError,ValueError):mac=None
                    self.inventory_presence=Presence('desktop',mac,remote_logs)
                    self.inventory_session=session
                def post(body, path=CLIENT_PRESENCE_PATH):
                    if self.vault_login!=session or (self.scope,self.token)!=session:
                        return 403,{}
                    return self.remote(path,json.dumps(body).encode(),
                                       'POST',token=session[1])
                presence=self.inventory_presence
                attempted=time.monotonic()>=presence.next_check
                presence.touch(post)
                if attempted and getattr(presence,'last_reported_registration',None)!=presence.registered:
                    from activity_log import event
                    event('desktop.inventory','Device registration '+('available' if presence.registered else 'unconfirmed'))
                    presence.last_reported_registration=presence.registered
                if presence.registered:
                    self.device_guest.enroll(session,presence.device_id,tunnel)
                if presence.remote_logs and presence.registered and time.monotonic()>=presence.next_report:
                    presence.next_report=time.monotonic()+4
                    answer_requests(lambda body:post(body,REMOTE_LOGS_PATH))
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
                pass  # Inventory failures cannot interrupt an authenticated Wallet session.
            finally:
                self.inventory_lock.release()
        threading.Thread(target=update,daemon=True,name='desktop-client-presence').start()

    def remote(self,path,body=None,method='GET',content_type='application/json',token=None,*,guest_tunnel=None,guest_token=None,profile_passphrase=None):
        if not path.startswith('/api/') or any(c in path for c in ('\r','\n','#','\\')):raise ValueError('Only Wallet Server data endpoints are accepted.')
        started=time.monotonic_ns()
        base=urlsplit(path).path
        probe=method=='GET' and base==CAPABILITIES_PATH
        try:tunnel=require_tunnel()
        except ValueError:
            self.observe_server(False,started)
            raise
        if base in GUEST_ROUTES and (path != base or method != 'POST' or not guest_tunnel
                or tunnel != guest_tunnel or bool(guest_token) != (base in (GUEST_MEMPOOL, GUEST_LOGS))
                or base==PUBLIC_MEMPOOL and token is not None):
            raise ValueError('The authenticated Wallet Server connection changed.')
        if guest_token and base not in (GUEST_MEMPOOL,GUEST_LOGS):
            raise ValueError('Invalid trusted device operation.')
        # The destination is the fixed SSH application tunnel. The server never
        # supplies a URL, port, filesystem path or browser resource to execute.
        vault_request=path==DRAFT_PATH or any(path==base or path.startswith(base+'/') for base in (VAULT_PATH,SALARY_PATH))
        preparation_request=any(path==base or path.startswith(base+'/') for base in (PREP_PATH,FLOW_PATH))
        limit=65536 if base in (BITAROO_SYNC_PATH,REMOTE_LOGS_PATH,*GUEST_ROUTES) else 2*1024*1024 if preparation_request or base==PREVIEW_PATH else MAX_WIRE if vault_request else LIMIT
        timeout=CAPABILITIES_TIMEOUT if probe or base in (PREVIEW_PATH,CLIENT_PRESENCE_PATH,CLIENT_LIST_PATH,REMOTE_LOGS_PATH) else CANCEL_TIMEOUT if method=='POST' and base.startswith(FLOW_PATH+'/') and base.endswith(('/cancel','/cancel-unconfirmed','/cancel-group','/delete-pending')) else CAPABILITIES_TIMEOUT if method=='GET' and base.startswith(FLOW_PATH+'/') else 10 if base in GUEST_ROUTES else WORKFLOW_TIMEOUT if preparation_request else 60 if base==BITAROO_SYNC_PATH and method=='POST' else 12 if vault_request or base==BITAROO_SYNC_PATH else 45
        c=http.client.HTTPConnection('::1',DASHBOARD_PORT,timeout=timeout)
        headers={'Accept':'application/json','X-Wallaby-Request':'1','X-Wallaby-Application':'wallet-desktop','X-Wallaby-Application-Version':PACKAGE_VERSION,'Content-Type':content_type}
        if profile_passphrase is not None:
            if base not in ('/api/profile/save','/api/profile/load') or not re.fullmatch('[A-Za-z0-9_-]{1,1400}',profile_passphrase):
                raise ValueError('Invalid profile backup passphrase.')
            headers['X-Wallaby-Profile-Passphrase']=profile_passphrase
        if guest_token:headers['Authorization']='Bearer '+guest_token
        if token:headers['X-Session-Token']=token
        stage='request'
        finishing=path=='/api/auth/finish'
        if finishing:
            with self.lock:
                if getattr(self,'auth_finishing',False):
                    raise ValueError('An account sign-in is already in progress.')
                self.auth_finishing=True
        try:
            c.request(method,path,body=body,headers=headers)
            stage='headers'
            response=c.getresponse()
            kind=response.getheader('Content-Type','').split(';')[0]
            exports={'/api/profile/save':'application/x-7z-compressed','/api/transaction/psbt':'application/octet-stream','/api/logs':'text/plain'}
            export_type=exports.get(urlsplit(path).path)
            if kind!='application/json' and not (response.status==200 and kind==export_type):raise ValueError('Wallet Server returned content other than authorised data. No remote content was displayed.')
            stage='response_body'
            raw=response.read(limit+1)
            if len(raw)>limit:raise ValueError('Wallet Server response exceeds the desktop limit.')
            if base in GUEST_ROUTES and require_tunnel()!=tunnel:
                raise ValueError('The authenticated Wallet Server connection changed.')
            if kind!='application/json':return response.status,raw
            stage='validation'
            data=json.loads(raw)
            if path.startswith('/api/auth/') and not isinstance(data,dict):raise ValueError('Invalid authentication data.')
            if probe and response.status>=300 and token==self.token:
                self.preparation_ready=self.workflow_ready=False
            if response.status==403 and not getattr(self,'auth_finishing',False) and not base.startswith('/api/auth/') and base not in ('/api/session',CLIENT_PRESENCE_PATH,CLIENT_LIST_PATH,REMOTE_LOGS_PATH,*GUEST_ROUTES) and token==self.token:
                self.user=None;self.scope=None;self.clear_vault()
            if 200<=response.status<300:
                if probe:
                    if not isinstance(data,dict) or data.get('protocol')!='wallaby-wallet-client' or type(data.get('version')) is not int or data.get('version')!=1 or data.get('server_id')!=self.server_id or type(data.get('node_connected')) is not bool or type(data.get('node_ready_for_builders')) is not bool or data['node_ready_for_builders'] and not data['node_connected']:raise ValueError('Invalid server capability status.')
                    with self.lock:
                        if token!=self.token or self.vault_login!=(self.scope,token):
                            raise ValueError('The capability response belongs to an expired account session.')
                        self.preparation_ready=bool(self.vault_login==(self.scope,token) and
                            type(data.get('transaction_preparation_version')) is int and
                            data['transaction_preparation_version']==1 and data['node_ready_for_builders'])
                        self.preview_supported=(self.vault_login==(self.scope,token)
                            and type(data.get('transaction_preview_inputs_version')) is int
                            and data['transaction_preview_inputs_version']==1)
                        if not self.preview_supported:
                            self.preview_snapshot=None
                        self.workflow_auto_send=(self.vault_login==(self.scope,token)
                            and type(data.get('transaction_workflow_auto_send_version')) is int
                            and data['transaction_workflow_auto_send_version']==1)
                        self.workflow_index=(self.vault_login==(self.scope,token)
                            and type(data.get('transaction_workflow_index_version')) is int
                            and data['transaction_workflow_index_version']==1)
                        self.workflow_terminal_cancel=data.get('transaction_workflow_terminal_decline_cancel') is True
                        self.workflow_hard_delete=data.get('pending_attempt_delete_v1') is True
                        self.workflow_unconfirmed_cancel=(self.vault_login==(self.scope,token)
                            and data.get('transaction_workflow_unconfirmed_cancel') is True)
                        self.workflow_ready=bool(self.vault_login==(self.scope,token) and
                            type(data.get('transaction_workflow_version')) is int and
                            data['transaction_workflow_version']==2 and data['node_ready_for_builders'])
                    if tunnel is not None:
                        self.device_guest.observe(tunnel,data.get('trusted_device_guest_version'),
                                                          data.get('pinned_tunnel_mempool_version'))
                    if type(data.get('clients_inventory_version')) is int and data['clients_inventory_version']==1:
                        remote_logs=(type(data.get('remote_client_logs_version')) is int
                                     and data['remote_client_logs_version']==1
                                     and data.get('remote_client_logs_policy')=='authenticated_peers')
                        if tunnel is None:  # Compatibility for in-process adapters without an SSH generation.
                            self.touch_inventory((self.scope,token),remote_logs)
                        else:
                            self.touch_inventory((self.scope,token),remote_logs,tunnel)
                if (probe or path=='/api/session') and isinstance(data,dict):
                    release=dashboard_release(data)
                    with self.lock:
                        if started>=self.connectivity_observation:
                            self.server_release=release
                            if path=='/api/session' and tunnel is not None:
                                self.device_guest.observe(tunnel,data.get('trusted_device_guest_version'),
                                                          data.get('pinned_tunnel_mempool_version'))
                if path=='/api/session':
                    self.token=data.get('token');self.user=None;self.scope=None;self.clear_vault()
                if path=='/api/auth/info':
                    if data.get('suite')!=SUITE or not re.fullmatch('[0-9a-f]{64}',str(data.get('server_identity'))):raise ValueError('Unsupported Wallet Server authentication suite or identity.')
                    if self.server_id is not None and self.server_id!=data['server_identity']:raise ValueError('Wallet Server identity changed. Verify the server before reconnecting.')
                    self.server_id=data['server_identity']
                    self.auth_user_id=json.loads(body or b'{}').get('user_id')
                    data['key_stretching']={'argon2id-custom':{'iterations':3,'memory':65536,'parallelism':1}}
                if path in ('/api/auth/start','/api/auth/register') and data.get('server_identity')!=self.server_id:raise ValueError('OPAQUE server identity does not match the selected server.')
                if path.split('?')[0] in ('/api/auth/finish','/api/family','/api/logout'):
                    with self.lock:
                        if token!=self.token:
                            raise ValueError('This account response belongs to an expired session.')
                        if not isinstance(data,dict):raise ValueError('Invalid account data.')
                        self.public_users=[{key:value for key,value in row.items() if key in ('id','name','colour','gender','date_of_birth')} for row in data.get('users',[]) if isinstance(row,dict)]
                        user=data.get('user');rotated=data.get('session_token',self.token)
                        if user is not None and (not isinstance(user,dict) or not re.fullmatch('[0-9a-f]{32}',str(user.get('id')))):raise ValueError('Invalid account identity.')
                        if rotated is not None and (not isinstance(rotated,str) or not 3<=len(rotated)<=512 or any(ord(ch)<33 or ord(ch)>126 for ch in rotated)):raise ValueError('Invalid session token.')
                        if path=='/api/auth/finish' and (not user or user['id']!=getattr(self,'auth_user_id',None) or not rotated or not self.server_id):
                            raise ValueError('Authentication completed for a different account.')
                        self.token=rotated;self.user=user;self.scope=self.server_id+'/'+self.user['id'] if self.user and self.server_id else None
                        if path=='/api/auth/finish':
                            self.bind_vault();self.inventory_session=None
                        elif self.vault_login!=(self.scope,self.token):self.clear_vault()
                        if self.vault_login==(self.scope,self.token):
                            rows=data.get('ownership')
                            self.ownership=[row for row in rows if isinstance(row,dict)] if isinstance(rows,list) else []
                if isinstance(data,dict):
                    if isinstance(data.get('builders'),dict):
                        data['builders'].pop('transaction',None)
                    data.pop('active_transaction',None)
            # A business endpoint can fail while the verified server and its
            # node-status endpoint are healthy.
            if (probe or base in ('/api/session','/api/family','/api/auth/finish')) and response.status==200:
                self.observe_server(True,started)
            return response.status,data
        except (OSError,http.client.HTTPException,ValueError,RecursionError) as error:
            if probe and token==self.token:
                self.observe_server(False,started)
            if preparation_request and method=='POST':
                from activity_log import event
                operation='prepare' if base in (PREP_PATH,FLOW_PATH) else base.rsplit('/',1)[-1]
                if operation not in ('prepare','sign','send','cancel','cancel-unconfirmed'):
                    operation='workflow'
                kind='timeout' if isinstance(error,TimeoutError) else 'unconfirmed'
                event('desktop.transaction',f'Transaction request {kind} · operation={operation} · stage={stage}')
                raise WorkflowUnconfirmed('Wallet Server did not confirm the transaction request. Check its saved status. The request was not replayed.') from None
            raise ValueError('Wallet Server data connection failed. Check Connectivity; no request was automatically replayed.') from None
        finally:
            c.close()
            if finishing:
                with self.lock:
                    self.auth_finishing=False
    def guest_request(self,path,body):
        return self.device_guest.request(path,body,require_tunnel())

    def client_log_download(self,token):
        from desktop_log_download import collect
        local=broker('export.client_logs')['text'].encode('utf-8')
        name=client_log_filename(socket.gethostname())
        if not token:
            if self.user:
                raise ValueError('The requesting Desktop session changed.')
            return name,local,'text/plain; charset=utf-8'
        self.verified_vault(token)
        presence=self.inventory_presence
        session=(self.scope,token)
        if not (self.online and self.inventory_session==session and presence
                and presence.registered and presence.remote_logs):
            return name,local,'text/plain; charset=utf-8'

        def check_scope():
            self.verified_vault(token)
            if not self.online or self.inventory_presence is not presence:
                raise ValueError('The requesting Desktop session changed.')

        def post(body):
            check_scope()
            return self.remote(REMOTE_LOGS_PATH,json.dumps(body).encode(),'POST',token=token)

        return collect(name,local,presence.device_id,post,check_scope,
                       detailed=self.device_guest.capability is not None)

    def public(self):
        from configuration import Config
        c=Config().values
        try:settings=broker('settings')
        except (OSError,ValueError):settings={'config':c,'core_enabled':False,'core_service':{'state':'unavailable'},'core_settings':{}}
        if not c.get('enabled',{}).get('dashboard'):
            self.observe_server(False,time.monotonic_ns());self.user=None;self.scope=None;self.clear_vault()
        if settings.get('status',{}).get('dashboard',{}).get('color') not in (None,'green'):
            self.observe_server(False,time.monotonic_ns())
        chain,core_error=self.chain_status.read(c,settings)
        connected=chain is not None
        if connected:
            phase='catching_up' if chain['catching_up'] else 'syncing' if chain['updating'] else 'online'
        else:
            phase='starting' if self.chain_status.starting else 'failed' if core_error else 'off'
        reason=self.chain_status.failure_code
        diagnostic=(phase,reason)
        if diagnostic!=getattr(self,'last_core_phase',None):
            from activity_log import event
            detail=' · category='+reason if reason else ''
            if chain is not None:detail+=f' · blocks={chain["blocks"]} · headers={chain["headers"]}'
            event('desktop.core','Core RPC state: '+phase+detail)
            self.last_core_phase=diagnostic
        self.core_connected=connected
        from transport import SSH_FIELDS, fingerprint
        profile=fingerprint(c) if all(key in c for key in SSH_FIELDS) else None
        capability=self.device_guest.capability
        guest_logs=False
        if self.online and capability and capability[0]==profile and not self.user:
            try:guest_logs=bool(self.device_guest.enrolled_device(profile))
            except (OSError,ValueError):pass
        return {'guest_logs':guest_logs,'guest_profile':profile,'core':connected,'chain':chain,'core_error':core_error,'core_starting':self.chain_status.starting,'server':self.online,'logged_in':bool(self.user),'scope':self.scope,'report_revision':self.report_revision,'settings':settings,'version':BUILD_LABEL,'server_release':self.server_release if self.online else None}

def handler(owner):
    desktop=DesktopState(owner)
    class DesktopHandler(Handler):
        def allowed(self,auth=False):
            import hmac
            return hmac.compare_digest(self.headers.get('X-Wallaby-Protected-View',''),owner.view_token) and super().allowed(auth)
        def json_body(self,limit=LIMIT):
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=limit:raise ValueError('Invalid desktop request size.')
            if self.headers.get('Content-Type')!='application/json':raise ValueError('JSON required.')
            return json.loads(self.rfile.read(n))
        def do_GET(self):
            if not self.allowed():return self.reply(403,{'error':'Protected application access denied.'})
            path=urlsplit(self.path).path
            try:
                if path=='/source.zip':return self.reply(200,__import__('desktop_exports').source_zip(),'application/zip')
                if path=='/desktop/api/client-logs':
                    filename,data,kind=desktop.client_log_download(self.headers.get('X-Session-Token'))
                    return self.reply(200,data,kind,filename=filename)
                if path=='/desktop/api/server-logs':
                    from desktop_log_download import checked_server_export
                    if desktop.user:
                        token=self.headers.get('X-Session-Token')
                        desktop.verified_vault(token)
                        code,data=desktop.remote('/api/logs',token=token)
                        desktop.verified_vault(token)
                        if code!=200 or not isinstance(data,bytes):
                            raise ValueError('The Server logs could not be downloaded.')
                    else:
                        data=checked_server_export(desktop.guest_request(GUEST_LOGS,{}))
                    return self.reply(200,data,'text/plain; charset=utf-8',filename='Wallaby_Wallet_Server.log')
                if path=='/desktop/api/bitaroo.sync':
                    return self.reply(*bitaroo_sync_request(desktop,self.headers.get('X-Session-Token')))
                if path=='/desktop/api/state':return self.reply(200,desktop.public())
                if path=='/desktop/api/template-vault.status':
                    return self.reply(200,desktop.verified_vault(self.headers.get('X-Session-Token')).status())
                if path=='/desktop/api/transaction-draft':
                    return self.reply(404,{'error':'Desktop diagrams are kept in the current session.'})
                if path=='/desktop/api/transaction-preview.refresh':
                    return self.reply(200,desktop.refresh_preview(self.headers.get('X-Session-Token')))
                if path=='/desktop/api/fx':return self.reply(200,__import__('desktop_fx').quote())
                if path=='/desktop/api/notices':
                    with owner.lock:
                        owner.configure({});return self.reply(200,owner.state())
                if path=='/desktop/api/credentials':return self.reply(200,desktop.credentials('status',{}))
                if path=='/desktop/api/report':return self.reply(200,broker('report.read',{'scope':desktop.scope}))
                if path.startswith('/wallet-api/'):return self.proxy()
                if path=='/' or path.startswith('/assets/'):
                    relative='index.html' if path=='/' else path.lstrip('/')
                    file=(ROOT/relative).resolve()
                    if not file.is_relative_to(ROOT.resolve()) or not file.is_file():return self.reply(404,{'error':'Installed asset not found.'})
                    mime=mimetypes.guess_type(str(file))[0] or 'application/octet-stream'
                    if file.suffix=='.js':mime='text/javascript'
                    data=file.read_bytes()
                    return self.reply(200,render_home(data) if path=='/' else data,mime)
                if path=='/agent':self.path='/?'+urlsplit(self.path).query
                return super().do_GET()
            except (ValueError,OSError,KeyError) as e:return self.reply(400,{'error':str(e)[:1024]})
        def do_POST(self):
            if not self.allowed():return self.reply(403,{'error':'Protected application access denied.'})
            path=urlsplit(self.path).path
            try:
                if path.startswith('/wallet-api/'):return self.proxy()
                if path.startswith('/desktop/api/'):
                    action=path.removeprefix('/desktop/api/')
                    if action.startswith('template-vault.'):
                        return self.vault_control(action.removeprefix('template-vault.'))
                    if action=='bitaroo.sync':
                        token=self.headers.get('X-Session-Token')
                        desktop.verified_vault(token)
                        return self.reply(*bitaroo_sync_request(desktop,token,self.json_body(BITAROO_LIMIT)))
                    if action.startswith(('bitaroo.','bitaroo-vault.','bitaroo-browser.')):
                        return self.reply(404,{'error':'Legacy Bitaroo browser login is no longer available.'})
                    if action.startswith('salary.'):
                        return self.salary_control(action.removeprefix('salary.'))
                    if action=='transaction-preview.calculate':
                        return self.reply(200,desktop.preview(self.headers.get('X-Session-Token'),self.json_body(128*1024)))
                    if action=='transaction-draft':
                        return self.reply(404,{'error':'Desktop diagrams are kept in the current session.'})
                    if action in ('close-unsigned-review','resume-native-window'):
                        import hmac
                        native=getattr(owner,'view_native_token',None)
                        if not native or not hmac.compare_digest(self.headers.get('X-Wallaby-Native-View',''),native):
                            return self.reply(403,{'error':'Only the native Desktop may close its review.'})
                        if self.json_body(16)!={}:
                            return self.reply(400,{'error':'Invalid close request.'})
                        workflow=desktop.workflow
                        if workflow is not None:
                            desktop.verified_vault(native=True)
                        if action=='resume-native-window':
                            if workflow is not None:
                                workflow.closing=False
                            return self.reply(200,{'resumed':True})
                        from activity_log import event
                        outcome=workflow.close_unsigned() if workflow is not None else 'preserved'
                        event('desktop.transaction',f'Window closed · review={outcome}')
                        return self.reply(200,{'outcome':outcome})
                    if action.startswith('transaction-workflow.'):
                        operation=action.removeprefix('transaction-workflow.')
                        desktop.verified_vault(self.headers.get('X-Session-Token'))
                        if (operation not in ('review','prepare','status','sign','send','cancel','resume','pending','pending.status','pending.cancel','pending.index') or desktop.workflow is None or
                                operation in ('review','prepare','sign','send') and not desktop.workflow_ready):
                            raise ReviewError('A compatible Wallet Server and ready node are required for Desktop transaction review.')
                        body=self.json_body((512 if operation=='review' else 256)*1024)
                        label=desktop.review_label(body.pop('_template',None)) if operation=='review' and isinstance(body,dict) else 'Custom'
                        result=desktop.workflow.dispatch(operation,body,label)
                        if operation in ('cancel','pending.cancel') and result['state']=='cancelled':
                            from activity_log import event
                            event('desktop.transaction','Cancellation confirmed · operation=cancel')
                        return self.reply(200,result)
                    if action.startswith('transaction-preparation.'):
                        operation=action.removeprefix('transaction-preparation.')
                        if operation not in ('review','submit','status','sign','cancel'):
                            raise ReviewError('Unknown Desktop preparation operation.')
                        desktop.verified_vault(self.headers.get('X-Session-Token'))
                        session=desktop.preparation
                        if session is None:
                            raise ReviewError('Sign in to a verified Wallet Server first.')
                        return self.reply(200,session.dispatch(operation,self.json_body(16384)))
                    data=self.json_body()
                    if action in ('wallet-owner.read','wallet-owner.save'):
                        token=self.headers.get('X-Session-Token')
                        desktop.verified_vault(token)
                        expected=set() if action=='wallet-owner.read' else {'owner'}
                        if not isinstance(data,dict) or set(data)!=expected:
                            raise ValueError('Invalid wallet owner preference.')
                        result=broker(action,{'scope':desktop.scope,**data})
                        desktop.verified_vault(token)
                        return self.reply(200,result)
                    if action.startswith('mempool.'):
                        desktop.verified_vault(self.headers.get('X-Session-Token'))
                        expected=set() if action=='mempool.read' else {'txid'}
                        if not isinstance(data,dict) or set(data)!=expected:
                            raise ValueError('Invalid Mempool tracking request.')
                        scope=desktop.scope
                        token=self.headers.get('X-Session-Token')
                        result=broker(action,{'scope':scope,**data})
                        desktop.verified_vault(token)
                        return self.reply(200,result)
                    if action=='logout':return self.reply(200,desktop.logout())
                    if action.startswith('credential.'):
                        if not isinstance(data,dict):raise ValueError('Invalid credential request.')
                        return self.reply(200,desktop.credentials(action.split('.',1)[1],data))
                    if action in ('history.plan','history.start'):
                        from secure_bridge import call as protected
                        if action=='history.plan' and data=={}:
                            return self.reply(200,protected('recovery.plan'))
                        if action=='history.start' and isinstance(data,dict) and set(data)=={'id'} and isinstance(data['id'],str):
                            return self.reply(200,protected('recovery.start',data['id']))
                        raise ValueError('Invalid local history request.')
                    if action=='peer':
                        if not isinstance(data,dict) or set(data)!={'action','data'}:raise ValueError('Invalid peer request.')
                        from secure_bridge import call as protected
                        return self.reply(200,protected('peers.action',data['action'],data['data'],timeout=25))
                    if action=='local':
                        if not isinstance(data,dict) or set(data)!={'action','data'}:raise ValueError('Invalid local wallet request.')
                        kind, payload = data['action'], data['data']
                        if kind in ('mempool.guest.snapshot', 'mempool.guest.transaction'):
                            from desktop_mempool import GuestMempool, transaction
                            from protected_memory import enforce
                            enforce()
                            if desktop.user:
                                raise ValueError('This Mempool operation requires a signed-out Desktop.')
                            snapshot=(kind=='mempool.guest.snapshot' and isinstance(payload,dict)
                                      and set(payload)=={'refresh'} and type(payload['refresh']) is bool)
                            lookup=(kind=='mempool.guest.transaction' and isinstance(payload,dict)
                                    and set(payload)=={'txid'} and isinstance(payload['txid'],str)
                                    and GUEST_TXID.fullmatch(payload['txid']))
                            if not (snapshot or lookup):
                                raise ValueError('Enter a 64-character Bitcoin transaction ID.' if kind.endswith('.transaction')
                                                 else 'Invalid guest Mempool request.')
                            from configuration import Config
                            if Config().values.get('enabled',{}).get('dashboard'):
                                request={'action':'snapshot'} if snapshot else {'action':'track','txid':payload['txid']}
                                result=desktop.guest_request(GUEST_MEMPOOL,request)
                                return self.reply(200,snapshot_result(result) if snapshot else track_result(result,payload['txid']))
                            if not desktop.core_connected:
                                raise ValueError('Connect Wallet Server or local Bitcoin Core in Connections.')
                            with owner.lock:
                                owner.configure({})
                                core = owner.ops.core
                                if not hasattr(desktop, 'guest_mempool'):
                                    desktop.guest_mempool = GuestMempool()
                            if kind == 'mempool.guest.snapshot' and isinstance(payload, dict) and set(payload) == {'refresh'} and type(payload['refresh']) is bool:
                                return self.reply(200, desktop.guest_mempool.snapshot(core, payload['refresh']))
                            if kind == 'mempool.guest.transaction' and isinstance(payload, dict) and set(payload) == {'txid'}:
                                result = transaction(core, payload['txid'])
                                if desktop.user or not desktop.core_connected or core is not owner.ops.core:
                                    raise ValueError('The local Mempool connection changed.')
                                return self.reply(200, result)
                            raise ValueError('Invalid guest Mempool request.')
                        from desktop_local import dispatch
                        with owner.lock:
                            owner.configure({});result=dispatch(owner,data['action'],data['data'])
                        return self.reply(200,result)
                    allowed={'export.report','settings.save','server.tunnel','core.settings','core.configure','core.connect','core.control'}
                    if action not in allowed:raise ValueError('Unsupported desktop control.')
                    if (action=='core.control' and data=='stop' or action=='core.connect' and data is False) and (owner.busy() or owner.archives.loaded or owner.archives.staged):raise ValueError('Finish protected work and unload archival wallets before stopping Core.')
                    if action=='settings.save' and (owner.busy() or owner.archives.loaded or owner.archives.staged):raise ValueError('Finish protected wallet work before changing connection settings.')
                    if action=='settings.save':
                        from configuration import Config
                        old=Config().values
                        if any(key in data and data[key]!=old.get(key) for key in ('hostname','ssh_user','ssh_port','identity_file')):
                            desktop.credentials('forget',{})
                            desktop.device_guest.observe(None,None)
                            desktop.online=False;desktop.user=None;desktop.scope=None;desktop.token=None;desktop.server_id=None;desktop.clear_vault()
                    result=broker(action,data)
                    if action=='server.tunnel' and data is False:
                        desktop.device_guest.observe(None,None)
                        desktop.online=False;desktop.user=None;desktop.scope=None;desktop.token=None;desktop.server_id=None;desktop.clear_vault()
                    return self.reply(200,result)
                return super().do_POST()
            except VaultConflict as e:return self.reply(409,{'error':str(e)})
            except WorkflowUnconfirmed as e:return self.reply(504,{'error':str(e),'unconfirmed':True})
            except WorkflowConflict as e:return self.reply(409,{'error':str(e),'code':e.code,'prepare_refused':e.prepare_refused})
            except (ValueError,OSError,KeyError) as e:return self.reply(400,{'error':str(e)[:1024]})
        def salary_control(self,action):
            token=self.headers.get('X-Session-Token')
            desktop.verified_vault(token)
            value=self.json_body(2*1024*1024)
            if not isinstance(value,dict) or desktop.salary is None:
                raise VaultError('Sign in to the verified salary profile first.')
            salary=desktop.salary
            if action=='load' and value=={}:
                return self.reply(200,salary.load())
            if action in ('start','save','reset') and set(value)=={'revision','inputs'}:
                return self.reply(200,salary.save(action,value['revision'],value['inputs']))
            if action in ('recover','replace') and set(value)=={'revision','confirmed'} and value['confirmed'] is True:
                from wallet_setup import secret_dialog
                previous=secret_dialog('Previous account password for the encrypted salary plan',owner.environment) if action=='recover' else None
                try:
                    return self.reply(200,salary.recover(value['revision'],previous,replace=action=='replace'))
                finally:
                    del previous
            if action=='calculate' and set(value)=={'inputs','context','receivers'}:
                context=value['context']
                if not isinstance(context,dict) or context.get('user',{}).get('id')!=desktop.user['id']:
                    raise VaultError('The salary profile changed. Reopen Salary Builder.')
                from desktop_salary_calculate import calculate
                def preview(plan):
                    desktop.refresh_preview(token)
                    return desktop.preview(token,plan)
                result=calculate(value['inputs'],context,value['receivers'],preview)
                desktop.verified_vault(token)
                return self.reply(200,result)
            raise VaultError('Unsupported Desktop salary operation.')

        def vault_control(self,action):
            token=self.headers.get('X-Session-Token')
            if action in ('recover.prepare','recover.commit'):
                import hmac
                native=getattr(owner,'view_native_token',None)
                if not native or not hmac.compare_digest(self.headers.get('X-Wallaby-Native-View',''),native):
                    return self.reply(403,{'error':'Open recovery in the trusted desktop dialog.'})
                vault=desktop.verified_vault(native=True)
                value=self.json_body(4096)
                if action=='recover.prepare' and value=={}:
                    return self.reply(200,vault.recovery_prepare())
                if action=='recover.commit' and isinstance(value,dict) and set(value)=={'id','wrap'}:
                    return self.reply(200,vault.recovery_commit(value['id'],value['wrap']))
                raise VaultError('Invalid native template recovery request.')
            vault=desktop.verified_vault(token)
            value=self.json_body(16384)
            if action=='activate' and isinstance(value,dict) and set(value)=={'password'}:
                try:
                    vault.activate(value['password'])
                finally:
                    if desktop.salary is not None:
                        try:
                            desktop.salary.activate(value['password'])
                        except (ValueError,OSError):
                            pass
                return self.reply(200,vault.status())
            if action in ('password.begin','password.prove'):
                return self.reply(200,vault.opaque_change(action.split('.')[1],value))
            if action=='password.commit' and isinstance(value,dict) and set(value)=={'id','request','password'}:
                return self.reply(200,vault.change_password(value.pop('password'),value,salary=desktop.salary))
            raise VaultError('Unsupported desktop template operation.')
        def proxy(self):
            path='/api/'+self.path.removeprefix('/wallet-api/');base=urlsplit(path).path;params=parse_qs(urlsplit(path).query);body=None
            if '%' in base or any(part in ('','.','..') for part in base[1:].split('/')):
                return self.reply(400,{'error':'Invalid Wallet Server API route.'})
            if base==GUEST_PATH or base.startswith(GUEST_PATH+'/') or base in (CLIENT_PRESENCE_PATH,REMOTE_LOGS_PATH):
                return self.reply(404,{'error':'Client presence is registered by the protected Desktop process.'})
            if base==CLIENT_LIST_PATH and (self.command!='GET' or bool(urlsplit(path).query)
                    or not desktop.scope or desktop.vault_login!=(desktop.scope,self.headers.get('X-Session-Token'))):
                return self.reply(403,{'error':'Sign in to view the read-only Clients inventory.'})
            if (base=='/api/client/v1/bitaroo' or base.startswith(('/api/client/v1/bitaroo/','/api/bitaroo/'))
                    or any(base.startswith(prefix) for prefix in ('/api/statements/upload/bitaroo','/api/upload/bitaroo'))):
                return self.reply(404,{'error':'Use the protected Bitaroo sync interface.'})
            if any(base==kind or base.startswith(kind+'/') for kind in (VAULT_PATH,DRAFT_PATH,PREP_PATH,FLOW_PATH,PREVIEW_PATH,SALARY_PATH)):
                return self.reply(404,{'error':'Use the protected Desktop storage interface.'})
            if any(base==kind or base.startswith(kind+'/') for kind in (
                    '/api/builder','/api/builders/transaction','/api/transaction','/api/transactions')):
                return self.reply(409,{'error':PREPARE_UNAVAILABLE})
            if self.command=='POST':
                n=int(self.headers.get('Content-Length','0'))
                limit=MAX_WIRE if base.startswith('/api/templates') or base=='/api/salary/template' else LIMIT
                if not 0<=n<=limit:raise ValueError('Wallet upload exceeds its limit.')
                body=self.rfile.read(n)
            token=self.headers.get('X-Session-Token')
            authenticated=bool(desktop.user and token==desktop.token and desktop.scope)
            # A signed-out Desktop may restore only through the exact bootstrap route.
            # The Server independently requires an empty profile for unauthenticated restore.
            bootstrap_restore=(self.command=='POST' and base=='/api/profile/load'
                               and params=={'name':['profile.7z']} and bool(token)
                               and token==desktop.token and not desktop.public_users)
            if self.command=='POST' and not (authenticated or bootstrap_restore) and base not in ('/api/session','/api/auth/info','/api/auth/start','/api/auth/finish','/api/logout'):raise ValueError('Log in first. Create initial accounts through the server web interface.')
            if base=='/api/auth/start':
                value=json.loads(body)
                if value.get('mode')!='login' or set(value)!={'user_id','mode','request'}:raise ValueError('The desktop supports existing-account login only.')
            if base=='/api/salary' or base.startswith('/api/salary/') and base not in ('/api/salary/context','/api/salary/tax-tables'):
                return self.reply(404,{'error':'Salary planning uses the protected Desktop interface.'})
            if base in ('/api/salary/context','/api/salary/tax-tables') and self.command!='GET':
                return self.reply(405,{'error':'Salary calculation inputs are read-only.'})
            if base=='/api/templates' and self.command=='GET':
                ident=params.get('id',[None])[0]
                return self.reply(200,desktop.template_request(token,'read' if ident else 'list',{'id':ident}))
            if base in ('/api/templates/save','/api/templates/delete') and self.command=='POST':
                value=json.loads(body)
                if not isinstance(value,dict):raise VaultError('Invalid transaction template request.')
                return self.reply(200,desktop.template_request(token,base.rsplit('/',1)[1],value))
            if base.startswith('/api/templates'):
                return self.reply(404,{'error':'Unsupported desktop template operation.'})
            if base=='/api/logout':return self.reply(200,desktop.logout())
            if base in ('/api/profile/save','/api/profile/load'):
                passphrases=self.headers.get_all('X-Wallaby-Profile-Passphrase',[])
                if len(passphrases)>1 or passphrases and not (authenticated or bootstrap_restore):
                    return self.reply(403,{'error':'Sign in to use a profile backup passphrase.'})
                code,data=desktop.remote(path,body,self.command,self.headers.get('Content-Type','application/json'),token,
                                         profile_passphrase=passphrases[0] if passphrases else None)
            else:
                code,data=desktop.remote(path,body,self.command,self.headers.get('Content-Type','application/json'),token)
            if code==200 and base=='/api/report' and desktop.scope and isinstance(data,dict) and data.get('financial_year'):
                broker('report.save',{'scope':desktop.scope,'value':data});desktop.report_revision+=1
            if isinstance(data,bytes):return self.reply(code,data,{'/api/profile/save':'application/x-7z-compressed','/api/transaction/psbt':'application/octet-stream','/api/logs':'text/plain'}[base])
            return self.reply(code,data)
    return DesktopHandler
