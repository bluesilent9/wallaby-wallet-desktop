import contextlib,fcntl,os
@contextlib.contextmanager
def storage_lock(config):
    config.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with config.with_suffix('.lock').open('a') as f:
        os.chmod(f.name,0o600);fcntl.flock(f,fcntl.LOCK_EX)
        try:yield
        finally:fcntl.flock(f,fcntl.LOCK_UN)
