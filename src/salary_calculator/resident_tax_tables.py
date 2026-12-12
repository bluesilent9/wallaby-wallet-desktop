"""Pure resident tax table arithmetic from Wallet Server Build 43."""
from decimal import Decimal
D=Decimal
ATO='https://www.ato.gov.au/tax-rates-and-codes/tax-rates-australian-residents'

def valid_bands(bands):
    if not isinstance(bands,list) or not 2<=len(bands)<=20:raise ValueError('Unrecognised resident bracket count.')
    previous=D(0)
    for n,b in enumerate(bands):
        if set(b)!={'upper','rate'}:raise ValueError('Invalid resident bracket.')
        rate=D(b['rate']);upper=D(b['upper']) if b['upper'] is not None else None
        if not rate.is_finite() or not 0<=rate<=1 or upper is None and n!=len(bands)-1 or upper is not None and (not upper.is_finite() or upper<=previous):raise ValueError('Invalid resident bracket bounds.')
        if upper is not None:previous=upper
    if bands[-1]['upper'] is not None or D(bands[0]['rate'])!=0:raise ValueError('Resident table lacks a tax-free or open-ended band.')
    return bands

def select(data,fy):
    choices=[t for t in data.get('tables',[]) if t['year']<=fy and (t['until'] is None or fy<=t['until'])]
    if not choices:return None
    return max(choices,key=lambda t:(t['source']==ATO,t['year']))

def bracket_tax(income,table):
    if not table:raise ValueError('No validated resident tax table covers this financial year.')
    income=max(D(0),D(income));lower=D(0);total=D(0)
    for band in valid_bands(table['brackets']):
        upper=D(band['upper']) if band['upper'] is not None else income
        total+=max(D(0),min(income,upper)-lower)*D(band['rate']);lower=upper
    return total

def offset_amount(income,offset):
    if not offset:raise ValueError('The official low-income offset is unavailable. Disable that offset or refresh the tax data.')
    for band in offset['bands']:
        if income<=D(band['upper']):return max(D(0),D(band['base'])-(income-D(band['lower']))*D(band['rate']))
    return D(0)
