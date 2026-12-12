"""Public desired connection choices, separate from services' temporary state."""
import json, subprocess
from pathlib import Path
from desktop_broker import atomic,data_root

def preferences():
    from configuration import Config
    path=data_root()/'connections.json'
    saved=json.loads(path.read_text()) if path.exists() else {}
    enabled=Config().values['enabled']
    return {'core_enabled':bool(saved.get('core_enabled',False)),
            'server_enabled':bool(saved.get('server_enabled',enabled['dashboard']))}

def remember(**choices):
    value={**preferences(),**choices};atomic(data_root()/'connections.json',value);return value

def server(enabled,persist=True):
    from configuration import Config
    from runtime import apply_config
    import copy
    if type(enabled) is not bool:raise ValueError('Invalid server connection choice.')
    c=Config();v=copy.deepcopy(c.values)
    if enabled and not v['hostname']:raise ValueError('Save a server hostname first.')
    if persist:remember(server_enabled=enabled)
    v['enabled']['dashboard']=enabled
    v['enabled']['node']=bool(enabled and preferences()['core_enabled'])
    apply_config(c,v);return {'enabled':enabled}

def core(enabled,persist=True):
    from desktop_core_service import control,configure,settings,status
    if type(enabled) is not bool:raise ValueError('Invalid Core connection choice.')
    if persist:remember(core_enabled=enabled)
    saved=data_root()/'core-service.json'
    if enabled and not status()['active']:
        from configuration import Config
        configured=settings(saved,Config().values.get('cookie'))
        implicit=Path.home()/'.bitcoin'
        if not saved.exists() and Path(configured['datadir'])==implicit and not implicit.exists():
            binary=Path(configured['executable'])
            if binary.is_file():
                implicit.mkdir(mode=0o700,exist_ok=True)
        value=configure(configured)
        atomic(saved,value)
    if not enabled:
        from configuration import Config
        from runtime import apply_config
        import copy
        c=Config();v=copy.deepcopy(c.values)
        if v['enabled']['node']:v['enabled']['node']=False;apply_config(c,v)
    result=control('start' if enabled else 'stop')
    if enabled and preferences()['server_enabled']:server(True,False)
    return result

def open_session():
    from desktop_core_service import status,run,UNIT
    choices=remember();errors={}
    path=data_root()/'core-service.json'
    if path.exists():
        saved=json.loads(path.read_text())
        atomic(path,{key:saved.get(key,'') for key in ('executable','datadir')})
    # Migration must not make Server-only startup depend on an installed Core.
    try:
        if status()['installed']:run('disable',UNIT)
    except (ValueError,OSError,RuntimeError) as error:errors['core']=str(error)
    for name,fn in (('server',server),('core',core)):
        try:
            if choices[name+'_enabled']:fn(True,False)
        except (ValueError,OSError,RuntimeError) as error:errors[name]=str(error)
    return {'errors':errors}

def ipv6_forward_listening(port, table=Path('/proc/net/tcp6')):
    # The desktop broker is AF_UNIX-only. Read the kernel listener table
    # instead of trying to bind an AF_INET6 socket from that sandbox.
    import socket, sys
    addresses={bytes(16).hex().upper()}
    loopback=socket.inet_pton(socket.AF_INET6,'::1')
    addresses.add(b''.join(int.from_bytes(loopback[i:i+4],'big').to_bytes(4,sys.byteorder)
                          for i in range(0,16,4)).hex().upper())
    with table.open(encoding='ascii') as entries:
        if 'local_address' not in next(entries,''):
            raise ValueError('The IPv6 listener table is unavailable.')
        suffix=f':{port:04X}'
        return any(parts[3]=='0A' and parts[1].endswith(suffix)
                   and parts[1].split(':',1)[0] in addresses
                   for line in entries if len(parts:=line.split())>=4)

def close_session(progress=None):
    # Preserve deliberate on/off choices while stopping this app's services.
    from desktop_core_service import control,status
    errors=[]
    emit=progress or (lambda *_:None)
    try:
        emit("server","stopping")
        from configuration import Config, SERVICES
        from runtime import read_status, runtime_dir
        import time
        had_dashboard=read_status('dashboard').get('tunnel') is True
        server(False,False)
        if had_dashboard:
            deadline=time.monotonic()+15
            while ipv6_forward_listening(SERVICES['dashboard']):
                if time.monotonic()>=deadline:
                    raise ValueError('Wallet Server forwarding shutdown was not confirmed.')
                time.sleep(.2)
        if not any(Config().values['enabled'].values()):
            master=runtime_dir()/'master.json'
            deadline=time.monotonic()+15
            while master.exists() and time.monotonic()<deadline:
                time.sleep(.2)
            if master.exists():raise ValueError('Wallet Server SSH shutdown was not confirmed.')
        emit('server','off')
    except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as error:
        emit('server','error');errors.append(str(error) or 'Server disconnect failed.')
    try:
        state=status()
        if state['active']:
            emit('core','stopping');control('stop',wait=True)
        emit('core','off')
    except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as error:
        emit('core','error');errors.append(str(error) or 'Managed Core shutdown failed.')
    if errors:raise ValueError(' '.join(errors))
    return {'closed':True}


def shutdown(progress=None, *, stop_workspace=True):
    """Keep the protected viewer alive while its connections shut down."""
    from node_lifecycle import control_lock
    from secure_bridge import call, stop

    with control_lock(blocking=False) as acquired:
        if not acquired:
            raise ValueError('A connection change is in progress. Try closing again shortly.')
        state=call('service_status',timeout=8)
        if state.get('busy') or state.get('status_pending'):
            raise ValueError('Finish active wallet work before closing Wallaby Wallet.')
        if call('ui.request_close',timeout=40).get('ok') is not True:
            raise ValueError('The protected workspace did not confirm it was ready to close.')
        # The protected close approval has stopped peer activity and sealed wallet
        # operations. Keep its window visible until Core and the tunnels are down.
        close_session(progress) if progress else close_session()
        if stop_workspace:
            stop()
        return {'closed':True}
