import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from mempool_snapshot import Snapshot
from memory_diagnostics import MemoryWatch, capture_evidence, headroom, HOST_RESERVE_KIB

class MemoryPressureTests(unittest.TestCase):
    def test_low_memory_reports_but_never_blocks_fresh_capture(self):
        rows={'a'*64:{'vsize':100,'depends':[],'fees':{'modified':'0.0001'}}}
        watch=MemoryWatch()
        low={'host_available_kib':HOST_RESERVE_KIB-1}
        with patch('memory_diagnostics.capture_sample',return_value=low), patch('memory_diagnostics.WATCH',watch), patch('activity_log.event') as event:
            for _ in range(20):
                with capture_evidence(True) as stats:
                    reply=Snapshot().call([],lambda:rows)
                    stats['entries']=reply['total']
                    self.assertEqual(reply['entries'],rows)
            evidence=[x for x in event.call_args_list if x.args[0]=='memory.pressure']
            self.assertEqual(len(evidence),1)
            self.assertEqual(json.loads(evidence[0].args[1])['reason'],'mempool_capture_started_under_pressure')

    def test_sampling_failure_and_normal_pages_are_nonblocking(self):
        with patch('memory_diagnostics.capture_sample',side_effect=OSError) as sample:
            with capture_evidence(False): pass
            sample.assert_not_called()
            with capture_evidence(True): self.assertTrue(True)
            self.assertEqual(sample.call_count,2)

    def test_operation_error_is_preserved(self):
        with patch('memory_diagnostics.capture_sample',return_value={}),self.assertRaisesRegex(ValueError,'fixture'):
            with capture_evidence(True): raise ValueError('fixture')

    def test_cgroup_budget_and_counter_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);proc=root/'proc';base=root/'cg';child=base/'system.slice'/'test.service'
            (proc/'self').mkdir(parents=True);child.mkdir(parents=True)
            (proc/'meminfo').write_text('MemAvailable: 1200000 kB\n')
            (proc/'self/cgroup').write_text('0::/system.slice/test.service\n')
            for p,limit,usage in ((child,10**9,10**7),(child.parent,256*1024*1024,200*1024*1024)):
                (p/'memory.max').write_text(str(limit));(p/'memory.current').write_text(str(usage))
            (child/'memory.events').write_text('oom 6\noom_kill 4\n')
            values=headroom(proc,base)
        self.assertEqual(values,{'host_available_kib':1200000,'group_available_kib':56*1024,'group_oom':6,'group_oom_kill':4})
        w=MemoryWatch()
        with patch('activity_log.event') as event:
            w.report(values,'test',force=False,now=0)
            w.report(values,'test',force=True,now=1)
            w.report(values,'test',force=True,now=2)
            w.report({**values,'group_oom_kill':5},'test',now=3)
            w.report({**values,'group_oom_kill':5},'test',now=4)
            self.assertEqual(event.call_count,2)
            self.assertEqual(json.loads(event.call_args.args[1])['reason'],'cgroup_oom_kill')
