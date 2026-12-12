"""Bounded incremental decoding of Core's public verbose mempool response.

Only this fixed read-only RPC uses streaming. Envelope identity and the complete
JSON body must validate before Snapshot publishes any page. No wallet RPC,
credential or remote transport limit is expanded.
"""
import base64,codecs,json,time
from decimal import Decimal
from agent_rpc import PublicDataFailure
from loopback import Connection
from mempool_snapshot import LOCAL_BYTES
CHUNK=65536
VALUE_LIMIT=8*1024*1024

def invalid():return PublicDataFailure('response_json','Core returned an invalid or incomplete mempool response.')

def pairs(rows):
    out={}
    for key,value in rows:
        if key in out:raise invalid()
        out[key]=value
    return out

class Reader:
    def __init__(self,response,limit=LOCAL_BYTES,before_read=lambda:None):
        self.response=response;self.limit=limit;self.before_read=before_read;self.bytes=0;self.buffer='';self.pos=0;self.eof=False
        self.utf8=codecs.getincrementaldecoder('utf-8')()
        self.decoder=json.JSONDecoder(parse_float=Decimal,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(invalid()))
    def more(self):
        if self.eof:return False
        self.before_read()
        raw=self.response.read(min(CHUNK,self.limit-self.bytes+1));self.bytes+=len(raw)
        if self.bytes>self.limit:raise PublicDataFailure('response_limit','Core mempool response exceeds the local capture limit.',{'boundary':'local_core_http','limit_bytes':self.limit,'observed_bytes_at_least':self.bytes})
        self.eof=not raw
        try:self.buffer=self.buffer[self.pos:]+self.utf8.decode(raw,final=self.eof);self.pos=0
        except UnicodeError:raise invalid() from None
        return not self.eof
    def peek(self):
        while True:
            while self.pos<len(self.buffer) and self.buffer[self.pos] in ' \t\r\n':self.pos+=1
            if self.pos<len(self.buffer):return self.buffer[self.pos]
            if not self.more():return ''
    def take(self,char):
        if self.peek()!=char:raise invalid()
        self.pos+=1
    def value(self):
        if not self.peek():raise invalid()
        while True:
            try:
                value,end=self.decoder.raw_decode(self.buffer,self.pos)
                # A number may continue into the next HTTP chunk. Enforce a
                # delimiter before accepting a decoded scalar.
                if end==len(self.buffer) and not self.eof:
                    if not self.more():continue
                    continue
                if end<len(self.buffer) and self.buffer[end] not in ' \t\r\n,:}]':raise invalid()
                if end-self.pos>VALUE_LIMIT:raise invalid()
                self.pos=end;return value
            except json.JSONDecodeError:
                if len(self.buffer)-self.pos>VALUE_LIMIT or not self.more():raise invalid() from None
    def entries(self,ident):
        self.take('{');seen=set();identity=None;error=None;result=False
        if self.peek()=='}':raise invalid()
        while True:
            key=self.value()
            if not isinstance(key,str) or key not in ('id','result','error','jsonrpc') or key in seen:raise invalid()
            seen.add(key);self.take(':')
            if key=='result':
                self.take('{');result=True
                if self.peek()!='}':
                    while True:
                        txid=self.value();self.take(':');entry=self.value()
                        yield txid,entry
                        if self.peek()!=',':break
                        self.take(',')
                self.take('}')
            else:
                value=self.value()
                if key=='id':identity=value
                elif key=='error':error=value
                elif value!='2.0':raise invalid()
            if self.peek()!=',':break
            self.take(',')
        self.take('}')
        if self.peek():raise invalid()
        if not result or 'id' not in seen or identity!=ident:raise invalid()
        if error is not None:raise PublicDataFailure('mempool_core','Core refused its public mempool snapshot. Check node readiness.')

def fetch(port,ident,cookie,timeout):
    """Yield one verbose entry at a time and always close the local connection."""
    from node_client import HTTPFailure
    conn=Connection(port,timeout=timeout);response=None;deadline=time.monotonic()+timeout
    headers={'Content-Type':'application/json','Authorization':'Basic '+base64.b64encode(cookie.encode()).decode()}
    body=json.dumps({'jsonrpc':'2.0','id':ident,'method':'getrawmempool','params':[True]},separators=(',',':')).encode()
    try:
        conn.request('POST','/',body,headers);response=conn.getresponse()
        if response.status!=200:raise HTTPFailure(response.status)
        def before_read():
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError()
            if conn.sock is not None:conn.sock.settimeout(remaining)
        yield from Reader(response,before_read=before_read).entries(ident)
    finally:
        if response is not None:response.close()
        conn.close()
