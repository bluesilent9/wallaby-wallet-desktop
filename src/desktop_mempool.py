"""Read-only, process-local Mempool data for the signed-out desktop."""
from datetime import datetime, timezone
from decimal import Decimal
import re
from threading import Lock, Thread
from time import monotonic

from desktop_mempool_projection import number, project
from mempool_snapshot import METHOD, MAX_ENTRIES, PAGE
from wallet_ops import CoreRPCRejected, rpc


def read(core, method, params=None, timeout=5):
    return rpc(core, method, params, timeout=timeout)


def projected(core):
    entries = {}
    params = None
    identity = None
    offset = 0
    while True:
        page = read(core, METHOD, params, timeout=15 if params is None else 5)
        if identity is None:
            identity, total = page['snapshot'], page['total']
        if (page['snapshot'] != identity or page['total'] != total
                or not 0 <= total <= MAX_ENTRIES or page['offset'] != offset
                or len(page['entries']) != min(PAGE, total - offset)
                or entries.keys() & page['entries'].keys()):
            raise ValueError('Incomplete mempool snapshot')
        entries.update(page['entries'])
        offset += PAGE
        if page['next_offset'] is None:
            if len(entries) != total:
                raise ValueError('Incomplete mempool snapshot')
            break
        if page['next_offset'] != offset or offset >= total:
            raise ValueError('Invalid mempool continuation')
        params = {'snapshot': identity, 'offset': offset}
    return {'projected_blocks': project(entries, limit=3), 'mempool_transactions': total}


def mined(core, block_hash):
    for index in range(8):
        if not block_hash:
            break
        header = read(core, 'getblockheader', [block_hash, True])
        block = {'hash': block_hash, 'height': header['height'],
                 'timestamp': header['time'], 'tx_count': header.get('nTx')}
        try:
            if index < 3:
                body = read(core, 'getblock', [block_hash, 1])
                block.update(size=body['size'], weight=body['weight'])
        except ValueError:
            # A pruned block can have an available header and unavailable fill.
            pass
        yield block
        block_hash = header.get('previousblockhash')


class GuestMempool:
    def __init__(self):
        self.lock = Lock()
        self.core = None
        self.data = {}
        self.busy = False
        self.next_refresh = 0

    def snapshot(self, core, refresh):
        with self.lock:
            if self.core is not core:
                self.core = core
                self.data = {}
                self.next_refresh = 0
            if not self.busy and (monotonic() >= self.next_refresh
                                  or refresh and monotonic() >= self.next_refresh - 105):
                self.busy = True
                Thread(target=self.collect, args=(core,), daemon=True).start()
            return {**self.data, 'loading': self.busy, 'source': 'Local Bitcoin Core'}

    def collect(self, core):
        with self.lock:
            previous_projection = self.data.get('projected_blocks', [])
        data = {}
        try:
            info = read(core, 'getblockchaininfo')
            if info.get('initialblockdownload'):
                raise ValueError('Core is synchronising')
            mempool = read(core, 'getmempoolinfo')
            if mempool.get('loaded') is not True:
                raise ValueError('Core is loading the mempool')
            data.update(rates=[], recent_blocks=[], projected_blocks=[],
                        tip_height=info['blocks'], mempool_transactions=mempool['size'],
                        retrieved_utc=datetime.now(timezone.utc).isoformat())
            floor = max(Decimal(number(mempool[key])) for key in ('mempoolminfee', 'minrelaytxfee')) * 100000
            rate = floor
            for label, target, mode in [('No Priority', 144, 'ECONOMICAL'),
                                        ('Low Priority', 6, 'ECONOMICAL'),
                                        ('Medium Priority', 3, 'CONSERVATIVE'),
                                        ('High Priority', 1, 'CONSERVATIVE')]:
                estimate = read(core, 'estimatesmartfee', [target, mode]).get('feerate')
                if estimate is not None:
                    rate = max(rate, Decimal(number(estimate)) * 100000)
                data['rates'].append({'label': label, 'sat_per_vbyte': number(rate),
                                      'basis': 'Core estimate and mempool minimum' if estimate is not None
                                      else 'Local mempool minimum with limited fee history'})
            try:
                data['recent_blocks'] = list(mined(core, info['bestblockhash']))
            except (ValueError, KeyError, OSError, RuntimeError):
                data['block_error'] = 'Recent local block data is unavailable.'
            with self.lock:
                if self.core is core:
                    self.data = {**data}
                    if mempool['size'] and previous_projection:
                        self.data['projected_blocks'] = previous_projection
            if mempool['size']:
                try:
                    data.update(projected(core))
                except (ValueError, KeyError, OSError, RuntimeError):
                    data['projection_error'] = 'The local mempool projection could not be completed.'
        except (ValueError, KeyError, OSError, RuntimeError):
            data['network_error'] = True
            data['warning'] = 'Bitcoin Core mempool data is unavailable. Check Connections or try again.'
        finally:
            with self.lock:
                if self.core is core:
                    self.data = data
                    self.next_refresh = monotonic() + (15 if data.get('network_error') or data.get('projection_error') else 120)
                self.busy = False


def transaction(core, txid):
    if not isinstance(txid, str) or not re.fullmatch(r'[a-fA-F0-9]{64}', txid):
        raise ValueError('Enter a 64-character Bitcoin transaction ID.')
    txid = txid.lower()
    result = {'query': txid, 'kind': 'transaction', 'available': False}
    try:
        try:
            tx = read(core, 'getrawtransaction', [txid, True])
        except CoreRPCRejected as error:
            if error.code == -5:
                indexed = read(core, 'getindexinfo', ['txindex'])
                chain = read(core, 'getblockchaininfo')
                txindex = indexed.get('txindex', {})
                if (txindex.get('synced') is True and chain.get('initialblockdownload') is False
                        and type(chain.get('blocks')) is int
                        and txindex.get('best_block_height') == chain['blocks']):
                    return {**result, 'status': 'not_found',
                            'message': 'This transaction was not found in the connected node’s mempool or indexed blockchain.'}
            raise
        if tx['txid'] != txid:
            raise ValueError('Unexpected transaction')
        block_hash = tx.get('blockhash')
        if block_hash:
            block = read(core, 'getblockheader', [block_hash, True])
            if block['confirmations'] < 1:
                raise ValueError('Block is no longer active')
            status = {'confirmed': True, 'block_hash': block_hash,
                      'block_height': block['height'], 'block_time': block['time'],
                      'confirmations': block['confirmations']}
        else:
            read(core, 'getmempoolentry', [txid])
            status = {'confirmed': False, 'confirmations': 0}
        outputs = []
        for row in tx['vout']:
            script = row['scriptPubKey']
            outputs.append({'value': int(Decimal(str(row['value'])) * 100000000),
                            'scriptpubkey_address': script.get('address'),
                            'scriptpubkey_type': script.get('type'), 'scriptpubkey': script.get('hex')})
        inputs = [{'is_coinbase': 'coinbase' in row, 'txid': row.get('txid'), 'vout': row.get('vout')}
                  for row in tx['vin']]
        return {**result, 'available': True,
                'transaction': {key: tx[key] for key in ('txid', 'vsize', 'size', 'weight', 'version', 'locktime')}
                | {'status': status, 'vin': inputs, 'vout': outputs, 'fee': None, 'fee_rate': None}}
    except (ValueError, KeyError, OSError, RuntimeError):
        return {**result, 'message': 'This transaction is unavailable from local Core. Confirmed lookups may require a transaction index.'}
