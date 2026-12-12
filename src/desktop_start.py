#!/usr/bin/python3
"""Launch one protected application, independently of Core and Server availability."""
import os,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))

def main():
    os.environ['WALLABY_REQUIRE_PROTECTION']='1'
    display=[key for key in ('DISPLAY','WAYLAND_DISPLAY','XAUTHORITY','DBUS_SESSION_BUS_ADDRESS') if key in os.environ]
    if display:subprocess.run(['systemctl','--user','import-environment',*display],check=True,timeout=10)
    # User services keep settings and public persistence outside protected RAM.
    from runtime import ensure_current_monitor
    ensure_current_monitor()
    subprocess.run(['systemctl','--user','start','wallaby-wallet-desktop-broker.service'],check=True,timeout=25)
    from desktop_broker import call,VERSION
    try:
        if call('health').get('version')!=VERSION:raise ValueError('Older settings service.')
    except (OSError,ValueError):
        subprocess.run(['systemctl','--user','restart','wallaby-wallet-desktop-broker.service'],check=True,timeout=25)
    deadline=time.monotonic()+5
    while True:
        try:
            if call('health').get('version')!=VERSION:raise ValueError('The desktop settings service is from an older build.')
            call('settings');break
        except (OSError,ValueError) as error:
            if time.monotonic()>deadline:
                raise ValueError("The desktop settings service did not respond.\n"+str(error)+"\n\nView details with:\njournalctl --user -u wallaby-wallet-desktop-broker.service -n 30 --no-pager") from error
            time.sleep(.1)
    if '--background' in sys.argv:return
    from secure_bridge import start,call as worker
    start(require_core=False)
    worker('ui.open','desktop')
    call('session.open')

if __name__=='__main__':
    try:main()
    except Exception as error:
        message=str(error) or 'Wallaby Wallet could not start.'
        subprocess.run(['kdialog','--error',message],check=False)
        raise SystemExit(1)
