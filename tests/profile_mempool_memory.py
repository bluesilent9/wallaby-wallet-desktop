"""Synthetic public mempool allocation comparison, run each mode separately.

Usage: profile_mempool_memory.py MODE FIXTURE. Not a wallet/RPC tool.
"""
import gc,json,resource,sys,time,tracemalloc
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from mempool_snapshot import Snapshot
from mempool_stream import Reader
mode,path=sys.argv[1:]
tracemalloc.start();start=time.monotonic()
if mode=='stream':
 with Path(path).open('rb') as source:cache=Snapshot();cache.call([],lambda:Reader(source).entries('fixture'))
 count=len(cache.rows)
elif mode=='previous':
 raw=json.loads(Path(path).read_bytes())['result']
 rows=[]
 for txid,entry in raw.items():rows.append((txid,{'vsize':entry['vsize'],'fees':{'modified':str(entry['fees']['modified'])},'depends':list(entry['depends'])}))
 known=set(raw)
 if any(parent not in known for _,entry in rows for parent in entry['depends']):raise ValueError('Bad fixture')
 cache=sorted(rows);count=len(cache)
 del raw,known,rows
else:raise ValueError('Unsupported profiling mode')
gc.collect();current,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
print(json.dumps({'mode':mode,'transactions':count,'retained_traced_bytes':current,'peak_traced_bytes':peak,'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'seconds':round(time.monotonic()-start,3)}))
