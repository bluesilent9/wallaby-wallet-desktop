"""Run salary estimates locally with bounded, account-wide preview inputs."""
from copy import deepcopy
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

from desktop_templates import clean_diagram
from salary_calculator.salary_planning import clean_inputs, evaluate

D=Decimal
SAT=D(100_000_000)


def first_payday(result,inputs,context,receivers,preview):
    if not inputs['schedule_set']:
        raise ValueError('Set the pay schedule at the top of Stage 2 first.')
    destination=inputs['distribution_id']
    if not destination or destination not in receivers:
        raise ValueError('Assign a Distributor Wallet with a verified receiving address.')
    if not inputs['people'] or not result['tax_complete'] or D(result['unfunded_aud'])>D('.01'):
        raise ValueError('Complete salary allocations, tax evidence and funding before estimating the first payday.')
    first=result['funding_paydays'][0]
    budgets={}
    catalog={row['id']:row for row in context['wallets']}
    for row in first['sources']:
        if D(row['cash_aud'])>D('.01'):
            raise ValueError('Exchange AUD cash cannot fund a Bitcoin transaction template.')
        if catalog[row['id']].get('kind') in ('bitaroo','exchange'):
            raise ValueError('Select confirmed Bitcoin funding wallets for the transaction template.')
        budget=int((D(row['btc'])*SAT).to_integral_value(rounding=ROUND_DOWN))
        if budget:
            budgets[row['id']]=budget
    if not budgets or destination in budgets:
        raise ValueError('Select a different distributor and at least one funded Bitcoin source.')
    rates={row['from']:row['rate'] for row in inputs['fee_edges'] if D(row['rate'])>0}
    if not rates or not set(rates)<=set(budgets):
        raise ValueError('Connect a funded source to Network Fee and enter a positive fee rate.')
    shares={}
    for _ in range(12):
        payments={wallet:amount-shares.get(wallet,0) for wallet,amount in budgets.items()}
        if any(amount<=0 for amount in payments.values()):
            raise ValueError('The first payday allocation does not cover the fee for every source.')
        edges=[{'from':uid,'to':destination,'amount_sats':str(amount),'fee_rate':'0','max':False}
               for uid,amount in payments.items()]
        edges.extend({'from':uid,'to':'network-fee','amount_sats':'0','fee_rate':rate,'max':False}
                     for uid,rate in rates.items())
        estimate=preview({'edges':edges,'receivers':{destination:receivers[destination]}})
        if estimate['state']!='ready':
            reason={'insufficient':'The current confirmed funding cannot cover the first payday.',
                    'checking':'Checking current confirmed Bitcoin funding. Recalculate shortly.',
                    'stale':'Current funding evidence expired. Recalculate shortly.'}
            raise ValueError(reason.get(estimate['state'],'A first-payday estimate is unavailable with the current funding evidence.'))
        latest=estimate['wallet_fees_sats']
        if latest==shares:
            break
        shares=latest
    else:
        raise ValueError('The first payday fee estimate did not converge.')
    layout=inputs['layout']
    nodes=[{'id':uid,**layout.get(uid,{'x':25,'y':25+i*210})} for i,uid in enumerate(budgets)]
    nodes.extend([{'id':destination,**layout.get('distributor',{'x':390,'y':25})},
                  {'id':'network-fee',**layout.get('network-fee',{'x':710,'y':235})}])
    fee=D(estimate['fee_sats'])/SAT*D(result['price_aud'])*result['payday_count']
    return {'ready':True,'reason':'First payday estimated locally using confirmed funding. Future fees and availability can change.',
            'date':first['date'],'estimate':{'total_fee_sats':str(estimate['fee_sats']),**estimate},
            'payments':{uid:str(D(n)/SAT) for uid,n in payments.items()},
            'annual_fee_aud':str(fee.quantize(D('.01'),rounding=ROUND_HALF_UP)),
            'diagram':clean_diagram({'nodes':nodes,'edges':edges})}


def calculate(inputs,context,receivers,preview):
    inputs=clean_inputs(inputs)
    result=evaluate(context,inputs)
    try:
        first=first_payday(result,inputs,context,receivers,preview)
    except ValueError as error:
        result['funding_template']={'ready':False,'reason':str(error)}
        return result
    reserved=deepcopy(inputs)
    reserved['network_fees_aud']=str(D(inputs['network_fees_aud'])+D(first['annual_fee_aud']))
    result=evaluate(context,reserved)
    result['funding_template']=first
    result['warnings'].append('The annual network-fee reserve extrapolates the first payday estimate. Actual future fees can differ.')
    return result
