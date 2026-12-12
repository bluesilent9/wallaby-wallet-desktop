"""User-owned Core service. No shell, sudo, remote paths or automatic stop of foreign Core."""
import json,os,shutil,subprocess,time
from pathlib import Path

UNIT='wallaby-wallet-bitcoin.service'

def run(*args):
    result=subprocess.run(['systemctl','--user',*args],capture_output=True,text=True,timeout=25)
    if result.returncode:raise ValueError('Bitcoin Core service control failed. Check the user service journal and your desktop systemd session.')
    return result.stdout.strip()

def validate(data):
    if not isinstance(data,dict) or set(data)!={'executable','datadir'}:raise ValueError('Choose a Bitcoin executable and data directory.')
    for key in ('executable','datadir'):
        value=data[key]
        if not isinstance(value,str) or not value or any(ord(c)<32 for c in value) or not Path(value).is_absolute():raise ValueError('Choose absolute Bitcoin executable and data-directory paths.')
    binary=Path(data['executable'])
    if not binary.is_file() or not os.access(binary,os.X_OK) or binary.name not in ('bitcoind','bitcoin-core.daemon'):raise ValueError('Choose an installed Bitcoin Core daemon (bitcoind or bitcoin-core.daemon).')
    directory=Path(data['datadir']).expanduser().resolve()
    if not directory.is_dir() or directory.stat().st_uid!=os.getuid():raise ValueError('Choose an existing Bitcoin data directory owned by this desktop user.')
    return {'executable':str(binary),'datadir':str(directory)}

def settings(path, cookie=None):
    if not cookie and not path.exists():
        from configuration import discover_cookie
        cookie = discover_cookie()
    directory = Path(cookie).parent if cookie else Path.home() / '.bitcoin'
    if directory.name in ('regtest','signet','testnet3','testnet4'):
        directory = directory.parent
    binary = shutil.which('bitcoind') or ('/snap/bin/bitcoin-core.daemon'
        if Path('/snap/bin/bitcoin-core.daemon').exists() else '/usr/bin/bitcoind')
    defaults = {'executable': binary, 'datadir': str(directory)}
    saved = json.loads(path.read_text()) if path.exists() else {}
    return {key: saved.get(key) or default for key, default in defaults.items()}


def quote(value):
    # systemd ExecStart quoting is not shell quoting. Escape specifiers as well.
    return '"'+value.replace('\\','\\\\').replace('"','\\"').replace('%','%%')+'"'

def unit_text(data):
    data=validate(data);args=[data['executable'],'-datadir='+data['datadir'],'-server=1','-daemon=0','-daemonwait=0']
    return '[Unit]\nDescription=Wallaby Wallet Bitcoin Core\nAfter=network.target\n\n[Service]\nType=exec\nExecStart='+' '.join(map(quote,args))+'\nRestart=no\nTimeoutStopSec=300\nKillSignal=SIGTERM\nUMask=0077\nLimitCORE=0\nCoredumpFilter=0x0\nMemoryAccounting=yes\nMemorySwapMax=0\nMemoryZSwapMax=0\nMemoryZSwapWriteback=no\n'

def configure(data):
    data=validate(data)
    if status()['active']:raise ValueError('Stop the managed Bitcoin service before changing its executable or data directory.')
    path=Path(os.environ.get('XDG_CONFIG_HOME',Path.home()/'.config'))/'systemd/user'/UNIT
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(unit_text(data));path.chmod(0o600)
    run('daemon-reload');run('disable',UNIT)
    return data

def other_core():
    """Conservative: never start a second Core when another owned instance exists."""
    for p in Path('/proc').glob('[0-9]*'):
        try:
            if p.stat().st_uid!=os.getuid():continue
            name=(p/'comm').read_text().strip()
            if name in ('bitcoind','bitcoin-qt'):return True
        except OSError:pass
    return False

def status():
    try:
        p=subprocess.run(['systemctl','--user','show',UNIT,'--property=LoadState,ActiveState,SubState,MainPID,Result,ExecMainStartTimestampMonotonic'],capture_output=True,text=True,timeout=5)
        fields=dict(line.split('=',1) for line in p.stdout.splitlines() if '=' in line)
        return {'installed':fields.get('LoadState')=='loaded','active':fields.get('ActiveState') in ('active','activating','deactivating'),'state':fields.get('ActiveState','unavailable'),'substate':fields.get('SubState',''),'pid':int(fields.get('MainPID','0')),'result':fields.get('Result'),'started_at':int(fields.get('ExecMainStartTimestampMonotonic') or 0)/1_000_000}
    except (OSError,ValueError,subprocess.TimeoutExpired):return {'installed':False,'active':False,'state':'unavailable','pid':0}

def control(action, *, wait=False):
    if action not in ('start','stop'):raise ValueError('Invalid Bitcoin service action.')
    state=status()
    if action=='start':
        if not state['installed']:raise ValueError('Save the Bitcoin Core service settings first.')
        if not state['active'] and other_core():raise ValueError('Bitcoin Core is already running outside this service. Connect to its RPC, or close that instance before starting the managed service.')
    if action=='stop':
        # Bitcoin Core handles SIGTERM by flushing wallets and chain state.
        # Signal the fixed service's main process directly so an older unit's
        # systemd stop timeout cannot escalate this request to SIGKILL.
        if state['active'] and state['state']!='deactivating':
            if not state.get('pid'):
                raise ValueError('Bitcoin Core is still starting. Try again when it has a running process.')
            try:
                run('--kill-whom=main','--signal=SIGTERM','kill',UNIT)
            except ValueError:
                if status()['state']!='inactive':raise
        if wait:
            deadline=time.monotonic()+300
            while time.monotonic()<deadline:
                stopped=status()
                if stopped['state']=='inactive' and stopped.get('result') in ('success',None):
                    return stopped
                if stopped['state']=='failed':
                    raise ValueError('Bitcoin Core reported a shutdown error. Check its service journal.')
                time.sleep(1)
            raise ValueError('Bitcoin Core is still shutting down. Wait for it to finish, then retry closing Wallaby Wallet.')
    else:
        run('--no-block',action,UNIT)
    return status()
