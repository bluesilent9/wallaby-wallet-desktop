import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from agent_rpc import PublicDataFailure
from mempool_snapshot import Snapshot
from memory_diagnostics import MemoryWatch,headroom,HOST_RESERVE_KIB,PRESSURE_LOG_INTERVAL

class MemoryPressureTests(unittest.TestCase):
    def test_refuse_capture_only_and_keep_previous_snapshot(self):
        snapshot=Snapshot()
        rows={'a'*64:{'vsize':100,'depends':[],'fees':{'modified':'0.0001'}}}
        first=snapshot.call([],lambda:rows)
        watch=MemoryWatch()
        capture=Mock()
        low={'host_available_kib':HOST_RESERVE_KIB-1}
        with patch('memory_diagnostics.headroom',return_value=low),patch('activity_log.event') as event:
            for _ in range(20):
                with self.assertRaises(PublicDataFailure) as ctx:
                    snapshot.call([],capture,watch.guard)
                self.assertEqual(ctx.exception.code,'mempool_memory_pressure')
            page=snapshot.call({'snapshot':first['snapshot'],'offset':0},capture,watch.guard)
            self.assertEqual(page,first)
            self.assertEqual(event.call_count,1)
        capture.assert_not_called()

    def test_normal_or_unavailable_metrics_are_nonblocking(self):
        w=MemoryWatch()
        with patch('memory_diagnostics.headroom',return_value={}),patch('activity_log.event') as event:
            w.guard()
            event.assert_not_called()

    def test_cgroup_budget_and_counter_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); proc=root/'proc'; base=root/'cg'; child=base/'system.slice'/'test.service'
            (proc/'self').mkdir(parents=True);child.mkdir(parents=True)
            (proc/'meminfo').write_text('MemAvailable: 1200000 kB\n')
            (proc/'self/cgroup').write_text('0::/system.slice/test.service\n')
            for p,limit,usage in ((child,10**9,10**7),(child.parent,256*1024*1024,200*1024*1024)):
                (p/'memory.max').write_text(str(limit));(p/'memory.current').write_text(str(usage))
            (child/'memory.events').write_text('oom_kill 4\n')
            values=headroom(proc,base)
        self.assertEqual(values,{'host_available_kib':1200000,'group_available_kib':56*1024,'group_oom_kill':4})
        w=MemoryWatch()
        with patch('activity_log.event') as event:
            w.report(values,'test',force=False,now=0)
            w.report(values,'test',force=True,now=1)
            w.report(values,'test',force=True,now=2)
            w.report({**values,'group_oom_kill':5},'test',now=3)
            w.report({**values,'group_oom_kill':5},'test',now=4)
            self.assertEqual(event.call_count,2)
            self.assertEqual(json.loads(event.call_args.args[1])['reason'],'cgroup_oom_kill')
