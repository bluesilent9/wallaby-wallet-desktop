"""Public BTC/AUD quote independent of Wallet Server. No wallet data is sent."""
import json,threading,time
from datetime import datetime,timezone
from decimal import Decimal
from urllib.request import urlopen,Request
LOCK=threading.Lock()
cached=None
def quote():
    global cached
    with LOCK:
        if cached and time.monotonic()-cached[0]<120:return cached[1]
        try:
            request=Request('https://api.kraken.com/0/public/Ticker?pair=XBTAUD',headers={'User-Agent':'WallabyWalletDesktop/1','Accept':'application/json'})
            with urlopen(request,timeout=8) as response:
                raw=response.read(65537)
            if len(raw)>65536:raise ValueError()
            data=json.loads(raw)
            if data.get('error') or len(data['result'])!=1:raise ValueError()
            price=Decimal(next(iter(data['result'].values()))['c'][0])
            if not price.is_finite() or not 0<price<100000000:raise ValueError()
            value={'aud':str(price),'source':'Kraken BTC/AUD last trade','utc':datetime.now(timezone.utc).isoformat(timespec='seconds'),'stale':False};cached=(time.monotonic(),value);return value
        except Exception:
            if cached:return {**cached[1],'stale':True}
            raise ValueError('BTC/AUD price is unavailable. Your node connection is unchanged.') from None
