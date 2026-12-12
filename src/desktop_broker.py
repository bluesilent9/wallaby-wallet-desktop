"""Public settings/report persistence outside the read-only protected worker.

Only fixed operations and filenames are exposed. This process never sees a
password, RPC cookie contents, signing request, wallet bytes or private key.
"""
import contextlib,fcntl,json,os,re,secrets,socket,socketserver,struct,sys,tempfile,threading,time
from pathlib import Path
# systemd launches this entrypoint with -I: add only the installed source directory.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from desktop_version import PACKAGE_VERSION as VERSION
LIMIT=64*1024*1024

def location():return Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))/'wallaby-wallet-desktop/broker.sock'
def data_root():return Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'wallaby-wallet-desktop'

def receive(channel,n):
    result=bytearray()
    while len(result)<n:
        part=channel.recv(min(n-len(result),65536))
        if not part:raise ValueError('Local desktop storage disconnected.')
        result.extend(part)
    return bytes(result)

def call(action,data=None):
    raw=json.dumps({'action':action,'data':data},allow_nan=False).encode()
    if len(raw)>LIMIT:raise ValueError('Local desktop data exceeds its size limit.')
    with socket.socket(socket.AF_UNIX) as c:
        c.settimeout(620 if action.startswith('export.') or action in ('session.shutdown','session.finalize-shutdown','session.close') else 35);c.connect(str(location()));pid,uid,gid=struct.unpack('3i',c.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        if uid!=os.getuid():raise ValueError('Unexpected desktop storage owner.')
        c.sendall(struct.pack('!I',len(raw))+raw);size=struct.unpack('!I',receive(c,4))[0]
        if not 0<size<=LIMIT:raise ValueError('Invalid desktop storage response.')
        reply=json.loads(receive(c,size))
    if 'error' in reply:raise ValueError(reply['error'])
    return reply['result']

def atomic(path,value):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,temp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'w') as f:json.dump(value,f,ensure_ascii=True,allow_nan=False);f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)

def scoped(data):
    scope=data.get('scope')
    if not isinstance(scope,str) or not re.fullmatch('[0-9a-f]{64}/[0-9a-f]{32}',scope):raise ValueError('Log in to a verified server account first.')
    return data_root()/scope

class Broker:
    def __init__(self):
        self.lock=threading.RLock()
        self.session_active=False
        self.core_retry_at=0
        self.core_queued_until=0
        self.core_error=''
        self.shutdown_progress={}
    def dispatch(self,action,data):
        if action=='identity.client-proof':
            from client_presence import installation_proof
            return installation_proof(data,data_root()/'client-inventory')
        if action in ('guest-device.read', 'guest-device.save'):
            from desktop_device_guest import DEVICE
            saving = action == 'guest-device.save'
            fields = {'profile', 'device_id'} if saving else {'profile'}
            if (not isinstance(data, dict) or set(data) != fields
                    or not isinstance(data['profile'], str) or not re.fullmatch(r'[a-f0-9]{64}', data['profile'])):
                raise ValueError('Invalid Desktop device profile.')
            path = data_root() / 'guest-device' / (data['profile'] + '.json')
            with self.lock:
                if saving:
                    device = data['device_id']
                    if not isinstance(device, str) or not DEVICE.fullmatch(device):
                        raise ValueError('Invalid registered Desktop device.')
                    atomic(path, {'device_id': device})
                    return {}
                try:
                    return json.loads(path.read_text()) if path.stat().st_size <= 256 else {}
                except (FileNotFoundError, ValueError):
                    return {}
        if action=='session.shutdown-progress':return dict(self.shutdown_progress)
        if action=='health':return {'version':VERSION}
        if action=='export.client_logs':
            from node_diagnostics import export_text
            return {'text':export_text()}
        from configuration import Config
        from desktop_core_service import status,configure,control
        with self.lock:
            if action=='export.save':
                import base64
                from desktop_exports import save
                if not isinstance(data,dict) or set(data)!={'filename','base64'}:raise ValueError('Invalid public export.')
                return save(data['filename'],base64.b64decode(data['base64'],validate=True))
            if action=='export.report':
                from desktop_exports import save,report_html
                report=data.get('report');return save('Wallaby_Wallet_'+str(report.get('financial_year','')).replace('/','-')+'.html',report_html(report))
            if action=='settings':
                from desktop_core_service import settings as core_defaults
                c=Config()
                core_settings=core_defaults(data_root()/'core-service.json',c.values.get('cookie'))
                from desktop_connections import preferences
                desired=preferences()
                from runtime import read_status
                service=status()
                if self.session_active and desired['core_enabled'] and not service['active'] and time.monotonic()>=self.core_retry_at:
                    from desktop_connections import core
                    self.core_retry_at=time.monotonic()+60
                    try:
                        service=core(True,False);self.core_error=''
                        self.core_queued_until=time.monotonic()+8
                    except (ValueError,OSError,RuntimeError) as error:self.core_error=str(error)
                return {'core_error':self.core_error,'core_launch_queued':service.get('state')=='inactive' and time.monotonic()<self.core_queued_until,'config':c.values,'status':{key:read_status(key) for key in ('server','dashboard','node')},**desired,'core_service':service,'core_settings':core_settings}
            if action=='settings.save':
                allowed={'hostname','ssh_user','ssh_port','identity_file','cookie','rpc_port'}
                if not isinstance(data,dict) or not set(data)<=allowed:raise ValueError('Invalid connection fields.')
                c=Config();v={**c.values,**data};c.save(v)
                return {'saved':True}
            if action=='session.finalize-shutdown':
                if self.session_active or self.shutdown_progress!={'server':'off','core':'off'}:
                    raise ValueError('Finish disconnecting both services before closing.')
                from secure_bridge import stop
                stop()
                return {'closed':True}
            if action=='session.shutdown':
                from desktop_connections import shutdown
                self.session_active=False
                def progress(service,phase):self.shutdown_progress={**self.shutdown_progress,service:phase}
                self.shutdown_progress={}
                try:return shutdown(progress,stop_workspace=False)
                except (ValueError,OSError,RuntimeError):
                    # A sealed workspace can retry shutdown without restarting Core.
                    try:
                        from secure_bridge import call as protected
                        self.session_active=protected('service_status',timeout=3).get('closing') is False
                    except (ValueError,OSError):pass
                    raise
            if action in ('session.open','session.close'):
                from desktop_connections import open_session,close_session
                self.session_active=action=='session.open'
                self.core_retry_at=time.monotonic()+60
                if not self.session_active:return close_session()
                result=open_session();self.core_error=result['errors'].get('core','')
                self.core_queued_until=time.monotonic()+8 if not self.core_error else 0
                return result
            if action=='server.tunnel':
                from desktop_connections import server
                return server(data)
            if action=='core.connect':
                from desktop_connections import core
                self.core_retry_at=time.monotonic()+60
                self.core_queued_until=0
                try:
                    result=core(data)
                    self.core_error=''
                    self.core_queued_until=time.monotonic()+8 if data is True else 0
                    return result
                except (ValueError,OSError,RuntimeError) as error:self.core_error=str(error);raise
            if action=='core.settings':
                if not isinstance(data,dict) or set(data)!={'executable','datadir','cookie','rpc_port'}:raise ValueError('Invalid Core settings.')
                from desktop_connections import preferences
                if preferences()['core_enabled']:raise ValueError('Switch Bitcoin Core off before editing its settings.')
                c=Config();v={**c.values,**{key:data[key] for key in ('cookie','rpc_port')}}
                c.validate(v)
                value=configure({key:data[key] for key in ('executable','datadir')})
                c.save(v);atomic(data_root()/'core-service.json',value)
                return value
            if action=='core.configure':
                value=configure(data);atomic(data_root()/'core-service.json',value);return value
            if action=='core.control':
                if data=='stop':
                    from secure_bridge import call as worker
                    state=worker('service_status',timeout=8)
                    if state.get('busy') or state.get('status_pending'):raise ValueError('Finish protected wallet work before stopping Bitcoin Core.')
                from desktop_connections import core
                return core(data=='start') if data in ('start','stop') else control(data)
            if action in ('workflow.read','workflow.write','workflow.key'):
                from desktop_drafts import checked_record, revision_number
                from desktop_storage_lock import storage_lock
                root=scoped(data)
                path=root/'transaction-workflow-v2.json'
                with storage_lock(root/'transaction-workflow-v2.cfg'):
                    current=checked_record(json.loads(path.read_text()) if path.exists() else {'revision':0,'draft':None})
                    if action=='workflow.read':return current
                    if action=='workflow.key':
                        from desktop_vault import encode
                        key=root/'transaction-workflow-device-key-v2.json'
                        if not key.exists():
                            if data.get('create') is not True or current['draft'] is not None:
                                raise ValueError('The device transaction continuation key is unavailable.')
                            atomic(key,encode(secrets.token_bytes(32)))
                        return {'key':json.loads(key.read_text())}
                    expected=revision_number(data.get('expected_revision'))
                    if expected!=current['revision']:return {'conflict':True}
                    updated=checked_record({'revision':expected+1,'draft':data['draft']})
                    atomic(path,updated)
                    return updated
            if action in ('draft.read','draft.key','draft.write'):
                from desktop_drafts import checked_record, revision_number
                from desktop_storage_lock import storage_lock
                from desktop_vault import encode
                root=scoped(data)
                path=root/'transaction-draft-v1.json'
                key=root/'transaction-draft-device-key-v1.json'
                with storage_lock(root/'transaction-draft-v1.cfg'):
                    current=checked_record(json.loads(path.read_text()) if path.exists() else {'revision':0,'draft':None})
                    if action=='draft.read':return current
                    if action=='draft.key':
                        if not key.exists():
                            if data.get('create') is not True or current['draft'] is not None:
                                raise ValueError('The local Desktop draft key is unavailable. The draft was left unchanged.')
                            atomic(key,encode(secrets.token_bytes(32)))
                        return {'key':json.loads(key.read_text())}
                    expected=revision_number(data.get('expected_revision'))
                    if expected!=current['revision']:return {'conflict':True}
                    updated=checked_record({'revision':expected+1,'draft':data['draft']})
                    atomic(path,updated)
                    return updated
            if action.startswith('templates.'):
                from desktop_templates import TemplateStore
                root=scoped(data);store=TemplateStore(root/'client.cfg');root.mkdir(parents=True,exist_ok=True,mode=0o700)
                if action=='templates.list':return {'templates':store.listing()}
                if action=='templates.read':return store.read(data.get('id'))
                if action=='templates.save':return store.save(data.get('value'))
                if action=='templates.delete':store.delete(data.get('id'),data.get('revision'));return {'deleted':True}
            if action in ('wallet-owner.read','wallet-owner.save'):
                path=scoped(data)/'wallet-owner.json'
                if action=='wallet-owner.read':
                    return {'owner':json.loads(path.read_text()) if path.exists() else 'all'}
                owner=data.get('owner')
                if not isinstance(owner,str) or not 0<len(owner)<=128 or any(ord(c)<32 for c in owner):
                    raise ValueError('Invalid wallet owner preference.')
                atomic(path,owner)
                return {'saved':True}
            if action in ('mempool.read','mempool.pending','mempool.confirmed'):
                path=scoped(data)/'mempool-pending.json'
                saved=json.loads(path.read_text()) if path.exists() else None
                if saved is not None and (not isinstance(saved,str) or not re.fullmatch('[0-9a-f]{64}',saved)):
                    raise ValueError('Invalid saved Mempool transaction.')
                if action=='mempool.read':
                    return {'txid':saved}
                txid=data.get('txid')
                if not isinstance(txid,str) or not re.fullmatch('[0-9a-f]{64}',txid):
                    raise ValueError('Invalid Mempool transaction ID.')
                if action=='mempool.pending':
                    atomic(path,txid)
                elif txid==saved:
                    atomic(path,None)
                return {'saved':True}
            if action in ('report.read','report.save'):
                if action=='report.read' and not data.get('scope'):
                    pointer=data_root()/'last-report-scope.json'
                    if not pointer.exists():return None
                    data={'scope':json.loads(pointer.read_text())}
                path=scoped(data)/'latest-cgt.json'
                if action=='report.read':return json.loads(path.read_text()) if path.exists() else None
                value=data.get('value')
                if not isinstance(value,dict) or not value.get('financial_year') or not isinstance(value.get('events',[]),list):raise ValueError('Invalid completed CGT report.')
                from agent_rpc import PRIVATE
                if PRIVATE.search(json.dumps(value)):raise ValueError('Private key material cannot be stored in the CGT cache.')
                atomic(path,value);atomic(data_root()/'last-report-scope.json',data['scope']);return {'saved':True}
            raise ValueError('Unsupported desktop storage operation.')

def main():
    path=location();path.parent.mkdir(parents=True,exist_ok=True,mode=0o700);os.chmod(path.parent,0o700)
    lock=(path.parent/'broker.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:return
    path.unlink(missing_ok=True);broker=Broker()
    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.settimeout(620)
            _,uid,_=struct.unpack('3i',self.request.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            if uid!=os.getuid():return
            try:
                size=struct.unpack('!I',receive(self.request,4))[0]
                if not 0<size<=LIMIT:raise ValueError('Invalid desktop storage request.')
                body=json.loads(receive(self.request,size))
                if set(body)!={'action','data'}:raise ValueError('Invalid desktop storage request.')
                result={'result':broker.dispatch(body['action'],body['data'])}
            except (ValueError,OSError,RuntimeError) as error:result={'error':str(error)[:1024] or 'Desktop settings or local storage operation failed.'}
            raw=json.dumps(result,allow_nan=False).encode();self.request.sendall(struct.pack('!I',len(raw))+raw)
    class Server(socketserver.ThreadingUnixStreamServer):daemon_threads=True
    with Server(str(path),Handler) as server:
        os.chmod(path,0o600);server.serve_forever()

if __name__=='__main__':main()
