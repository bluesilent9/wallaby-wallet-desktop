"""Long-lived public RPC sessions retain uncertain calls without routine reconnects."""
import threading,unittest
from unittest.mock import Mock,patch
from node_client import NodeClient,REPLAY_WINDOW

class Inline:
 def submit(self,fn,*args):fn(*args)

class LongSessions(unittest.TestCase):
 def client(self):
  n=NodeClient({'rpc_port':1,'cookie':'/nonexistent-test-cookie'},1,threading.Event(),Mock())
  n.pool.shutdown(wait=True);n.pool=Inline();n.core=Mock();n.fail=Mock();n.degraded=Mock()
  n.core.call.return_value={'result':1}
  def post(path,body,**kw):
   return {'ok':True,'execute':True} if path=='ack' else {'ok':True}
  n.post=Mock(side_effect=post)
  return n
 def command(self,key):
  return {'commands':[{'id':key,'kind':'rpc','method':'getblockcount','params':[],'wallet':None,'expires_in_seconds':30}]}
 def test_twenty_thousand_calls_do_not_reconnect_or_reexecute_duplicates(self):
  n=self.client()
  with patch('node_client.LOCAL_PUBLIC_RPC',None),patch('approval_store.Store') as store:
   store.return_value.read.return_value={}
   for i in range(20000):n.consume(self.command(str(i)))
   n.consume(self.command('0'));n.consume(self.command('19999'))
  self.assertEqual(n.core.call.call_count,20000);n.fail.assert_not_called();self.assertFalse(n.failed.is_set())
 def test_settled_tracking_expires_but_uncertain_ack_or_result_never_does(self):
  n=self.client();clock=[100.]
  with patch('node_client.time.monotonic',side_effect=lambda:clock[0]),patch('approval_store.Store') as store:
   store.return_value.read.return_value={}
   n.consume(self.command('settled'))
   normal=n.post.side_effect
   def lose(path,body,**kw):
    if body['id']=='ack-lost' and path=='ack' or body['id']=='result-lost' and path=='result':raise TimeoutError()
    return normal(path,body,**kw)
   n.post.side_effect=lose
   n.consume(self.command('ack-lost'));n.consume(self.command('result-lost'))
   clock[0]+=REPLAY_WINDOW+1
   n.consume(self.command('new'))
   self.assertNotIn('settled',n.seen)
   calls=n.core.call.call_count
   n.consume(self.command('ack-lost'));n.consume(self.command('result-lost'))
   self.assertEqual(n.core.call.call_count,calls)
   self.assertIn('ack-lost',n.seen);self.assertIn('result-lost',n.seen)
   n.fail.assert_not_called()
 def test_replay_capacity_defers_without_dropping_session_then_recovers(self):
  n=self.client();clock=[100.]
  with patch('node_client.time.monotonic',side_effect=lambda:clock[0]),patch('node_client.MAX_REPLAY_IDS',2),patch('approval_store.Store') as store,patch('activity_log.event'):
   store.return_value.read.return_value={}
   n.consume(self.command('a'));n.consume(self.command('b'));n.consume(self.command('deferred'))
   self.assertEqual(n.core.call.call_count,2);self.assertNotIn('deferred',n.seen)
   clock[0]+=REPLAY_WINDOW+1;n.consume(self.command('deferred'))
   self.assertEqual(n.core.call.call_count,3);self.assertFalse(n.failed.is_set());n.fail.assert_not_called()
 def test_expired_unaccepted_command_is_not_added(self):
  n=self.client();r=self.command('expired');r['commands'][0]['expires_in_seconds']=0;n.consume(r)
  self.assertFalse(n.seen);n.core.call.assert_not_called()

 def test_multiple_days_keep_settled_cache_bounded(self):
  n=self.client();clock=[100.]
  with patch('node_client.time.monotonic',side_effect=lambda:clock[0]),patch('approval_store.Store') as store:
   store.return_value.read.return_value={}
   for i in range(30000):
    clock[0]+=6;n.consume(self.command(str(i)))
   self.assertLess(len(n.seen),610);self.assertEqual(n.core.call.call_count,30000);n.fail.assert_not_called()
