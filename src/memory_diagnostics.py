"""Numeric-only host/process memory evidence; never read process arguments or wallets."""
from contextlib import contextmanager
import json,os,re,resource,threading,time
from pathlib import Path
MEM_KEYS={'MemTotal','MemAvailable','SwapTotal','SwapFree'}
PROCESS_NAMES={'bitcoind':'core','bitcoin-qt':'core','ssh':'ssh','QtWebEngineProc':'webengine'}

def host(proc=Path('/proc')):
    out={}
    try:
        for line in (proc/'meminfo').read_text()[:16384].splitlines():
            key,_,value=line.partition(':');m=re.fullmatch(r'\s*([0-9]{1,20}) kB\s*',value)
            if key in MEM_KEYS and m:out[key+'_kib']=int(m[1])
    except OSError:pass
    try:
        for line in (proc/'pressure/memory').read_text()[:2048].splitlines():
            parts=line.split()
            if not parts or parts[0] not in ('some','full'):continue
            values={}
            for part in parts[1:]:
                k,_,v=part.partition('=')
                if k in ('avg10','avg60','avg300') and re.fullmatch(r'[0-9]{1,3}\.[0-9]{2}',v):values[k]=float(v)
                elif k=='total' and v.isdecimal() and len(v)<=20:values[k]=int(v)
            out['pressure_'+parts[0]]=values
    except OSError:pass
    try:
        for line in (proc/'vmstat').read_text()[:32768].splitlines():
            fields=line.split()
            if len(fields)==2 and fields[0] in ('oom_kill','pswpin','pswpout','pgmajfault') and fields[1].isdecimal() and len(fields[1])<=20:out[fields[0]]=int(fields[1])
    except OSError:pass
    totals={};count=0
    try:
        for p in proc.iterdir():
            if not p.name.isdecimal():continue
            count+=1
            if count>4096:out['process_scan_limited']=True;break
            try:
                if p.stat().st_uid!=os.getuid():continue
                kind=PROCESS_NAMES.get((p/'comm').read_text()[:32].strip())
                if not kind:continue
                raw=(p/'statm').read_text()[:256].split()
                if len(raw)<2 or not raw[1].isdecimal() or len(raw[1])>20:continue
                row=totals.setdefault(kind,{'processes':0,'rss_kib':0});row['processes']+=1;row['rss_kib']+=int(raw[1])*os.sysconf('SC_PAGE_SIZE')//1024
            except (OSError,ValueError):continue
    except OSError:pass
    out['same_user_processes']=totals
    return out


# Memory thresholds are for reporting only; never gate RPCs or captures.
MIB = 1024
HOST_RESERVE_KIB = 384 * MIB
GROUP_RESERVE_KIB = 128 * MIB
PRESSURE_LOG_INTERVAL = 3600

def _read_small(path, limit):
    with path.open() as handle:
        return handle.read(limit)

def headroom(proc=Path('/proc'), cgroups=Path('/sys/fs/cgroup')):
    result = {}
    try:
        m = re.search(r'^MemAvailable:\s+([0-9]{1,16}) kB$', _read_small(proc/'meminfo', 8192), re.M)
        if m: result['host_available_kib'] = int(m[1])
    except OSError:
        pass
    try:
        line = next((s[3:] for s in _read_small(proc/'self/cgroup', 4096).splitlines() if s.startswith('0::/')), '')
        base = cgroups.resolve()
        group = (base / line.lstrip('/')).resolve()
        if not line or not group.is_relative_to(base):
            return result
        headrooms = []
        # An ancestor can enforce a lower effective limit than the service.
        for directory in [group, *[p for p in group.parents if p.is_relative_to(base)]]:
            try:
                limit = _read_small(directory/'memory.max', 64).strip()
                current = _read_small(directory/'memory.current', 64).strip()
                if limit.isdecimal() and current.isdecimal():
                    headrooms.append(max(0, (int(limit) - int(current)) // 1024))
            except OSError:
                pass
        if headrooms: result['group_available_kib'] = min(headrooms)
        try:
            for line in _read_small(group/'memory.events', 1024).splitlines():
                key, _, value = line.partition(' ')
                if key in ('oom', 'oom_kill', 'high', 'max') and value.isdecimal():
                    result['group_'+key] = int(value)
        except OSError:
            pass
    except OSError:
        pass
    return result

class MemoryWatch:
    def __init__(self):
        self.lock = threading.Lock()
        self.last = float('-inf')
        self.oom = None

    def report(self, values, reason, force=False, now=None):
        from activity_log import event
        if now is None: now = time.monotonic()
        with self.lock:
            kill = values.get('group_oom_kill')
            new_kill = kill is not None and self.oom is not None and kill > self.oom
            if kill is not None: self.oom = kill
            if not force and not new_kill: return
            if not new_kill and now - self.last < PRESSURE_LOG_INTERVAL: return
            self.last = now
        event('memory.pressure', json.dumps({'reason': 'cgroup_oom_kill' if new_kill else reason, **values}, sort_keys=True))

WATCH = MemoryWatch()

def capture_sample():
    values = headroom()
    try:
        fields = _read_small(Path('/proc/self/statm'), 128).split()
        values['process_rss_kib'] = int(fields[1])*os.sysconf('SC_PAGE_SIZE')//1024
    except (OSError, ValueError, IndexError):
        pass
    values['process_peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return values

def safe_sample():
    try: return capture_sample()
    except Exception: return {}

def low(values):
    return (values.get('host_available_kib', HOST_RESERVE_KIB) < HOST_RESERVE_KIB
            or values.get('group_available_kib', GROUP_RESERVE_KIB) < GROUP_RESERVE_KIB)

def delta(before, after, key):
    return after[key]-before[key] if key in before and key in after else 0

@contextmanager
def capture_evidence(enabled):
    stats = {}
    if not enabled:
        yield stats
        return
    start = time.monotonic()
    before = safe_sample()
    try:
        # Persist the pre-capture warning before starting the allocation; a
        # process killed during a capture cannot produce an after sample.
        if low(before):
            WATCH.report(before, 'mempool_capture_started_under_pressure', force=True)
    except Exception:
        pass
    try:
        yield stats
    finally:
        try:
            after = safe_sample()
            growth = delta(before, after, 'process_rss_kib')
            peak_growth = delta(before, after, 'process_peak_rss_kib')
            available_drop = -delta(before, after, 'host_available_kib')
            new_pressure = low(after) and not low(before)
            significant = (new_pressure or max(growth,peak_growth)>=128*MIB
                           or available_drop>=256*MIB)
            evidence = {**after, **stats, 'elapsed_ms':round((time.monotonic()-start)*1000),
                        'rss_change_kib':growth, 'peak_rss_change_kib':peak_growth,
                        'host_available_drop_kib':available_drop}
            WATCH.report(evidence, 'mempool_capture_memory_change', force=significant)
        except Exception:
            pass
