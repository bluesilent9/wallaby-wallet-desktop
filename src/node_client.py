"""Wallet Server Agent v1 protocol: separate heartbeat, poll and RPC execution loops."""
PROCESS_BUILD='2.0.0~dev150'
from collections import deque
import base64, concurrent.futures, http.client, json, os, re, socket, threading, time, uuid
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote
from agent_rpc import METHODS,clean_json,request,MAX_RESULT_BYTES,PublicDataFailure
from loopback import Connection
from diagnostics import ConnectionFailure,describe
from desktop_version import PACKAGE_VERSION

LIMIT=16*1024*1024+4096
REPLAY_WINDOW=3630 # Longer than the maximum 3,600-second public RPC deadline.
MAX_REPLAY_IDS=65536

def decode(raw):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError('Duplicate JSON key.')
            d[k]=v
        return d
    return json.loads(raw,parse_float=Decimal,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('Invalid number.')))

class HTTPFailure(Exception):
    def __init__(self,status,safe_reason=None):self.status=status;self.safe_reason=safe_reason;super().__init__('HTTP request failed (%d).'%status)

def exchange_http_reason(data):
    """Only exact public protocol errors may cross into diagnostic messages."""
    try:value=decode(data)
    except (ValueError,UnicodeError):return None
    if not isinstance(value,dict):return None
    message=value.get('error')
    if isinstance(message,str) and re.fullmatch(r'Unsupported Agent capabilities: [a-z0-9_]{1,64}(?:, [a-z0-9_]{1,64}){0,15}\. (?:Dashboard|Wallet Server) V1 Build [0-9]{1,5}; Agent [0-9A-Za-z.+~_-]{1,64}\.',message):return 'capabilities'
    return {'Unsupported Agent capabilities.':'capabilities','Update Wallaby Agent to V2 Development Build 13 or later.':'agent_version','Resolve the node identity conflict first.':'identity_conflict','Connection expired. Register again.':'session_expired','No terminal signing denial proof for the pinned device.':'terminal_decline_unpinned'}.get(value.get('error')) if isinstance(value.get('error'),str) else None

def http_json(port,path,body=None,token=None,timeout=30,auth=None,response_limit=LIMIT):
    headers={'Content-Type':'application/json','X-Wallaby-Agent':'1','X-Wallaby-Agent-Version':'2.0.0~dev150','X-Wallaby-Application':'wallet-desktop','X-Wallaby-Application-Version':PACKAGE_VERSION}
    if token:headers['Authorization']='Bearer '+token
    if auth:headers['Authorization']='Basic '+base64.b64encode(auth.encode()).decode()
    raw=None if body is None else json.dumps(body,allow_nan=False,separators=(',',':')).encode()
    conn=Connection(port,timeout=timeout);response=None
    try:
        conn.request('GET' if raw is None else 'POST',path,raw,headers)
        response=conn.getresponse();data=response.read(response_limit+1)
        if len(data)>response_limit:raise PublicDataFailure('response_limit','The local/public HTTP response exceeds the configured transport size limit.',{'boundary':'local_core_http' if auth else 'dashboard_http','limit_bytes':response_limit,'observed_bytes_at_least':len(data)})
        if response.status!=200:
            reason=exchange_http_reason(data) if path=='/agent/v2/exchange' else None
            if path=='/agent/v1/relay':
                try:busy=decode(data).get('error') in ('Relay queue is full. Retry later.','Relay rate limit reached. Retry shortly.','Relay request limit reached. Retry shortly.','Relay byte limit reached. Use the direct connection for bulk data or retry shortly.')
                except (ValueError,UnicodeError,AttributeError):busy=False
                if busy:reason='relay_busy'
            raise HTTPFailure(response.status,reason)
        try:return decode(data)
        except (ValueError,UnicodeError):raise PublicDataFailure('response_json','The service returned invalid JSON data.') from None
    except (http.client.HTTPException,ConnectionResetError,BrokenPipeError) as error:
        from activity_log import event
        category='closed_before_status' if isinstance(error,http.client.RemoteDisconnected) else 'invalid_status_line' if isinstance(error,http.client.BadStatusLine) else 'incomplete_body' if isinstance(error,http.client.IncompleteRead) else 'connection_reset' if isinstance(error,ConnectionResetError) else 'broken_pipe' if isinstance(error,BrokenPipeError) else 'http_protocol'
        endpoint=path if path in ('/agent/v1/health','/agent/v1/register','/agent/v1/heartbeat','/agent/v1/poll','/agent/v1/result','/agent/v1/disconnect','/agent/v1/relay','/agent/v2/exchange') else 'local_rpc' if auth else 'other'
        try: event('http.transport','boundary='+('local_core' if auth else 'wallet_server_tunnel')+' · endpoint='+endpoint+' · category='+category+' · http_status_received='+str(response is not None).lower())
        except (OSError,ValueError):pass
        raise
    finally:
        if response is not None:response.close()
        conn.close()

def protocol_failure(code,message):
    return ConnectionFailure('dashboard',code,'Wallaby Wallet Server protocol error: '+message+' Check that the Wallet Server and Agent Development builds are compatible.')

def adapter_mac():
    candidates=[]
    for p in sorted(Path('/sys/class/net').glob('*')):
        try:
            if p.name=='lo' or (p/'type').read_text().strip()!='1':continue
            value=(p/'address').read_text().strip().lower()
            if re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}',value) and int(value[:2],16)&1==0 and value!='00:00:00:00:00:00':
                candidates.append((not (p/'device').exists(),p.name,value))
        except OSError:continue
    if not candidates:raise ValueError('No stable network adapter MAC found.')
    return sorted(candidates)[0][2]

LOCAL_ROUTER=None
LOCAL_PUBLIC_RPC=None

class Core:
    def __init__(self,config):
        from mempool_snapshot import Snapshot
        self.config=config;self.mempool=Snapshot()
    def call(self,ident,method,params,wallet=None,timeout=30):
        from protected_memory import required,inside
        if required() and not inside():
            from secure_bridge import call
            return call('core.public',ident,method,params,wallet,timeout,timeout=max(timeout+5,40))
        if LOCAL_ROUTER is not None:
            routed=LOCAL_ROUTER.route(self,ident,method,params,wallet,timeout)
            if routed is not None:return routed
        # Read the cookie again on every request: Core rotates it on restart.
        if not self.config['cookie']:raise ConnectionFailure('rpc','cookie_missing','Bitcoin Core RPC cookie was not found. Choose the local .cookie file in Connection settings and save.')
        try:cookie=Path(self.config['cookie']).expanduser().read_text().strip()
        except FileNotFoundError:raise ConnectionFailure('rpc','cookie_missing','The selected Bitcoin Core RPC cookie does not exist. Check the data directory, network and whether Core has restarted with RPC enabled.') from None
        except (PermissionError,IsADirectoryError):raise ConnectionFailure('rpc','cookie_access','The Bitcoin Core cookie cannot be read by this desktop user. Choose the correct .cookie file and check its permissions.') from None
        except UnicodeError:raise ConnectionFailure('rpc','cookie_invalid','The selected file is not a Bitcoin Core text cookie. Choose the correct .cookie file.') from None
        if ':' not in cookie or '\n' in cookie:raise ConnectionFailure('rpc','cookie_invalid','The selected file is not a valid Bitcoin Core RPC cookie. Choose the .cookie file; do not enter its contents.')
        if method=='wallaby_extinct_summary':
            from extinct_history_sync import summary
            request(method,params,wallet)
            value,_=clean_json(summary(self,wallet),MAX_RESULT_BYTES)
            return {'result':value}
        if method=='wallaby_mempool_snapshot':
            if wallet is not None:raise ValueError('Mempool snapshots do not use wallet endpoints.')
            from mempool_stream import fetch
            def capture():return fetch(self.config['rpc_port'],ident,cookie,timeout)
            try:
                from memory_diagnostics import capture_evidence
                with capture_evidence(params in ([], {})) as stats:
                    value=self.mempool.call(params,capture)
                    stats['entries']=value['total']
                    value,_=clean_json(value,MAX_RESULT_BYTES)
                    return {'result':value}
            except Exception as error:raise describe('rpc',error) from None
        path='/' if wallet is None else '/wallet/'+quote(wallet,safe='')
        try:response=http_json(self.config['rpc_port'],path,{'jsonrpc':'2.0','id':ident,'method':method,'params':params},timeout=timeout,auth=cookie)
        except Exception as error:raise describe('rpc',error) from None
        if not isinstance(response,dict) or response.get('id')!=ident:raise ConnectionFailure('rpc','response_id','Bitcoin Core returned an unexpected RPC response ID. Check the local RPC port and service.')
        if response.get('error') is not None:return {'error':response['error']}
        if 'result' not in response:raise ConnectionFailure('rpc','response','Bitcoin Core returned no RPC result. Check the local RPC service and version.')
        value,_=clean_json(response['result'],MAX_RESULT_BYTES)
        if method=='getwalletinfo' and wallet in ('Wallaby Extinct','Extinct','extinct_watch') and isinstance(value,dict) and value.get('walletname')==wallet and value.get('private_keys_enabled') is False:
            from wallet_labels import address_only
            raw=self.call(ident+'-archive-policy' if isinstance(ident,str) else ident,'listdescriptors',[False],wallet,timeout)
            if isinstance(raw.get('result'),dict) and address_only(raw['result']):value['wallaby_extinct']=True
        return {'result':value}
    def ready(self):
        from protected_memory import required,inside
        if required() and not inside():
            from secure_bridge import call
            call('core.health');return
        r=self.call('wallaby-health','getblockchaininfo',[],timeout=5)
        if 'error' in r:
            code=r['error'].get('code') if isinstance(r['error'],dict) else None
            if code==-28:raise ConnectionFailure('rpc','warming_up','Bitcoin Core RPC is still starting or loading the blockchain. Wait for Core to finish; Agent will retry.')
            suffix=f' (RPC code {code})' if type(code) is int else ''
            raise ConnectionFailure('rpc','rpc_error',f'Bitcoin Core rejected its RPC readiness check{suffix}. Check Core’s local debug log.')

class NodeClient:
    def __init__(self,config,port,stop,status):
        self.core=Core(config);self.port=port;self.stop=stop;self.status=status;self.token=None
        self.failed=threading.Event();self.seen=set();self.settled=deque();self.lock=threading.Lock();self.replay_pressure_at=None;self.error=None
        self.pool=concurrent.futures.ThreadPoolExecutor(max_workers=2,thread_name_prefix='core-rpc')
        self.pending=threading.BoundedSemaphore(2);self.threads=[]
    def check_core(self):
        if getattr(self,'planned_core_restart',lambda:False)():return False
        try:self.core.ready();return True
        except Exception as error:
            # The authorised restart may have begun while this health request
            # was in flight. Recheck ownership before declaring a connection loss.
            if getattr(self,'planned_core_restart',lambda:False)():return False
            raise describe('rpc',error) from None
    def post(self,path,body,timeout=30):
        try:return http_json(self.port,'/agent/v1/'+path,body,self.token,timeout)
        except ValueError:raise protocol_failure('json_'+path,'The '+path+' endpoint did not return valid, bounded JSON.') from None
        except Exception as error:raise describe('dashboard',error) from None
    def fail(self,error):
        with self.lock:
            if self.error is not None or self.failed.is_set():return
            self.error=describe('dashboard',error);self.failed.set()
        from activity_log import event
        from node_diagnostics import schedule
        event('node.session','Failed · sequence='+str(getattr(self,'session_sequence',0))+' · stage='+self.error.stage+' · code='+self.error.code+' · observed_rpc_requests='+str(len(self.seen)))
        schedule('session_failed',getattr(self,'diagnostic_workspace',None))
        if getattr(self,'on_failure',None):self.on_failure(self.error)
        self.status('red',str(self.error))
    def consume(self,response):
        if not isinstance(response,dict):raise protocol_failure('response_object','Expected a JSON object.')
        commands=response.get('commands',[])
        if not isinstance(commands,list) or len(commands)>1:raise protocol_failure('command_list','Expected at most one RPC command in this response.')
        for c in commands:
            if not isinstance(c,dict) or set(c)!={'id','kind','method','params','wallet','expires_in_seconds'}:raise protocol_failure('rpc_fields','An RPC command has missing or unexpected fields.')
            ident=c['id']
            if not isinstance(ident,str) or not 1<=len(ident)<=100:raise protocol_failure('rpc_id','An RPC command has an invalid request identifier.')
            expiry=c['expires_in_seconds']
            if type(expiry) not in (int,float,Decimal) or not __import__('math').isfinite(expiry) or not 0<=expiry<=3600:raise protocol_failure('rpc_deadline','An RPC command has an invalid deadline.')
            with self.lock:
                self.prune_settled(time.monotonic())
                if ident in self.seen:continue
                if len(self.seen)>=MAX_REPLAY_IDS:
                    # Backpressure preserves this session and every unresolved ID.
                    now=time.monotonic()
                    if self.replay_pressure_at is None or now-self.replay_pressure_at>=60:
                        from activity_log import event
                        event('node.rpc','Replay tracking full; new public commands deferred · unresolved='+str(len(self.seen)-len(self.settled)))
                        self.replay_pressure_at=now
                    return
                if expiry==0:continue
                # Unacknowledged delivered commands are offered again by Wallet Server.
                # Never block heartbeat/poll behind occupied Core workers.
                if not self.pending.acquire(blocking=False):return
                self.seen.add(ident)
            received=time.monotonic()
            if self.stop.is_set() or self.failed.is_set():self.pending.release();return
            self.pool.submit(self.execute,c,received)
    def prune_settled(self,now):
        # Only a confirmed ACK refusal or confirmed result delivery can expire.
        # Keep uncertain deliveries and in-flight calls for the entire session.
        while self.settled and self.settled[0][0]<=now:
            _,ident=self.settled.popleft();self.seen.discard(ident)
    def settle(self,ident):
        with self.lock:
            self.prune_settled(time.monotonic())
            self.settled.append((time.monotonic()+REPLAY_WINDOW,ident))
    @staticmethod
    def transient(error):
        failure=describe('dashboard',error)
        return failure.stage=='dashboard' and failure.code in ('timeout','transport','io')
    def degraded(self,error,phase):
        failure=describe('dashboard',error)
        from activity_log import event
        event('node.transport','Temporary failure · endpoint='+phase+' · '+failure.code+' · session retained · retry_budget_s=15')
        if getattr(self,'on_degraded',None):self.on_degraded(failure)
    def control_post(self,path,body,timeout=5):
        # Only idempotent heartbeat/poll are retried. ACK/results and Core calls
        # retain their one-attempt semantics when the outcome is uncertain.
        deadline=None
        while not self.stop.is_set() and not self.failed.is_set():
            try:return self.post(path,body,timeout=min(timeout,max(.05,deadline-time.monotonic())) if deadline is not None else timeout)
            except Exception as error:
                if not self.transient(error):raise
                if deadline is None:deadline=time.monotonic()+15;self.degraded(error,path)
                if time.monotonic()>=deadline:raise
                if self.stop.wait(min(.5,max(0,deadline-time.monotonic()))):return {}
        return {}
    def execute(self,c,received):
        try:
            phase='validation';ident=c['id'];expiry=c['expires_in_seconds']
            if not isinstance(expiry,(int,float,Decimal)) or expiry<=0 or expiry>3600:raise protocol_failure('rpc_deadline','An RPC command has an invalid or expired deadline.')
            try:params,_=request(c['method'],c['params'],c['wallet'])
            except ValueError:raise protocol_failure('rpc_scope','The requested RPC method, wallet scope or public parameters were refused by the local read-only policy.') from None
            if c['kind']!='rpc' or self.stop.is_set() or self.failed.is_set() or time.monotonic()-received>=expiry:return
            phase='ack';ack=self.post('ack',{'id':ident})
            if ack.get('execute') is not True:
                if ack.get('execute') is False and ack.get('ok') is True:self.settle(ident)
                return
            # Never retry an acknowledged Core call; a lost response has unknown outcome.
            try:
                from approval_store import Store
                if LOCAL_PUBLIC_RPC is not None:result=LOCAL_PUBLIC_RPC(ident,c['method'],params,c['wallet'],max(1,float(expiry)-(time.monotonic()-received)))
                elif Store().read().get('setup_active') or Store().read().get('active_transfer') or Store().read().get('sync_batch') or Store().read().get('recovery',{}).get('state') in ('starting','stopping','downloading','rescanning'):result={'error':{'code':'synchronisation_busy','message':'Local wallet synchronisation is active. Wallet Server requests are temporarily refused.'}}
                else:result=self.core.call(ident,c['method'],params,c['wallet'],timeout=max(1,float(expiry)-(time.monotonic()-received)))
            except Exception as error:
                failure=describe('rpc',error)
                from activity_log import event
                event('rpc.'+c['method'],'Local public RPC failed · '+failure.code+((' · '+json.dumps(failure.measurements,sort_keys=True)) if getattr(failure,'measurements',None) else ''))
                result={'error':{'code':'local_rpc_'+failure.code,'message':str(failure)+' The acknowledged request was not replayed.','data':{'stage':failure.stage,'category':failure.code,'method':c['method'],**getattr(failure,'measurements',{})}}}
            phase='result';reply=self.post('result',{'id':ident,**result})
            if reply.get('ok') is True:self.settle(ident)
        except Exception as error:
            if self.transient(error):
                self.degraded(error,phase)
                from activity_log import event
                event('rpc.delivery','Uncertain '+phase+' delivery · request retained as seen · no Core call or delivery replayed')
            else:self.fail(error)
        finally:self.pending.release()
    def heartbeat(self):
        while not self.stop.wait(5) and not self.failed.is_set():
            try:
                core_ready=self.check_core()
                if time.monotonic()>=getattr(self,'next_memory_sample',0):
                    from node_diagnostics import schedule
                    schedule('memory_sample',getattr(self,'diagnostic_workspace',None))
                    self.next_memory_sample=time.monotonic()+300
                if self.stop.is_set() or self.failed.is_set():return
                self.consume(self.control_post('heartbeat',{},timeout=5))
                if not self.stop.is_set() and not self.failed.is_set():
                    self.status('green' if core_ready else 'amber','Tunnel, Bitcoin Core and Wallet Server connected.' if core_ready else 'Planned Bitcoin Core restart. Waiting for local RPC; protected workspace retained.')
            except Exception as error:self.fail(error)
    def run(self):
        try:
            while self.check_core() is False:
                if self.stop.wait(.5):return
            if self.stop.is_set():return
            self.status('amber','Local Bitcoin Core RPC connected. Registering with Wallaby Wallet Server…')
            try:mac=adapter_mac()
            except Exception:raise ConnectionFailure('node_identity','adapter','No usable local network adapter identity was found. Check the network interface before registering this node.') from None
            r=self.post('register',{'mac':mac,'hostname':socket.gethostname().split('.')[0],'rpc':{'version':1,'methods':sorted(METHODS)}},timeout=5)
            if self.stop.is_set():return
            if not isinstance(r,dict) or r.get('protocol')!='wallaby-agent' or r.get('version')!=1 or not isinstance(r.get('connection_token'),str) or not r['connection_token']:
                raise ConnectionFailure('dashboard','protocol','Wallet Server registration returned an incompatible Agent protocol or no session token. Check the Wallet Server Agent service/version on port 56443.')
            self.token=r['connection_token'];self.consume(r)
            from client_presence import node_presence
            first_inventory=threading.Event()
            inventory_thread=threading.Thread(target=node_presence,
                args=(self.port,self.token,self.stop,self.failed,mac,first_inventory),daemon=True)
            self.threads.append(inventory_thread);inventory_thread.start()
            from activity_log import event
            event('node.session','Registered · sequence='+str(getattr(self,'session_sequence',0))+' · pid='+str(os.getpid())+' · loaded_build='+__import__('worker_upgrade').VERSION)
            from agent_exchange import Exchange
            exchange=Exchange(self.port,self.token,getattr(self,'store',None))
            exchange.node_id=r.get('node_id')
            exchange.cancelled=lambda:self.stop.is_set() or self.failed.is_set()
            def run_exchange():
                # Give the exact node installation a chance to register before
                # Wallet Server hands off its first signing request.
                first_inventory.wait(10)
                exchange.run(self.failed)
            exchange_thread=threading.Thread(target=run_exchange,daemon=True)
            self.threads.append(exchange_thread);exchange_thread.start()
            self.status('green','Tunnel, Bitcoin Core and Wallet Server connected.')
            thread=threading.Thread(target=self.heartbeat,daemon=True);self.threads.append(thread);thread.start()
            while not self.stop.is_set() and not self.failed.is_set():self.consume(self.control_post('poll',{'wait_seconds':2},timeout=5))
            if self.failed.is_set():raise self.error or ConnectionFailure('dashboard','session','Wallet Server node session ended unexpectedly. Check the Wallet Server Agent service.')
        except Exception as error:
            # Record the first failure before disconnect/late heartbeat callbacks.
            # A session-limit rotation must not be overwritten by its old token's 401.
            self.fail(error)
            raise self.error or describe('dashboard',error) from None
        finally:
            self.failed.set()
            if self.token:
                disconnected=False
                try:self.post('disconnect',{},timeout=2);disconnected=True
                except Exception:pass
                from activity_log import event
                event('node.session','Closed · sequence='+str(getattr(self,'session_sequence',0))+' · disconnect_confirmed='+str(disconnected).lower()+' · stop_requested='+str(self.stop.is_set()).lower())
            self.pool.shutdown(wait=False,cancel_futures=True)
