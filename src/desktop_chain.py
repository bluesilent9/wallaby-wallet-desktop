"""Bounded Core health polling and a measured chain catch-up estimate."""
import math
import time

STARTUP_GRACE = 120
STARTUP_RETRY = 3
FAILURE_RETRY = 60
TIP_CATCHUP_GRACE = 30
TRANSIENT_RPC_CODES = {
    'cookie_missing', 'cookie_invalid', 'refused', 'timeout', 'transport',
    'http_auth', 'warming_up',
}


class ChainStatus:
    def __init__(self):
        self.reset()

    def reset(self):
        self.next_probe = 0
        self.chain = None
        self.error = ''
        self.failure_code = None
        self.sample = None
        self.starting = False
        self.generation = None
        self.first_probe = None
        self.was_ready = False
        self.catchup_since = None

    def estimate(self, progress, now, updating):
        """Core RPC preserves fractional JSON numbers as decimal strings."""
        if not updating:
            self.sample = None
            return None
        try:
            fraction = float(progress)
        except (TypeError, ValueError, OverflowError):
            return None
        if not math.isfinite(fraction) or not 0 <= fraction <= 1:
            return None
        if self.sample is None or fraction < self.sample[1]:
            self.sample = (now, fraction)
            return None
        elapsed = now - self.sample[0]
        advance = fraction - self.sample[1]
        seconds = (1 - fraction) * elapsed / advance if elapsed >= 15 and advance > 0 else None
        if elapsed >= 120 and advance > 0:
            self.sample = (now, fraction)
        return round(seconds) if seconds is not None and math.isfinite(seconds) else None

    def read(self, config, settings):
        from node_client import Core
        from configuration import discover_cookie
        if not settings.get('core_enabled'):
            self.reset()
            return None, ''
        service=settings.get('core_service',{})
        now=time.monotonic()
        if service.get('state')=='activating' or settings.get('core_launch_queued'):
            self.reset()
            self.starting=True
            return None,''
        if not service.get('active') or service.get('state')=='deactivating':
            self.reset()
            reason='Bitcoin Core exited with an error. Check its local service journal.' if service.get('state')=='failed' else 'Bitcoin Core is stopped. Retrying automatically.'
            return None,settings.get('core_error') or reason
        generation=(service.get('pid'),service.get('started_at'))
        if self.generation!=generation:
            self.reset()
            self.generation=generation
            started=service.get('started_at')
            self.first_probe=started if started and started<=now else now
        if now < self.next_probe:
            return self.chain,self.error
        try:
            config={**config,'cookie':config['cookie'] or discover_cookie()}
            reply=Core(config).call('desktop-chain','getblockchaininfo',[],timeout=5)
            if reply.get('error'):
                code=reply['error'].get('code')
                from diagnostics import ConnectionFailure
                message='Bitcoin Core RPC is warming up.' if code==-28 else 'Bitcoin Core rejected the RPC status check.'
                raise ConnectionFailure('rpc','warming_up' if code==-28 else 'core_status',message)
            chain=reply.get('result')
            if (not isinstance(chain,dict) or
                    any(type(chain.get(key)) is not int or chain[key]<0 for key in ('blocks','headers'))):
                raise ValueError('Invalid Bitcoin Core chain status.')
        except Exception as error:
            from diagnostics import describe
            failure=describe('rpc',error)
            self.starting=(failure.code=='warming_up' or
                           (not self.was_ready and now-self.first_probe<STARTUP_GRACE
                            and failure.code in TRANSIENT_RPC_CODES))
            self.chain,self.error=None,'' if self.starting else str(failure)
            self.sample=None
            self.catchup_since=None
            self.failure_code=failure.code
            retry_soon=self.starting or (self.was_ready and failure.code in TRANSIENT_RPC_CODES)
            self.next_probe=now+(STARTUP_RETRY if retry_soon else FAILURE_RETRY)
            return self.chain,self.error
        # A valid chain reply establishes RPC readiness even without an ETA.
        remaining=max(0,chain['headers']-chain['blocks'])
        tip=chain.get('time')
        stale=type(tip) is int and tip>0 and time.time()-tip>24*60*60
        updating=bool(chain.get('initialblockdownload') or remaining or stale)
        # This is presented only on the Connections card. Leave the underlying
        # sync state intact for the details panel and readiness checks.
        if remaining==1 and chain.get('initialblockdownload') is False and type(tip) is int and tip>0 and not stale:
            if self.chain and not self.chain['updating']:
                self.catchup_since=now
        else:
            self.catchup_since=None
        catching_up=self.catchup_since is not None and now-self.catchup_since<TIP_CATCHUP_GRACE
        self.chain={**chain,'updating':updating,'remaining':remaining,'catching_up':catching_up,
                    'eta_seconds':self.estimate(chain.get('verificationprogress'),now,updating)}
        self.error=''
        self.failure_code=None
        self.starting=False
        self.was_ready=True
        self.next_probe=now+STARTUP_RETRY
        return self.chain,self.error
