"""Provisional coin selection and fee sizing for the local diagram."""
from decimal import Decimal, InvalidOperation, ROUND_UP
import re

from desktop_workflow_intent import network_script
from desktop_workflow_proofs import dust as output_dust
from vendor.embit.script import Script


MAX_MONEY = 21_000_000 * 100_000_000
NETWORK_FEE = 'network-fee'


def compact_size(count):
    return 1 if count < 253 else 3 if count <= 65535 else 5


def estimate_size(coins, output_sizes):
    weight = 4 * (8 + compact_size(len(coins)) + compact_size(len(output_sizes)))
    weight += sum(coin['weight'] for coin in coins)
    weight += sum(4 * (8 + compact_size(size) + size) for size in output_sizes)
    if any(coin['witness'] for coin in coins):
        weight += 2 + sum(not coin['witness'] for coin in coins)
    return (weight + 3) // 4


def fee_shares(rates, size):
    exact = {wallet: rate * size for wallet, rate in rates.items()}
    shares = {wallet: int(value) for wallet, value in exact.items()}
    remaining = int(sum(exact.values()).to_integral_value(rounding=ROUND_UP)) - sum(shares.values())
    priority = sorted(exact, key=lambda wallet: (shares[wallet] - exact[wallet], wallet))
    for wallet in priority[:remaining]:
        shares[wallet] += 1
    return shares


def read_plan(edges, receivers):
    if not isinstance(edges, list) or len(edges) > 256 or not isinstance(receivers, dict) or len(receivers) > 256:
        raise ValueError('The diagram exceeds the calculation limit.')
    payments, rates, maximums, outputs, incoming, seen = {}, {}, {}, {}, set(), set()
    for edge in edges:
        if not isinstance(edge, dict) or set(edge) != {'from', 'to', 'amount_sats', 'fee_rate', 'max'}:
            raise ValueError('Invalid diagram connection.')
        source, target = edge['from'], edge['to']
        if (not isinstance(source, str) or not isinstance(target, str) or len(source) > 256 or len(target) > 256
                or type(edge['max']) is not bool or source == target or (source, target) in seen):
            raise ValueError('Duplicate or invalid diagram connection.')
        seen.add((source, target))
        try:
            amount_text, rate_text = edge['amount_sats'], edge['fee_rate']
            if not re.fullmatch(r'[0-9]{1,16}', amount_text) or not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,8})?', rate_text):
                raise ValueError()
            amount, rate = int(amount_text), Decimal(rate_text)
        except (TypeError, ValueError, InvalidOperation):
            raise ValueError('Enter a valid payment amount or fee contribution.') from None
        if amount > MAX_MONEY or (target == NETWORK_FEE and (amount or edge['max'])) or (target != NETWORK_FEE and rate):
            raise ValueError('Invalid payment amount or fee contribution.')
        if target == NETWORK_FEE:
            if rate:
                rates[source] = rate
            continue
        if not amount and not edge['max']:
            continue
        address = receivers.get(target)
        if not isinstance(address, str) or len(address) > 128:
            raise ValueError('A receiving address is unavailable in Address Book.')
        script = network_script(address)
        payment_script = script.data
        incoming.add(target)
        outputs.setdefault(payment_script, 0)
        if edge['max']:
            if source in maximums:
                raise ValueError('Choose only one maximum payment per wallet.')
            maximums[source] = payment_script
        else:
            payments[source] = payments.get(source, 0) + amount
            outputs[payment_script] += amount
    if incoming.intersection(maximums):
        raise ValueError('A wallet receiving a payment in this diagram cannot also send its maximum.')
    return payments, rates, maximums, outputs


def plan(edges, receivers, wallets):
    payments, rates, maximums, outputs = read_plan(edges, receivers)
    sources = sorted(set(payments) | set(rates) | set(maximums))
    if not sources:
        return {'state': 'empty'}
    if not outputs:
        return {'state': 'payment_needed'}
    pools, sizes, dust, available, locked = {}, {}, {}, {}, {}
    seen = set()
    for source in sources:
        wallet = wallets.get(source)
        if not wallet:
            return {'state': 'unavailable', 'wallet': source}
        coins = wallet['coins']
        for coin in coins:
            if coin['id'] in seen:
                raise ValueError('Overlapping wallet inputs cannot be counted twice.')
            seen.add(coin['id'])
        pools[source] = coins
        available[source] = sum(coin['value_sats'] for coin in coins)
        locked[source] = wallet['locked_sats']
        if source not in maximums:
            sizes[source] = wallet['change_script_size']
            dust[source] = wallet['change_dust_sats']
            if sizes[source] is None or dust[source] is None:
                return {'state':'change_unavailable','wallet':source}
    if maximums and not rates:
        return {'state': 'fee_needed', 'available': available, 'locked': locked}
    shares = {source: 0 for source in sources}
    counts = {source: len(pools[source]) if source in maximums else 0 for source in sources}
    selected_values = {source: available[source] if source in maximums else 0 for source in sources}
    output_sizes = [len(script) for script in outputs] + list(sizes.values())
    if len(output_sizes) > 512:
        raise ValueError('The diagram has too many outputs.')
    for _ in range(sum(map(len, pools.values())) + 2):
        for source in sources:
            need = payments.get(source, 0) + shares[source] + (source in maximums)
            while (counts[source] == 0 or selected_values[source] < need) and counts[source] < len(pools[source]):
                selected_values[source] += pools[source][counts[source]]['value_sats']
                counts[source] += 1
            if selected_values[source] < need or not counts[source]:
                return {'state':'insufficient','wallet':source,'available':available,
                        'locked':locked,'shortfall_sats':max(1,need-selected_values[source])}
        selected = [coin for source in sources for coin in pools[source][:counts[source]]]
        size = estimate_size(selected, output_sizes)
        if size > 100_000:
            return {'state': 'oversize'}
        shares = fee_shares({source:rates.get(source, Decimal(0)) for source in sources}, size)
        remainders = {source:selected_values[source]-payments.get(source,0)-shares[source] for source in sources}
        if any(value < (source in maximums) for source, value in remainders.items()):
            continue
        for source, threshold in dust.items():
            if 0 < remainders[source] < threshold:
                if counts[source] == len(pools[source]):
                    return {'state':'dust_change','wallet':source,'available':available,'locked':locked,
                            'fee_sats':sum(shares.values()),'change_sats':remainders[source]}
                selected_values[source] += pools[source][counts[source]]['value_sats']
                counts[source] += 1
                break
        else:
            amounts = {source:remainders[source] for source in maximums}
            for source, script in maximums.items():
                outputs[script] += amounts[source]
            if sum(outputs.values()) > MAX_MONEY:
                raise ValueError('Payment outputs exceed Bitcoin’s maximum supply.')
            payment_dust = any(value < output_dust(Script(script)) for script,value in outputs.items())
            return {'state':'payment_dust' if payment_dust else 'ready' if rates else 'fee_needed',
                    'available':available,'locked':locked,'fee_sats':sum(shares.values()),'vbytes':size,
                    'wallet_fees_sats':shares,'maximums':amounts,
                    'changes':{source:remainders[source] for source in sizes if remainders[source]},
                    'input_count':len(selected)}
    raise ValueError('The fee calculation did not converge. Simplify the diagram and try again.')


PREVIEW_PATH = '/api/client/v1/transaction-preview-inputs'


def checked_snapshot(data, server_id):
    """Decode the bounded account snapshot. The adapter binds its verified session."""
    import datetime

    def require(condition):
        if not condition:
            raise ValueError('Wallet Server funding data is incomplete or inconsistent.')

    def integer(value, low, high):
        return type(value) is int and low <= value <= high

    def hex_id(value, count):
        return isinstance(value, str) and re.fullmatch('[a-f0-9]+',value) is not None and len(value) == count

    require(isinstance(data,dict) and set(data)=={
        'version','server_id','state','observed_utc','age_seconds','max_age_seconds','tip','wallets'
    })
    require(type(data['version']) is int and data['version']==1 and data['server_id']==server_id
            and integer(data['max_age_seconds'],1,60) and isinstance(data['wallets'],list))
    state = data['state']
    if state in ('checking','unavailable'):
        require(all(data[key] is None for key in ('age_seconds','observed_utc','tip')) and not data['wallets'])
        return state, 0, {}
    require(state=='ready' and integer(data['age_seconds'],0,data['max_age_seconds']-1)
            and len(data['wallets'])<=64)
    stamp = data['observed_utc']
    require(isinstance(stamp,str) and len(stamp)<=36 and stamp.endswith('Z'))
    datetime.datetime.fromisoformat(stamp)
    tip = data['tip']
    require(isinstance(tip,dict) and set(tip)=={'height','hash'} and integer(tip['height'],0,2**31-1)
            and hex_id(tip['hash'],64))

    wallets, wallet_ids, known_coins = {}, set(), {}
    total_coins = 0
    for row in data['wallets']:
        fields = {'available_sats','locked_sats','change_script_bytes','change_dust_sats'}
        require(isinstance(row,dict) and set(row)=={'wallet_id','status','coins'}|fields)
        uid = row['wallet_id']
        require(isinstance(uid,str) and re.fullmatch(r'\["descriptor","[a-f0-9]{64}"\]',uid) is not None
                and uid not in wallet_ids and isinstance(row['coins'],list) and len(row['coins'])<=512)
        wallet_ids.add(uid)
        if row['status']=='unavailable':
            require(not row['coins'] and all(row[field] is None for field in fields))
            continue
        total_coins += len(row['coins'])
        require(row['status']=='ready' and total_coins<=4096
                and integer(row['available_sats'],0,MAX_MONEY) and integer(row['locked_sats'],0,MAX_MONEY)
                and row['available_sats']+row['locked_sats']<=MAX_MONEY)
        size, dust = row['change_script_bytes'], row['change_dust_sats']
        require((size is None and dust is None) or
                (integer(size,2,10000) and integer(dust,0,100000) and
                 dust in {3*(8+compact_size(size)+size+spend) for spend in (67,148)}))
        coins, wallet_coins = [], set()
        previous_value = MAX_MONEY
        for coin in row['coins']:
            require(isinstance(coin,dict) and set(coin)=={'id','sats','weight','witness'})
            ident, value = coin['id'], coin['sats']
            require(hex_id(ident,32) and ident not in wallet_coins and integer(value,1,previous_value)
                    and integer(coin['weight'],164,400000) and type(coin['witness']) is bool)
            facts = (value,coin['weight'],coin['witness'])
            require(ident not in known_coins or known_coins[ident]==facts)
            known_coins[ident] = facts
            wallet_coins.add(ident)
            previous_value = value
            coins.append({'id':ident,'value_sats':value,'weight':coin['weight'],'witness':coin['witness']})
        require(sum(coin['value_sats'] for coin in coins)==row['available_sats'])
        wallets[uid] = {'coins':coins,'locked_sats':row['locked_sats'],
                        'change_script_size':size,'change_dust_sats':dust}
    # The server reports age in whole seconds. Round it up before reuse.
    valid_for=data['max_age_seconds']-data['age_seconds']-1
    return ('ready',valid_for,wallets) if valid_for>0 else ('stale',0,{})
