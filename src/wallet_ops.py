"""Local-only wallet operations. Wallet Server RPC cannot enter this module.

Core holds all private keys. Reviews are generated from actual transactions,
local previous transactions and wallet descriptors, never remote display labels.
"""
import copy, hashlib, json, re, threading, time, uuid
from decimal import Decimal
from vendor.embit.descriptor import Descriptor
from vendor.embit.descriptor.checksum import checksum
from vendor.embit.transaction import Transaction
from vendor.embit import script
from vendor.embit.networks import NETWORKS
from approval_store import Store,digest
from vault_policy import public_vault,psbt_text
from diagnostics import LocalActionFailure

REVIEW_SECONDS=600

def review_remaining(prepared):
    if not prepared or "created" not in prepared:return 0
    remaining=REVIEW_SECONDS-(time.time()-prepared["created"])
    if "created_monotonic" in prepared:remaining=min(remaining,REVIEW_SECONDS-(time.monotonic()-prepared["created_monotonic"]))
    return max(0,min(REVIEW_SECONDS,remaining))

def require_current_review(prepared):
    if review_remaining(prepared)<=0:
        raise LocalActionFailure("transaction_review_expired","The ten-minute transaction review period has expired. No signature or broadcast was authorised. Review this transaction again, check its details, then sign within ten minutes.")
    return prepared

MAX_SATS=21000000*100000000

def sats(value):
    amount=Decimal(str(value))*100000000
    if not amount.is_finite() or amount!=amount.to_integral_value() or not 0<=amount<=MAX_SATS:raise ValueError('Invalid Bitcoin amount.')
    return int(amount)

def assess_fee(inputs,outputs,fee,vsize):
    if type(vsize) is not int or vsize<=0:raise ValueError('Core did not provide a usable transaction size.')
    owners={name for row in inputs for name in row['wallets']}
    payments=sum(int(row['sats']) for row in outputs if not (row['change'] and owners.intersection(row['wallets'])))
    basis=payments or sum(int(row['sats']) for row in outputs)
    share=fee>0 and (basis==0 or fee*10>=basis);rate=fee>=100*vsize
    return {'requires_ack':share or rate,'high_share':share,'high_rate':rate,'basis_sats':str(basis),'basis':'locally identified non-change outputs' if payments else 'all returned output value (no non-change payment identified)','unsigned_vsize':vsize,'rate_upper_bound':format(Decimal(fee)/vsize,'.2f'),'notice':'The rate uses the unsigned transaction size as a conservative upper bound; signatures may lower the actual rate. Change is excluded only when Core marks it as change for a locally identified input owner.'}

class CoreRPCRejected(ValueError):
    def __init__(self, method, code):
        super().__init__(f'Bitcoin Core rejected {method} (code {code}). Check wallet readiness, encryption and node synchronisation.')
        self.code = code

def rpc(core,method,params=None,wallet=None,timeout=30):
    r=core.call('local-'+uuid.uuid4().hex,method,params or [],wallet,timeout=timeout)
    if 'error' in r:
        code=r['error'].get('code') if isinstance(r['error'],dict) else None
        message=r['error'].get('message','') if isinstance(r['error'],dict) else ''
        if method=='restorewallet' and code==-4 and isinstance(message,str) and 'prune:' in message.lower():
            raise LocalActionFailure('core_restore_pruned_history','Core refused this wallet backup because its last synchronisation predates the retained pruned history. No pruning settings were changed. Keep protected RAM open for local recovery or cancellation.')
        if method=='walletpassphrase' and code==-14:
            raise LocalActionFailure('wallet_passphrase_incorrect','Bitcoin Core did not accept the passphrase for this signing wallet. Enter this wallet’s own Bitcoin Core passphrase and try again. No transaction was signed or broadcast. The original ten-minute review deadline still applies.')
        raise CoreRPCRejected(method, code)
    return r['result']

def review_wallet_balances(core, review):
    """Project display balances from a stable local wallet snapshot."""
    senders = {row['wallets'][0] for row in review['inputs'] if len(row['wallets']) == 1}
    if not senders or len(senders) > 8 or len(review['inputs']) + len(review['outputs']) > 100:
        return {}
    deadline = time.monotonic() + 2
    def read(method, params=None, wallet=None):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        return rpc(core, method, params, wallet, timeout=remaining)

    projections = {}
    try:
        tip = read('getbestblockhash')
        for wallet in sorted(senders):
            owned_inputs = [row for row in review['inputs'] if wallet in row['wallets']]
            if any(row['wallets'] != [wallet] for row in owned_inputs):
                continue
            info = read('getwalletinfo', wallet=wallet)
            balance = read('getbalances', wallet=wallet)
            totals = balance['mine']
            if info.get('scanning') is not False or balance['lastprocessedblock']['hash'] != tip:
                continue
            current = sum(sats(totals[key]) for key in ('trusted', 'untrusted_pending', 'immature'))
            spent = 0
            for row in owned_inputs:
                live = read('gettxout', [row['txid'], row['vout'], True])
                if (not live or sats(live['value']) != int(row['sats']) or not row.get('address')
                        or read('getaddressinfo', [row['address']], wallet).get('ismine') is not True):
                    break
                spent += int(row['sats'])
            else:
                received = sum(int(row['sats']) for row in review['outputs']
                               if row.get('address') and not row['address'].startswith('Script ') and read('getaddressinfo', [row['address']], wallet).get('ismine') is True)
                projected = current - spent + received
                if 0 <= projected <= MAX_SATS:
                    projections[wallet] = {'current_sats': str(current), 'projected_sats': str(projected)}
        if read('getbestblockhash') == tip:
            return projections
    except (OSError, TimeoutError, RuntimeError, KeyError, TypeError, ValueError, ArithmeticError):
        pass
    return {}


def network(core):return rpc(core,'getblockchaininfo')['chain']

def watch_name(v):return 'Wallaby Vault '+digest(v)[:16]

def verify_vault(core,v):
    public_vault(v)
    if network(core)!=v['chain']:raise ValueError('Vault network differs from the local node.')
    descinfo=rpc(core,'getdescriptorinfo',[v['descriptor']]);addresses=rpc(core,'deriveaddresses',[descinfo['descriptor']])
    if addresses!=[v['address']]:raise ValueError('Core derived a different vault address.')
    body=v['descriptor'].split('#')[0];key=re.search(r'pk\(([0-9a-f]+)\)',body)[1];owners=[]
    for name in rpc(core,'listwallets'):
        try:
            rows=rpc(core,'listdescriptors',{'private':False},name)['descriptors']
            if any(r['desc']==v['source']['descriptor'] for r in rows):
                original=Descriptor.from_string(v['source']['descriptor'].split('#')[0]);d=original.derive(v['source']['index']) if original.is_wildcard else original
                if d.key.get_public_key().sec().hex()==key:owners.append(name)
        except ValueError:continue
    return {'address':addresses[0],'height':v['height'],'descriptor':descinfo['descriptor'],'local_key_wallets':owners,'private_key_wallets':[name for name in owners if rpc(core,'getwalletinfo',[],name).get('private_keys_enabled')],'policy':'Signature by the displayed public key AND block-height CLTV; no bypass path.'}

def install_vault(core,v,store,owner=None):
    proof=verify_vault(core,v);name=watch_name(v)
    if name not in rpc(core,'listwallets'):
        if any(r['name']==name for r in rpc(core,'listwalletdir')['wallets']):rpc(core,'loadwallet',{'filename':name,'load_on_startup':True})
        else:rpc(core,'createwallet',{'wallet_name':name,'disable_private_keys':True,'blank':True,'descriptors':True,'load_on_startup':True})
    info=rpc(core,'getwalletinfo',[],name)
    if info.get('private_keys_enabled') or not info.get('descriptors'):raise ValueError('Vault monitor must be a private-key-disabled descriptor wallet.')
    # Historical imports must not claim successful balance recovery on a pruned chain.
    chain=rpc(core,'getblockchaininfo')
    if chain.get('pruned') and chain.get('pruneheight',0)>0 and v['timestamp']<rpc(core,'getblockheader',[rpc(core,'getblockhash',[chain['pruneheight']])])['time']:
        raise ValueError('Vault history predates available pruned blocks. Restore the required history before authorising this import.')
    original=Descriptor.from_string(v['source']['descriptor'].split('#')[0]);derived=original.derive(v['source']['index']) if original.is_wildcard else original
    annotated=v['descriptor'].split('#')[0].replace(derived.key.get_public_key().sec().hex(),str(derived.key))
    annotated=annotated+'#'+checksum(annotated)
    rows=rpc(core,'importdescriptors',{'requests':[{'desc':annotated,'timestamp':v['timestamp'],'active':False,'label':'Wallaby Vault'}]},name,timeout=3600)
    if not rows or not all(r.get('success') for r in rows):raise ValueError('Core did not import the vault descriptor. No synchronisation success was recorded.')
    addr=rpc(core,'getaddressinfo',[v['address']],name)
    if not addr.get('iswatchonly',False) and not addr.get('ismine',False):raise ValueError('Core did not recognise the imported vault address.')
    with store.edit() as s:s['vaults'][digest(v)]={'public':v,'owner_wallet':owner,'monitor_wallet':name,'verified':proof,'imported':time.time()}
    return {**proof,'monitor_wallet':name,'viewable':True,'key_control':bool(proof['private_key_wallets'])}

class WalletOps:
    def __init__(self,core,store=None):
        self.core=core;self.store=store or Store();self.lock=threading.Lock();self.prepared={}
    def review(self,psbt,wallet,chain,require_owned=True):
        psbt_text(psbt)
        if network(self.core)!=chain:raise ValueError('PSBT network does not match this node.')
        info=rpc(self.core,'getwalletinfo',[],wallet) if require_owned else {}
        if require_owned and not info.get('private_keys_enabled'):raise ValueError('Signing requires a local private-key-enabled wallet.')
        decoded=rpc(self.core,'decodepsbt',[psbt]);tx=decoded['tx'];scopes=decoded.get('inputs',[])
        if not tx.get('vin') or len(tx['vin'])!=len(scopes) or len(scopes)>1000 or len(tx.get('vout',[]))>1000:raise ValueError('Invalid or oversized transaction.')
        names=rpc(self.core,'listwallets');inputs=[];outputs=[];total=0;own=False
        local_vaults=self.store.read()['vaults']
        from wallet_setup_signing import inventory
        shared_inventory=inventory(self.core)
        from wallet_traits import local_traits
        trait_cache={}
        def owners(address):
            result=[];change=False
            if address:
                for name in names:
                    a=rpc(self.core,'getaddressinfo',[address],name)
                    if a.get('ismine') or a.get('iswatchonly'):
                        result.append(name);change=change or a.get('ischange',False)
            for record in local_vaults.values():
                v=record['public']
                if v['address']==address:
                    for name in verify_vault(self.core,v)['local_key_wallets']:
                        if name not in result:result.append(name)
            from wallet_setup_signing import matches
            for record in matches(self.core,self.store,address,shared_inventory):
                for name in record['wallets']:
                    if name not in result:result.append(name)
            return result,change
        for vin,scope in zip(tx['vin'],scopes):
            if scope.get('sighash','ALL') not in ('ALL','DEFAULT'):raise ValueError('Only signatures committing to the entire transaction are accepted.')
            # Fetch the full previous transaction locally. Never trust PSBT input values.
            try:previous=rpc(self.core,'getrawtransaction',[vin['txid'],True])
            except ValueError:
                previous=None
                for name in ([wallet] if wallet is not None else [])+[n for n in names if n!=wallet]:
                    try:previous=rpc(self.core,'decoderawtransaction',[rpc(self.core,'gettransaction',[vin['txid'],True],name)['hex']]);break
                    except ValueError:continue
                if previous is None:raise ValueError('The local node cannot verify an input’s full previous transaction. Load its history before signing.')
            if previous.get('txid')!=vin['txid'] or type(vin['vout']) is not int or not 0<=vin['vout']<len(previous['vout']):raise ValueError('Input outpoint failed verification.')
            prev=previous['vout'][vin['vout']];value=sats(prev['value']);spk=prev['scriptPubKey'];address=spk.get('address','');local,change=owners(address)
            if wallet in local:own=True
            from wallet_setup_signing import matches
            input_policies=[{'height':r['public']['height'],'threshold':1,'total':1} for r in local_vaults.values() if r['public']['address']==address]
            for policy in matches(self.core,self.store,address,shared_inventory):
                if policy['height'] is not None:input_policies.append({k:policy[k] for k in ('height','threshold','total')})
                if not policy['setup_ready']:raise ValueError('This wallet setup lacks independently verified policy or physical-backup completion. Wallet Server cannot declare it ready without the signed proofs.')
                if policy['height'] is not None and (tx['locktime']>=500000000 or tx['locktime']<policy['height'] or vin['sequence']==0xffffffff):raise ValueError('The final transaction bypasses or changes an approved mandatory vault height.')
            witness=scope.get('witness_utxo')
            if witness and (sats(witness['amount'])!=value or witness['scriptPubKey']['hex']!=spk['hex']):raise ValueError('PSBT witness input differs from the locally verified previous output.')
            nonwitness=scope.get('non_witness_utxo')
            if nonwitness and nonwitness.get('txid')!=vin['txid']:raise ValueError('PSBT previous transaction does not match its input.')
            total+=value;inputs.append({'txid':vin['txid'],'vout':vin['vout'],'sats':str(value),'address':address,'wallets':local,'change':change,'sequence':vin['sequence'],'traits':local_traits(self.core,local,address,cache=trait_cache),**({'vault_policies':input_policies} if input_policies else {})})
        for row in tx['vout']:
            spk=row['scriptPubKey'];address=spk.get('address','');local,change=owners(address);amount=sats(row['value'])
            outputs.append({'n':row['n'],'sats':str(amount),'address':address or 'Script '+spk['hex'],'wallets':local,'change':change,'script':spk['hex'],'traits':local_traits(self.core,local,address,cache=trait_cache)})
        # Recognise destination vaults from actual local descriptor ownership,
        # even if Wallet Server omitted its advisory output-policy bindings.
        from wallet_setup_signing import matches
        for output in outputs:
            if not output['wallets']:continue
            policies=[v for v in matches(self.core,self.store,output['address'],shared_inventory) if v.get('setup_ready') and v.get('height')]
            facts={(v['height'],v['threshold'],v['total']) for v in policies}
            if len(facts)==1:
                height,threshold,total_signers=next(iter(facts));output['vault_policy']={'height':height,'threshold':threshold,'total':total_signers,'source':'Local Core policy','descriptors':sorted({v['descriptor'] for v in policies})}
                output['traits'].update(vault=True,multisig=threshold>1)
        fee=total-sum(int(o['sats']) for o in outputs)
        if (require_owned and not own) or fee<0 or fee>MAX_SATS:raise ValueError('No locally controlled signing input, or invalid transaction fee.')
        if 'fee' in decoded and sats(decoded['fee'])!=fee:raise ValueError('PSBT fee differs from the independently verified fee.')
        # The transaction bytes, not remote labels, bind all amounts, outputs, sequences and locktime.
        fee_review=assess_fee(inputs,outputs,fee,tx.get('vsize'))
        return {'fee_review':fee_review,'wallet':wallet,'chain':chain,'inputs':inputs,'outputs':outputs,'fee_sats':str(fee),'locktime':tx['locktime'],'tx_hash':digest(tx),'psbt_hash':hashlib.sha256(psbt.encode()).hexdigest()}
    def desktop_review(self, proposal, local_review):
        if 'desktop_workflow' in proposal:
            from desktop_workflow_local import approve_binding
            return approve_binding(self,proposal,local_review)
        if 'desktop_review' not in proposal:
            return None
        from desktop_transaction_preparation import signer_review
        from desktop_transaction_review import verify_signer
        binding=proposal['desktop_review']
        expected=signer_review(binding)
        verify_signer(self.core,proposal['wallet'],binding,proposal['psbt'],expected)
        marked=[row for row in local_review['outputs'] if row['change'] and proposal['wallet'] in row['wallets']]
        change=binding['change']
        if (len(marked)!=int(change is not None) or change and marked[0]['script']!=change['script'] or
                any(row.get('vault_policy') or row.get('vault_policies') or row.get('traits',{}).get('vault')
                    or row.get('traits',{}).get('multisig') for row in local_review['outputs']+local_review['inputs'])):
            raise ValueError('Desktop funding disagrees with local change, vault or multisig policy.')
        reference=binding['transaction_hash']
        if any(row.get('proposal',{}).get('desktop_review',{}).get('transaction_hash')==reference
               for row in self.store.read()['completed'].values()):
            raise ValueError('This exact Desktop transaction already has a local signing receipt.')
        return reference

    def prepare_request(self,key):
        pending=self.store.read()['pending']
        self.prepared={k:v for k,v in self.prepared.items() if k in pending and pending[k]['state']=='pending' and not pending[k].get('withdrawn') and review_remaining(v)>0}
        row=pending.get(key)
        if not row or row.get('withdrawn'):
            raise ValueError('This transaction request is no longer available for local review.')
        if row['state']!='pending':raise ValueError('This request was already attempted; reconcile its outcome before proceeding.')
        p=row['proposal']
        if p['kind']=='vault_sync':return {'kind':'vault_sync','id':key,'vault':p['vault'],'proof':verify_vault(self.core,p['vault'])}
        if p['kind'] not in ('sign_psbt_partial','broadcast_transaction'):raise ValueError('This request requires the Synchronisation page or an updated Wallet Server.')
        wallet=p.get('wallet');review=self.review(p['psbt'],wallet,p['chain'],require_owned=p['kind']=='sign_psbt_partial')
        from policy_refresh_backups import guard
        guard(self.store,review)
        from transaction_requests import intents
        intents(self,p,review)
        if p['kind']=='broadcast_transaction':
            final=rpc(self.core,'finalizepsbt',[p['psbt']])
            if not final.get('complete') or rpc(self.core,'decoderawtransaction',[final['hex']])['txid']!=p['txid']:raise ValueError('The completed PSBT does not match its requested transaction ID.')
        reference=self.desktop_review(p,review)
        self.prepared[key]={**p,'wallet':wallet,'review':review,'proposal_pin':digest(p),
                            'created':time.time(),'created_monotonic':time.monotonic()}
        from vault_time import for_review
        estimates=for_review(self.core,review,p)
        return {'kind':p['kind'],'id':key,'review':review,'unlock_estimates':estimates,'review_seconds_remaining':review_remaining(self.prepared[key]),'desktop_verified':reference is not None,
                'wallet_projection':review_wallet_balances(self.core,review) if p['kind']=='sign_psbt_partial' else {}}
    def approve_sync(self,key):
        with self.lock:
            with self.store.edit() as s:
                row=s['pending'][key]
                if row['state']!='pending' or row['proposal']['kind']!='vault_sync':raise ValueError('This sync request cannot be approved.')
                row['state']='attempted';v=copy.deepcopy(row['proposal']['vault'])
            proof=install_vault(self.core,v,self.store)
            with self.store.edit() as s:s['completed'][key]={'kind':'vault_sync','at':time.time()};s['pending'].pop(key,None)
            return proof
    def sign(self,key,password,action,fee_ack=False,broadcast_reference=None):
        if type(fee_ack) is not bool:raise ValueError('Invalid local fee acknowledgement.')
        if action not in ('broadcast','partial'):raise ValueError('Invalid signing action.')
        with self.lock:
            p=require_current_review(self.prepared.get(key))
            pending=self.store.read()['pending'].get(key)
            if not pending or pending.get('withdrawn') or pending['state']!='pending':
                raise ValueError('The signing request was withdrawn or already attempted. Check its outcome before proceeding.')
            desktop_bound='desktop_workflow' in p or 'desktop_review' in p
            if desktop_bound and digest(pending['proposal'])!=p['proposal_pin']:
                raise ValueError('The queued transaction changed after local review. Review it again.')
            if p['kind']=='sign_psbt_partial' and action!='partial':raise ValueError('Wallet Server signing requests return signatures only; broadcasting requires a separate local approval.')
            if p['kind']=='broadcast_transaction' and action!='broadcast':raise ValueError('Review and authorise broadcast locally.')
            if p['kind'] not in ('sign_psbt_partial','broadcast_transaction'):raise ValueError('This retired local builder operation is unavailable.')
            current=self.review(p['psbt'],p['wallet'],p['chain'],require_owned=p['kind']!='broadcast_transaction')
            from policy_refresh_backups import guard
            guard(self.store,current)
            from policy_refresh import verify_output_policies
            verify_output_policies(self,p,current)
            for i in current['inputs']:
                if rpc(self.core,'gettxout',[i['txid'],i['vout'],True]) is None:raise ValueError('A reviewed input is no longer unspent. Review a fresh transaction.')
            bound_hash=self.desktop_review(p,current)
            if current!=p['review']:raise ValueError('Transaction or local wallet interpretation changed. Review again.')
            if current['fee_review']['requires_ack'] and fee_ack is not True:raise ValueError('Review and explicitly acknowledge the unusually high total network fee on this Agent.')
            from transaction_requests import intents
            intents(self,p,current)
            if action=='broadcast' and desktop_bound:
                import hmac
                if (not isinstance(bound_hash,str) or not isinstance(broadcast_reference,str)
                        or not hmac.compare_digest(bound_hash,broadcast_reference)):
                    raise ValueError('The independently supplied final broadcast reference did not match.')
            require_current_review(p)
            if p['kind']=='broadcast_transaction':
                with self.store.edit() as state:
                    row=state['pending'][key]
                    if row['state']!='pending' or row.get('withdrawn'):raise ValueError('This send request is withdrawn or was already attempted.')
                    if desktop_bound and digest(row['proposal'])!=p['proposal_pin']:
                        raise ValueError('The queued transaction changed after local review. Review it again.')
                    state['pending'][key]['state']='attempted'
                if action!='broadcast':raise ValueError('Review and authorise broadcast locally.')
                final=rpc(self.core,'finalizepsbt',[p['psbt']])
                if not final.get('complete') or rpc(self.core,'decoderawtransaction',[final['hex']])['txid']!=p['txid']:raise ValueError('The completed transaction ID changed.')
                if not rpc(self.core,'testmempoolaccept',[[final['hex']]])[0].get('allowed'):raise ValueError('Core rejected the transaction; nothing was broadcast.')
                try:require_current_review(p)
                except LocalActionFailure:
                    # The send RPC has not been called: expiry is a known refusal,
                    # not an uncertain broadcast. A fresh local review is safe.
                    with self.store.edit() as state:
                        if key in state['pending']:
                            state['pending'][key]['state']='pending'
                    raise
                if 'desktop_workflow' in p:
                    from desktop_transaction_preparation import string_digest
                    if string_digest(bytes.fromhex(final['hex']))!=p['desktop_workflow']['final_hash']:
                        raise ValueError('The final transaction bytes changed before broadcast.')
                if key not in self.store.read()['pending']:
                    raise ValueError('This broadcast request was withdrawn.')
                self.prepared.pop(key,None)
                txid=rpc(self.core,'sendrawtransaction',[final['hex']])
                if txid!=p['txid']:raise ValueError('Bitcoin Core returned an unexpected transaction ID.')
                result={'request_hash':key,'status':'broadcast','txid':txid}
                self.store.queue('broadcast_result',result)
                with self.store.edit() as state:state['completed'][key]={'kind':p['kind'],'at':time.time(),'proposal':{k:v for k,v in p.items() if k not in ('review','created','created_monotonic','proposal_pin')},'artifact_psbt':p['psbt'],'artifact_txid':txid};state['pending'].pop(key,None)
                return {'txid':txid,'message':'Locally authorised transaction broadcast.'}
            if p['kind']=='sign_psbt_partial':
                with self.store.edit() as state:
                    row=state['pending'][key]
                    if row['state']!='pending' or row.get('withdrawn'):raise ValueError('Request was withdrawn or already attempted.')
                    if desktop_bound and digest(row['proposal'])!=p['proposal_pin']:
                        raise ValueError('The queued transaction changed after local review. Review it again.')
                    row['state']='attempted'
            info={};sign_attempted=False
            try:
                info=rpc(self.core,'getwalletinfo',[],p['wallet'])
                require_current_review(p)
                if 'unlocked_until' in info:rpc(self.core,'walletpassphrase',[password,30],p['wallet'])
                signing_psbt=p['psbt']
                for record in self.store.read()['vaults'].values():
                    if record['public']['address'] in [i['address'] for i in current['inputs']]:
                        signing_psbt=rpc(self.core,'walletprocesspsbt',{'psbt':signing_psbt,'sign':False,'bip32derivs':True,'finalize':False},record['monitor_wallet'])['psbt']
                for record in self.store.read().get('approved_wallets',{}).values():
                    if p['wallet'] in record['signing_wallets'].values():signing_psbt=rpc(self.core,'walletprocesspsbt',{'psbt':signing_psbt,'sign':False,'bip32derivs':True,'finalize':False},record['monitor_wallet'])['psbt']
                from wallet_setup_signing import matches
                from wallet_setup_signing import inventory
                known_shared=inventory(self.core)
                monitors={record['monitor_wallet'] for vin in current['inputs'] for record in matches(self.core,self.store,vin['address'],known_shared) if p['wallet'] in record['wallets']}
                for name in sorted(monitors):signing_psbt=rpc(self.core,'walletprocesspsbt',{'psbt':signing_psbt,'sign':False,'bip32derivs':True,'finalize':False},name)['psbt']
                if desktop_bound:
                    from desktop_transaction_preparation import string_digest
                    from desktop_workflow_proofs import packet
                    unsigned=packet(signing_psbt)['global'].get(b'\x00')
                    if not isinstance(unsigned,bytes) or string_digest(unsigned)!=bound_hash:
                        raise ValueError('The unsigned transaction changed while preparing the signing packet. No signature was made.')
                require_current_review(p)
                self.prepared.pop(key,None)
                if 'desktop_workflow' in p and self.store.persistence is not None:
                    with self.store.edit() as state:
                        decisions=state.setdefault('desktop_signing',{})
                        if key not in state['pending'] or decisions.get(key) in ('declined','acknowledged'):
                            raise ValueError('This request was declined and cannot be signed.')
                        if decisions.get(key)=='received':
                            decisions[key]='attempted'
                sign_attempted=True
                params={'psbt':signing_psbt,'sign':True,'bip32derivs':True,'finalize':False}
                if desktop_bound:params['sighashtype']='ALL'
                signed=rpc(self.core,'walletprocesspsbt',params,p['wallet'])
            except Exception:
                if p['kind']=='sign_psbt_partial' and not sign_attempted:
                    with self.store.edit() as s:
                        if key in s['pending']:
                            s['pending'][key]['state']='pending'
                if review_remaining(p)<=0:self.prepared.pop(key,None)
                raise
            finally:
                password=None
                try:
                    if 'unlocked_until' in info:rpc(self.core,'walletlock',[],p['wallet'])
                except Exception:raise ValueError('Core wallet could not be relocked. Lock it in Core immediately; no transaction was broadcast.') from None
            signed_psbt=psbt_text(signed['psbt']);after=self.review(signed_psbt,p['wallet'],p['chain'])
            if after['tx_hash']!=current['tx_hash']:raise ValueError('Core changed the approved transaction; it was not broadcast.')
            if p['kind']=='sign_psbt_partial':
                from transaction_requests import signature_maps
                before=signature_maps(p['psbt']);returned=signature_maps(signed_psbt)
                indices=[i for i,row in enumerate(current['inputs']) if p['wallet'] in row['wallets']]
                if 'desktop_workflow' in p:
                    binding=p['desktop_workflow']
                    indices=[i for i,wallet in enumerate(binding['resolved']['input_wallets']) if wallet==binding['wallet_id']]
                    if any(fields!=before[i] for i,fields in enumerate(returned) if i not in indices):
                        raise ValueError('Bitcoin Core signed outside the approved Desktop wallet scope. Nothing was sent.')
                    from desktop_workflow_local import verify_signer_result
                    verify_signer_result(p['psbt'],signed_psbt,indices)
                added=sum(1 for i in indices for field,value in returned[i].items() if value and before[i].get(field)!=value)
                if not added:
                    with self.store.edit() as state:
                        if key in state['pending']:
                            state['pending'][key]['state']='pending'
                    raise LocalActionFailure('transaction_no_signature','Bitcoin Core returned no new signature for this signing account. Nothing was sent to Wallet Server. Review the local signing keys and this transaction again.')
                payload={'request_hash':key,'status':'signed','psbt':signed_psbt};item={'kind':'partial_sign_result','payload':payload};outbox_id=digest(item)
                from approval_store import MAX_ITEMS
                with self.store.edit() as state:
                    if len(state['outbox'])>=MAX_ITEMS:raise ValueError('Wallet Server outbox is full; connect and synchronise first.')
                    # Publish the immutable result and its local receipt together;
                    # exchange may acknowledge it immediately on another thread.
                    state['outbox'][outbox_id]=item
                    state['completed'][key]={'kind':p['kind'],'at':time.time(),'proposal':{k:v for k,v in p.items() if k not in ('review','created','created_monotonic','proposal_pin')},'artifact_psbt':signed_psbt,'outbox_id':outbox_id,'delivery':'queued','signature_fields_added':added}
                    state['pending'].pop(key,None)
                from activity_log import event
                event('transaction.sign','Signature result queued · request='+key[:12]+' · added_fields='+str(added))
                return {'queued':True,'request_hash':key,'delivery':'queued','message':'Transaction signed locally. Waiting for Wallet Server acknowledgement; do not sign again. No transaction was broadcast.'}
