"""Fixed, non-payload diagnostics for the Desktop and protected signing worker."""
import hashlib
import re
import threading
import time

from activity_log import event

OPERATIONS = {'prepare','status','sign','send','cancel','cancel-unconfirmed','cancel-group',
              'first_review','review_again','local_sign','local_broadcast','sign_delivery',
              'broadcast_delivery','pending','reconnect','poll'}
OUTCOMES = {'queued','requested','acknowledged','confirmed','refused','unconfirmed','changed','restored','started'}
REASONS = {
    'timeout','transport','io','http_auth','http_status','response','unexpected','core_rpc_refused',
    'transaction_review_expired','transaction_no_signature','local_action_refused','local_action_busy',
    'workspace_closing','synchronisation_busy','workspace_lock_timeout','inputs_reserved','input_reserved',
    'inputs_held_for_approval','cancellation_uncertain','group_cancel_unsafe','conflict',
    'signer_unavailable','approval_pending','binding_changed','broadcast_route_conflict','send_not_ready',
    'headers','request','response_body','master_lost','forward_denied','port_busy','client_missing',
    'ssh_forward','ssh_local','ssh','authentication','host_key','dns_timeout','dns_lookup_failed',
    'dns_local_unavailable','dns_no_ipv6','dns_local_failure','remote_disconnect','refused',
    'unacknowledged','attempted','completed','withdrawn','prepared','signing','signed','broadcast_pending','broadcast_refused','broadcast','cancelled',
}
_lock=threading.Lock()
_recent={}


def reference(domain,value):
    width=32 if domain=='workflow' else 64 if domain=='approval' else 0
    if not width or not isinstance(value,str) or len(value)!=width or not re.fullmatch('[0-9a-f]+',value):
        return None
    return hashlib.sha256(f'wallaby-{domain}-diagnostic-v1/{value}'.encode('ascii')).hexdigest()[:16]


def record(operation,outcome,*,workflow=None,approval=None,reason=None,started=None,quiet=False,
           http_status=None,exit_code=None):
    if operation not in OPERATIONS or outcome not in OUTCOMES:
        return
    refs={domain:ref for domain,value in (('workflow',workflow),('approval',approval))
          if (ref:=reference(domain,value))}
    reason=reason if reason in REASONS else 'unspecified'
    key=(operation,outcome,*refs.values(),reason)
    now=time.monotonic()
    if quiet:
        with _lock:
            if len(_recent)>=512:
                _recent.clear()
            if now-_recent.get(key,float('-inf'))<30:
                return
            _recent[key]=now
    fields={'operation':operation,'outcome':outcome,**refs,'reason':reason}
    if isinstance(started,(int,float)) and 0<=now-started<=3600:
        fields['elapsed_ms']=round((now-started)*1000)
    if type(http_status) is int and 100<=http_status<=599:
        fields['http_status']=http_status
    if type(exit_code) is int and -255<=exit_code<=255:
        fields['exit_code']=exit_code
    event('transaction.trace',' · '.join(f'{name}={value}' for name,value in fields.items()))


def approval_trace(proposal,key,operation,outcome,**kwargs):
    if isinstance(proposal,dict) and isinstance(proposal.get('desktop_workflow'),dict):
        record(operation,outcome,workflow=proposal['desktop_workflow'].get('request_id'),
               approval=key,**kwargs)
