"""Receiving addresses for the protected, Core-only Address Book."""
from datetime import datetime, timezone

from extinct_sync import ALIASES
from wallet_ops import rpc
from wallet_traits import local_traits
from wallet_visibility import internal


def visible(name):
    return isinstance(name,str) and not internal(name) and ''.join(c for c in name.casefold() if c.isalnum()) not in {
        'extinct','extinctwatch','wallabyextinct','wallabyextinctwatch',
    } and name not in ALIASES


def facts(core, name):
    raw = rpc(core,'listdescriptors',[False],name)
    traits = local_traits(core,[name],raw=raw)
    external = [item for item in raw['descriptors'] if item.get('active') and not item.get('internal')]
    # Core can generate from standard active single-signature and multisig keypools.
    # Leave unrecognised policies, including unsupported vault descriptors, disabled.
    from wallet_traits import policy_traits
    can_generate = bool(external) and not traits['vault'] and not traits['watch'] and all(
        policy_traits(item['desc']) and is_standard(item['desc']) for item in external
    )
    return traits,can_generate


def is_standard(descriptor):
    from vendor.embit.descriptor import Descriptor
    try:
        policy=Descriptor.from_string(descriptor)
        return policy.is_basic_multisig or policy.key is not None
    except (ValueError,TypeError,AttributeError):
        return False


def timestamp(seconds):
    return datetime.fromtimestamp(seconds,timezone.utc).isoformat()


def listing(core):
    entries,errors=[],[]
    for name in rpc(core,'listwallets'):
        if not visible(name):
            continue
        try:
            traits,can_generate=facts(core,name)
            history={}
            for offset in range(0,100000,1000):
                batch=rpc(core,'listtransactions',['*',1000,offset,True],name)
                for index,item in enumerate(reversed(batch)):
                    address=item.get('address')
                    if item.get('category') not in ('receive','generate','immature') or not address or item.get('confirmations',0)<0:
                        continue
                    observed=(item.get('time',0),-offset-index)
                    if address not in history or observed>history[address]:
                        history[address]=observed
                if len(batch)<1000:
                    break
            else:
                raise ValueError('Receiving history is too large to load in one refresh.')
            rows=[{'address':address,'observed_utc':timestamp(seen[0])} for address,seen in sorted(history.items(),key=lambda row:(row[1],row[0]))]
            entries.append({'id':name,'name':name,'kind':'descriptor','has_vault':traits['vault'],'multisig':['local'] if traits['multisig'] else [],'watch_only':traits['watch'],'disc_only':traits['disc'],
                            'can_generate':can_generate,'addresses':rows[-1:],'address_history':rows[:-1],
                            'confirmed_addresses':[row['address'] for row in rows]})
        except ValueError as error:
            errors.append(f'{name}: {error}')
    return {'entries':entries,'errors':errors}


def generate(core, name):
    if not visible(name) or name not in rpc(core,'listwallets'):
        raise ValueError('Select a loaded receiving wallet.')
    if not facts(core,name)[1]:
        raise ValueError('New receiving addresses are unavailable for this wallet policy.')
    return {'address':rpc(core,'getnewaddress',[],name),'observed_utc':datetime.now(timezone.utc).isoformat()}
