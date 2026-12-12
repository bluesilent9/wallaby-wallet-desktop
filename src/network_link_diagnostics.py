"""Collect coarse local link state for SSH incident correlation."""
import datetime
import os
import subprocess
import time

from activity_log import event


def link_state():
    try:
        result = subprocess.run(
            ['/usr/bin/nmcli', '-t', '-f', 'TYPE,STATE', 'device', 'status'],
            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            stdout=subprocess.PIPE, timeout=0.8, check=True,
            env={**os.environ, 'LC_ALL': 'C'})
    except (OSError, subprocess.SubprocessError):
        return 'unknown'
    if len(result.stdout) > 8192:
        return 'unknown'
    rows = [row.partition(':') for row in result.stdout.decode('ascii', errors='replace').splitlines()]
    connected = {'connected', 'connected (externally)'}
    wifi = [state for kind, sep, state in rows if sep and kind == 'wifi']
    other = any(kind in ('ethernet', 'bridge', 'bond', 'wwan', 'vlan', 'wireguard')
                and state in connected for kind, sep, state in rows if sep)
    if any(state in connected for state in wifi):
        return 'wifi_connected_with_other_link' if other else 'wifi_connected'
    if other:
        return 'wired_or_other'
    down = {'disconnected', 'unavailable'}
    if wifi and all(state in down for state in wifi):
        return 'wifi_down'
    return 'unknown'


class LinkDiagnostics:
    def __init__(self, sample=link_state, log=event, clock=time.monotonic):
        self.sample = sample
        self.log = log
        self.clock = clock
        self.next_sample = 0
        self.last = None
        self.transition = None

    def poll(self, force=False):
        now = self.clock()
        if not force and now < self.next_sample:
            return
        self.next_sample = now + 5
        current = self.sample()
        before, self.last = self.last, current
        if before and before != current:
            utc = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            self.transition = (now, utc, before, current)
            self.log('ssh.link', f'Local link changed · from={before} · to={current}')

    def ssh(self, state):
        self.poll(force=True)
        message = f'Wallet Server SSH {state} · local_link={self.last}'
        if self.transition and self.clock() - self.transition[0] <= 30:
            _, utc, before, after = self.transition
            message += f' · recent_link_transition_utc={utc} · from={before} · to={after}'
        self.log('ssh.link', message)
