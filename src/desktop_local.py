"""Local UI actions only. Never reachable from the server's node RPC allowlist."""
import hashlib,secrets,time
from wallet_ops import rpc
from approval_store import digest

def public(core,name):
    if name not in rpc(core,'listwallets'):raise ValueError('Refresh the local wallet list first.')
    raw=rpc(core,'listdescriptors',[False],name)
    return {'wallet_name':name,'descriptors':raw['descriptors']}

def descriptor_id(raw):
    return hashlib.sha256('\n'.join(sorted({row['desc'].split('#')[0] for row in raw['descriptors']})).encode()).hexdigest()

def test_wallet_password(w,wallet,expected):
    from diagnostics import LocalActionFailure
    from activity_log import event
    from wallet_setup import secret_dialog
    core=w.ops.core
    w.rename_guard()

    def checked_wallet():
        if expected is not None and descriptor_id(public(core,wallet))!=expected:
            raise ValueError('Refresh Wallets. The local wallet identity changed.')
        if not isinstance(wallet,str) or wallet not in rpc(core,'listwallets'):
            raise ValueError('The wallet is not loaded on this local node.')
        info=rpc(core,'getwalletinfo',[],wallet)
        if info.get('private_keys_enabled') is not True or info.get('external_signer'):
            raise ValueError('This wallet has no local private signing keys.')
        if 'unlocked_until' not in info:
            raise ValueError('This local wallet does not use a Bitcoin Core passphrase.')
        if info['unlocked_until']!=0 or info.get('scanning'):
            raise ValueError('Finish the current wallet operation and lock the wallet before testing.')
    checked_wallet()
    password=secret_dialog('Test the Bitcoin Core passphrase for '+wallet,w.environment)
    checked_wallet()
    started=time.monotonic()
    def result(status):
        event('desktop.wallet-password',f'outcome={status} · elapsed_ms={int((time.monotonic()-started)*1000)}')
    try:
        rpc(core,'walletpassphrase',[password,0],wallet,timeout=5)
    except LocalActionFailure as error:
        if error.code=='wallet_passphrase_incorrect':
            result('incorrect')
            return {'result':'incorrect'}
        result('refused')
        raise ValueError('Bitcoin Core did not complete the password test.') from None
    except (OSError,ValueError):
        result('rpc_failure')
        raise
    finally:
        del password
    try:
        rpc(core,'walletlock',[],wallet,timeout=5)
    except (OSError,ValueError):
        result('relock_unconfirmed')
        raise
    result('correct')
    return {'result':'correct'}

def enqueue(w,p):
    key=digest(p)
    with w.store.edit() as state:
        if len(state['pending'])>=128:raise ValueError('The authorisation queue is full.')
        state.setdefault('desktop_local_requests',[]).append(key)
        state['pending'][key]={'proposal':p,'state':'pending','received':time.time()}
    return {'id':key,'message':'Review and approve this local request in Authorise.'}

def dispatch(w,action,data):
    from protected_memory import enforce
    enforce()
    if not isinstance(data,dict):raise ValueError('Invalid local action data.')
    if action=='wallets' and not data:
        result=w.local_wallets.listing()
        from vendor.embit.descriptor import Descriptor
        for row in result['wallets']:
            row['multisig']=[];row['descriptor_id']=None
            try:
                info=rpc(w.ops.core,'getwalletinfo',[],row['wallet'])
                row['password_test_supported']=(info.get('private_keys_enabled') is True
                    and not info.get('external_signer') and 'unlocked_until' in info)
                raw=public(w.ops.core,row['wallet']);row['descriptor_id']=descriptor_id(raw)
                for d in raw['descriptors']:
                    p=Descriptor.from_string(d['desc'])
                    if p.is_basic_multisig:
                        policy={'required':int(str(p.miniscript.args[0])),'total':len(p.keys)}
                        if policy not in row['multisig']:row['multisig'].append(policy)
            except (ValueError,TypeError,AttributeError):pass
        return result
    if action=='password.test' and set(data)=={'wallet','descriptor_id'}:
        return test_wallet_password(w,data['wallet'],data['descriptor_id'])
    if action=='history' and set(data)=={'wallet'}:return w.local_wallets.history(data['wallet'])
    if action=='delete.review' and set(data)=={'wallet'}:return w.local_wallets.review(data['wallet'])
    if action=='delete.confirm' and set(data)=={'token','confirmed'}:return w.local_wallets.delete(data['token'],data['confirmed'])
    if action=='rename' and set(data)=={'wallet','new_name'}:
        from wallet_rename import name
        from rename_requests import validate_task
        w.rename_guard();p={'kind':'wallet_rename','version':1,'nonce':secrets.token_hex(32),'rename_id':secrets.token_hex(32),'chain':rpc(w.ops.core,'getblockchaininfo')['chain'],'wallet':data['wallet'],'new_name':name(data['new_name']),'public_wallet':public(w.ops.core,data['wallet']),'storage':'node'}
        p['request_id']=digest(p);validate_task(p);return enqueue(w,p)
    if action=='archive' and set(data)=={'wallet'}:
        from archive_requests import validate_task
        w.rename_guard();raw=public(w.ops.core,data['wallet'])
        # Preserve policies served by this signer. The existing archive worker
        # independently checks every match before it can capture wallet bytes.
        from wallet_setup_signing import signers_for_policy
        related=[]
        for other in rpc(w.ops.core,'listwallets'):
            if other==data['wallet']:continue
            candidate=public(w.ops.core,other)
            if data['wallet'] in signers_for_policy(w.ops.core,candidate):related.append(candidate)
        p={'kind':'archive_wallet','version':1,'nonce':secrets.token_hex(32),'wallet':data['wallet'],'public_wallet':raw,'related_policies':related,'require_local_authorisation':True};p['request_id']=digest(p);validate_task(p);return enqueue(w,p)
    if action=='addresses' and not data:
        from desktop_addresses import listing
        return listing(w.ops.core)
    if action=='addresses.generate' and set(data)=={'wallet'}:
        from desktop_addresses import generate
        return generate(w.ops.core,data['wallet'])
    if action=='mempool' and not data:
        return {'chain':rpc(w.ops.core,'getblockchaininfo'),'mempool':rpc(w.ops.core,'getmempoolinfo'),'fees':[{'blocks':n,**rpc(w.ops.core,'estimatesmartfee',[n])} for n in (1,3,6,12)]}
    raise ValueError('Unsupported local desktop action.')
