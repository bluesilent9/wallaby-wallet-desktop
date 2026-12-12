import io,json,tempfile,time,tracemalloc,unittest
from pathlib import Path
from unittest.mock import patch
from mempool_stream import Reader
from mempool_snapshot import Snapshot,PAGE,TTL
from agent_rpc import PublicDataFailure

def entry(parents=()):return {'vsize':123,'fees':{'modified':'0.00000123'},'depends':list(parents),'unused':'x'*400}
def txid(n):return f'{n:064x}'
def payload(rows,ident='fixture'):return json.dumps({'result':rows,'error':None,'id':ident,'jsonrpc':'2.0'},ensure_ascii=False).encode()
class Tiny(io.BytesIO):
 def read(self,n=-1):return super().read(min(n,7))
class Stream(unittest.TestCase):
 def snapshot(self,raw):return Snapshot().call([],lambda:Reader(Tiny(raw)).entries('fixture'))
 def test_chunk_boundaries_unicode_and_paging_match_existing_protocol(self):
  rows={txid(n):entry((txid(n-1),) if n else ()) for n in range(1005)};rows[txid(1)]['unused']='é🙂'*20
  s=Snapshot();first=s.call([],lambda:Reader(Tiny(payload(rows))).entries('fixture'))
  self.assertEqual(first['total'],1005);self.assertEqual(first['next_offset'],PAGE)
  first['entries'][txid(0)]['depends'].append('mutated')
  again=s.call({'snapshot':first['snapshot'],'offset':0},lambda:None)
  self.assertEqual(again['entries'][txid(0)]['depends'],[])
  last=s.call({'snapshot':first['snapshot'],'offset':PAGE},lambda:None)
  self.assertEqual(len(last['entries']),5);self.assertIsNone(last['next_offset'])
 def test_invalid_footer_never_publishes_partial_capture(self):
  good=payload({txid(0):entry()})
  for raw in (good[:-1],good+b' junk',payload({txid(0):entry()},'wrong'),good.replace(b'"error": null',b'"error": {"code": -1}'),good.replace(b'"id": "fixture"',b'"id": "fixture", "id": "fixture"')):
   s=Snapshot()
   with self.assertRaises(PublicDataFailure):s.call([],lambda:Reader(Tiny(raw)).entries('fixture'))
   self.assertIsNone(s.ident);self.assertFalse(s.rows)
 def test_duplicate_transaction_and_bad_graph_are_refused(self):
  raw=(' {"id":"fixture","result":{"'+txid(0)+'":'+json.dumps(entry())+',"'+txid(0)+'":'+json.dumps(entry())+'}}').encode()
  for data in (raw,payload({txid(0):entry((txid(1),))})):
   with self.assertRaises(PublicDataFailure):self.snapshot(data)
 def test_total_http_limit_and_entry_limit_are_enforced(self):
  raw=payload({txid(0):entry()})
  with self.assertRaises(PublicDataFailure):list(Reader(io.BytesIO(raw),limit=80).entries('fixture'))
  with patch('mempool_stream.VALUE_LIMIT',100):
   with self.assertRaises(PublicDataFailure):list(Reader(io.BytesIO(raw)).entries('fixture'))
 def test_expiry_releases_unused_cache_without_another_capture(self):
  clock=[100.]
  with patch('mempool_snapshot.time.monotonic',new=lambda:clock[0]),patch('activity_log.event'):
   s=Snapshot();s.call([],lambda:{txid(0):entry()});self.assertTrue(s.rows)
   clock[0]+=TTL+1;s.expire();self.assertFalse(s.rows);self.assertIsNone(s.ident)
 def test_capture_failure_explicitly_closes_input(self):
  closed=[]
  def stream():
   try:yield txid(0),{'invalid':True}
   finally:closed.append(True)
  with self.assertRaises(PublicDataFailure):Snapshot().call([],stream)
  self.assertEqual(closed,[True])
 def test_stream_does_not_retain_discarded_verbose_fields(self):
  # The large input exists before tracing. Only parser/projection allocation is
  # measured; captures never retain the verbose Core object or complete body.
  raw=payload({txid(n):entry() for n in range(3000)})
  tracemalloc.start()
  try:
   s=Snapshot();s.call([],lambda:Reader(io.BytesIO(raw)).entries('fixture'));current,peak=tracemalloc.get_traced_memory()
  finally:tracemalloc.stop()
  self.assertLess(peak,len(raw)*2);self.assertLess(current,len(raw));self.assertEqual(len(s.rows),3000)

class MemoryEvidence(unittest.TestCase):
 def test_host_counts_are_numeric_and_never_read_process_arguments(self):
  from memory_diagnostics import host
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);(root/'meminfo').write_text('MemTotal: 10000 kB\nMemAvailable: 2000 kB\nSwapTotal: 3000 kB\nSwapFree: 1000 kB\nPassword: sensitive\n')
   (root/'pressure').mkdir();(root/'pressure/memory').write_text('some avg10=12.34 avg60=2.00 avg300=1.00 total=123\n')
   p=root/'123';p.mkdir();(p/'comm').write_text('bitcoind\n');(p/'statm').write_text('100 20 0');(p/'cmdline').write_text('sensitive-not-to-be-read')
   out=host(root);self.assertEqual(out['MemAvailable_kib'],2000);self.assertEqual(out['same_user_processes']['core']['processes'],1);self.assertNotIn('sensitive',json.dumps(out))

class Soak(unittest.TestCase):
 def test_fourteen_days_of_snapshot_replacements_do_not_accumulate(self):
  import gc
  rows={txid(n):entry() for n in range(80)};raw=payload(rows);clock=[100.]
  s=Snapshot();tracemalloc.start()
  try:
   with patch('mempool_snapshot.time.monotonic',new=lambda:clock[0]),patch('activity_log.event',new=lambda *args:None):
    for _ in range(10):s.call([],lambda:Reader(io.BytesIO(raw)).entries('fixture'))
    gc.collect();start=tracemalloc.get_traced_memory()[0]
    # 1,008 replacements separated by 20 simulated minutes = 14 days.
    for _ in range(1008):
     clock[0]+=1200;s.call([],lambda:Reader(io.BytesIO(raw)).entries('fixture'))
    gc.collect();end=tracemalloc.get_traced_memory()[0]
    self.assertEqual(len(s.rows),80);self.assertLess(end-start,300000)
  finally:tracemalloc.stop()

class ActualCore(unittest.TestCase):
 def test_streamed_capture_matches_real_core_without_wallet_or_network_changes(self):
  from regtest_support import Regtest
  from wallet_ops import rpc
  with patch('activity_log.event',new=lambda *args:None):
   node=Regtest()
   try:
    c=node.core;rpc(c,'createwallet',{'wallet_name':'Memory test miner'});a=rpc(c,'getnewaddress',[],'Memory test miner');rpc(c,'generatetoaddress',[101,a])
    rpc(c,'sendtoaddress',[a,'1'],'Memory test miner')
    expected=rpc(c,'getrawmempool',[True])
    actual=c.call('stream-real-core','wallaby_mempool_snapshot',[])['result']
    self.assertEqual(set(actual['entries']),set(expected));self.assertEqual(actual['total'],len(expected))
    for key,value in actual['entries'].items():
     self.assertEqual(value['vsize'],expected[key]['vsize']);self.assertEqual(value['depends'],expected[key]['depends'])
   finally:node.close()

class ReviewMemory(unittest.TestCase):
 def test_expired_and_withdrawn_psbt_reviews_are_discarded_on_new_review(self):
  from types import SimpleNamespace
  from wallet_ops import WalletOps
  now=time.time();mono=time.monotonic()
  pending={'new':{'state':'pending','proposal':{'kind':'sign_psbt_partial','wallet':'fixture','psbt':'fixture','chain':'regtest'}},'old':{'state':'pending'}}
  ops=WalletOps(None,SimpleNamespace(read=lambda:{'pending':pending}))
  ops.prepared={'old':{'created':now-601,'created_monotonic':mono-601,'psbt':'x'*1000000},'withdrawn':{'created':now,'created_monotonic':mono,'psbt':'x'*1000000}}
  with patch.object(ops,'review',return_value={'inputs':[],'outputs':[]}),patch('policy_refresh_backups.guard'),patch('transaction_requests.intents'),patch('vault_time.for_review',return_value=[]):ops.prepare_request('new')
  self.assertEqual(set(ops.prepared),{'new'})
