"""Desktop lifetime and upgrade regressions for the real monitor poll path."""
from desktop_version import PACKAGE_VERSION
import contextlib,json,os,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from node_lifecycle import Lifecycle

class DesktopLifecycle(unittest.TestCase):
 def poll(self,state,sharing=False):
  lifecycle=Lifecycle();lifecycle.clean=Mock()
  with tempfile.TemporaryDirectory() as folder, \
       patch('protected_memory.required',return_value=True), \
       patch('node_lifecycle.control_lock',return_value=contextlib.nullcontext(True)), \
       patch('configuration.Config',return_value=SimpleNamespace(values={'enabled':{'node':sharing}})), \
       patch('runtime.runtime_dir',return_value=Path(folder)), \
       patch('runtime.apply_config') as apply,patch('runtime.write_status'), \
       patch('secure_bridge.call',return_value={'protected':{'running':True},'busy':False,**state}):
   lifecycle.poll()
   if lifecycle.thread:lifecycle.thread.join(2)
   return lifecycle.clean.call_count,apply.call_count
 def test_open_desktop_survives_without_node_sharing_and_with_no_connections(self):
  for sharing in (False,True):
   with self.subTest(sharing=sharing):
    self.assertEqual(self.poll({'desktop_mode':True,'window_required':True,'viewer_open':True,'connected':False},sharing),(0,0))
 def test_worker_public_status_keeps_desktop_alive_until_viewer_exits(self):
  from secure_worker import Workspace
  worker=Workspace.__new__(Workspace)
  worker.store=Mock();worker.store.read.return_value={'pending':{},'outbox':{}}
  worker.archives=SimpleNamespace(loaded={},staged={});worker.busy=lambda:False
  worker.node_status={'color':'red'};worker.desktop_mode=True;worker.window_required=True
  worker.setup=SimpleNamespace(sessions={},burner=SimpleNamespace(state=lambda:{}),own_identity=lambda:{})
  worker.transfer=SimpleNamespace(state=lambda:{})
  viewer=Mock();viewer.poll.return_value=None;worker.viewers=[viewer]
  self.assertEqual(self.poll(worker.service_status()),(0,0))
  viewer.poll.return_value=0
  self.assertEqual(self.poll(worker.service_status()),(1,0))
 def test_monitor_leaves_visible_desktop_to_its_shutdown_coordinator(self):
  self.assertEqual(self.poll({'desktop_mode':True,'window_required':True,'viewer_open':True,'closing':True}),(0,0))
 def test_monitor_does_not_clean_worker_before_first_window_opens(self):
  self.assertEqual(self.poll({'window_required':False,'viewer_open':False}),(0,0))
 def test_closed_desktop_still_runs_safe_cleanup_and_disables_sharing(self):
  for sharing in (False,True):
   with self.subTest(sharing=sharing):
    self.assertEqual(self.poll({'desktop_mode':True,'window_required':True,'viewer_open':False},sharing),(1,int(sharing)))
 def test_unfinished_work_is_retained_after_desktop_closes(self):
  self.assertEqual(self.poll({'desktop_mode':True,'window_required':True,'viewer_open':False,'busy':True}),(0,0))
 def test_legacy_agent_still_cleans_when_node_is_disabled(self):
  self.assertEqual(self.poll({'window_required':True,'viewer_open':True}),(1,0))
 def test_expired_recovery_still_cleans(self):
  self.assertEqual(self.poll({'desktop_mode':True,'window_required':True,'viewer_open':True,'recovery':{'expired':True}}),(1,0))
 def test_launcher_refreshes_old_monitor_and_reuses_current_monitor(self):
  import runtime
  with tempfile.TemporaryDirectory() as folder,patch('runtime.runtime_dir',return_value=Path(folder)),patch('runtime.ctl') as ctl:
   marker=Path(folder)/'monitor-build.json'
   for version,action in ((None,'restart'),('2.0.0~dev104','restart'),(runtime.PROCESS_BUILD,'start')):
    if version:marker.write_text(json.dumps({'version':version}))
    ctl.reset_mock();runtime.ensure_current_monitor()
    self.assertEqual([call.args for call in ctl.call_args_list],[('daemon-reload',),(action,'wallaby-agent-monitor.service')])
 def test_startup_refreshes_monitor_before_starting_protected_worker(self):
  import desktop_start
  events=[]
  with patch.dict(os.environ),patch('runtime.ensure_current_monitor',side_effect=lambda:events.append('monitor')), \
       patch('desktop_start.subprocess.run'),patch('desktop_broker.call',side_effect=lambda action:events.append(action) if action=='session.open' else {'version':PACKAGE_VERSION}), \
       patch('secure_bridge.start',side_effect=lambda **kw:events.append(('worker',kw))), \
       patch('secure_bridge.call',side_effect=lambda *args:events.append(args)),patch('sys.argv',['wallaby-wallet-desktop']):
   desktop_start.main()
  self.assertEqual(events,['monitor',('worker',{'require_core':False}),('ui.open','desktop'),'session.open'])
