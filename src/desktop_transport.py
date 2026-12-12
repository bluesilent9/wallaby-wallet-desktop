"""Bind API requests to the configured, authenticated SSH master generation."""
import subprocess
def require_tunnel():
    from configuration import Config
    from runtime import runtime_dir,read_status
    from transport import master_info,control_command
    config=Config().values
    if not config['enabled']['dashboard']:raise ValueError('Connect Wallet Server in Connectivity first.')
    try:
        info=master_info(runtime_dir(),config)
        result=subprocess.run(control_command(config,info['control'],'check'),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3)
        if result.returncode or read_status('dashboard').get('color')!='green':raise ValueError()
    except Exception:raise ValueError('The authenticated Wallet Server SSH connection is not ready. Check Connectivity; no API request was sent.') from None
    return info['config_hash'], info['control']
