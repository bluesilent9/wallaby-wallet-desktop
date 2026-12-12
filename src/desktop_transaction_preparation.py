"""Session-scoped Desktop preparation. Wallet Server funds provisional proposals."""
from dataclasses import dataclass
import hashlib
import json
import re
import secrets
import threading
import time

from desktop_transaction_review import (
    ReviewError, address_script, decoded_packet, units, verify_signatures,
)
from vendor.embit.networks import NETWORKS
from vendor.embit.script import Script
from vendor.embit.transaction import Transaction, TransactionInput, TransactionOutput
from wallet_ops import MAX_SATS

PATH = '/api/client/v1/transaction-preparation'
MAX_FEE = 1_000_000
SEQUENCE = 0xfffffffd
STATES = {'prepared', 'awaiting_signature', 'signed', 'cancelled'}


def hex_id(value, size):
    return isinstance(value, str) and len(value) == size and re.fullmatch('[0-9a-f]+', value) is not None


def shape(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys.split()):
        raise ReviewError('Unexpected Desktop preparation fields.')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def string_digest(value):
    return hashlib.sha256(value).hexdigest()


def unsigned_bytes(inputs, payments, change, fee):
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= 32:
        raise ReviewError('A preparation needs one to 32 inputs.')
    if not isinstance(payments, list) or not 1 <= len(payments) <= 32:
        raise ReviewError('A preparation needs one to 32 fixed payments.')
    outpoints, scripts, vin, vout = set(), set(), [], []
    for point in inputs:
        shape(point, 'txid vout')
        if not hex_id(point['txid'], 64) or type(point['vout']) is not int or not 0 <= point['vout'] < 2**32:
            raise ReviewError('Invalid transaction outpoint.')
        outpoint = point['txid'], point['vout']
        if outpoint in outpoints:
            raise ReviewError('Duplicate transaction outpoint.')
        outpoints.add(outpoint)
        vin.append(TransactionInput(bytes.fromhex(point['txid']), point['vout'], sequence=SEQUENCE))
    for item in payments + ([] if change is None else [change]):
        is_change = item is change
        shape(item, 'script sats index' if is_change else 'script sats')
        raw = item['script']
        if not isinstance(raw, str) or len(raw) not in (44, 46, 50) or not hex_id(raw, len(raw)):
            raise ReviewError('Unsupported destination script.')
        spk = Script(bytes.fromhex(raw))
        allowed = {'p2wpkh'} if is_change else {'p2wpkh', 'p2pkh'}
        if spk.script_type() not in allowed or raw in scripts:
            raise ReviewError('The proposal contains a duplicate or unsupported output.')
        scripts.add(raw)
        if is_change and (type(item['index']) is not int or not 0 <= item['index'] < 2**31):
            raise ReviewError('Unsupported change index.')
        vout.append(TransactionOutput(units(item['sats'], 'output amount', 546), spk))
    fee = units(fee, 'fee')
    tx = Transaction(version=2, vin=vin, vout=vout, locktime=0)
    minimum_size = len(tx.serialize())
    maximum_size = minimum_size + (2 + 109 * len(vin) + 3) // 4
    payment_total = sum(p['sats'] for p in payments)
    if payment_total + (change['sats'] if change else 0) + fee > MAX_SATS or not maximum_size <= fee <= min(MAX_FEE, payment_total // 10, 100 * minimum_size):
        raise ReviewError('The exact fee is outside Desktop payment and fee-rate limits.')
    return tx.serialize()


def signer_review(value):
    shape(value, 'version intent_hash transaction_hash inputs payments change fee_sats')
    if type(value['version']) is not int or value['version'] != 1 or not all(
            hex_id(value[key], 64) for key in ('intent_hash', 'transaction_hash')):
        raise ReviewError('Invalid Desktop approval binding.')
    expected = unsigned_bytes(value['inputs'], value['payments'], value['change'], value['fee_sats'])
    if string_digest(expected) != value['transaction_hash']:
        raise ReviewError('Desktop approval changed the bound transaction.')
    return expected


def display_output(row):
    return {'address': Script(bytes.fromhex(row['script'])).address(NETWORKS['main']), 'sats': row['sats']}


@dataclass
class Review:
    wire: dict
    created: float
    response: dict = None
    attempted: bool = False
    selected: tuple = None
    declined: bool = False
    last_action: str = ''


class PreparationSession:
    def __init__(self, server_id, request, check_account):
        self.server_id = server_id
        self.request = request
        self.check_account = check_account
        self.lock = threading.Lock()
        self.reviews = {}

    def start(self, value):
        shape(value, 'source payments fee_sats')
        source = value['source']
        self.check_account(source, True)
        if not isinstance(value['payments'], list) or not 1 <= len(value['payments']) <= 32:
            raise ReviewError('Enter one to 32 fixed payments.')
        payments = []
        for item in value['payments']:
            shape(item, 'address amount_sats')
            payments.append({'script': address_script('main', item['address']).hex(),
                             'sats': units(item['amount_sats'], 'fixed payment', 546)})
        if len({p['script'] for p in payments}) != len(payments):
            raise ReviewError('Each payment must have a distinct destination.')
        fee = units(value['fee_sats'], 'exact fee')
        total = sum(p['sats'] for p in payments)
        if total + fee > MAX_SATS or fee > min(MAX_FEE, total // 10):
            raise ReviewError('The exact fee or total is outside Desktop limits.')
        # A superseded review has never left this client. Keep submitted
        # reviews pinned even when the server reply was lost.
        self.reviews = {key: review for key, review in self.reviews.items() if review.attempted}
        if len(self.reviews) >= 24:
            raise ReviewError('The Desktop preparation session is full. Sign in again for a fresh session.')
        ident = secrets.token_hex(16)
        self.reviews[ident] = Review({'request_id': ident, 'network': 'main', 'wallet_id': source,
                                     'inputs': None, 'payments': payments, 'change': 'auto', 'fee_sats': fee},
                                    time.monotonic())
        return {'id': ident, 'payments': [display_output(p) for p in payments], 'fee_sats': fee}

    def dispatch(self, action, data):
        with self.lock:
            if action == 'review':
                return self.start(data)
            shape(data, 'id node_id signer_id confirmed' if action == 'sign' else
                  'id confirmed' if action in ('submit', 'cancel') else 'id')
            if action in ('submit', 'sign', 'cancel') and data['confirmed'] is not True:
                raise ReviewError('An explicit local confirmation is required.')
            ident = data['id']
            review = self.reviews.get(ident) if hex_id(ident, 32) else None
            if review is None:
                raise ReviewError('The local review is unavailable. Start a new review.')
            self.check_account(review.wire['wallet_id'], action in ('submit', 'sign'))
            if action == 'submit':
                if review.response:
                    return self.display(review)
                if time.monotonic() - review.created > 900:
                    raise ReviewError('The local review expired.')
                review.attempted = True
                row = self.request(PATH, review.wire)
            else:
                if not review.attempted:
                    raise ReviewError('Submit the locally reviewed payment before accessing its proposal.')
                route = PATH + '/' + ident
                if action == 'status':
                    row = self.request(route, None)
                else:
                    if not review.response or review.response['state'] in ('signed', 'cancelled'):
                        raise ReviewError('The verified proposal is unavailable or closed.')
                    body = {key: review.response[key] for key in ('intent_hash', 'transaction_hash')}
                    if action == 'sign':
                        choice = data['node_id'], data['signer_id']
                        if review.declined or time.monotonic() - review.created > 900:
                            raise ReviewError('Cancel and review a fresh payment before another signing request.')
                        if review.selected is None:
                            if not any(choice == (s['node_id'], s['signer_id']) for s in review.response['signers']):
                                raise ReviewError('Select an eligible Desktop signing device.')
                            review.selected = choice
                        elif choice != review.selected:
                            raise ReviewError('A different signer was already pinned.')
                        body.update(node_id=choice[0], signer_id=choice[1])
                    review.last_action = action
                    row = self.request(route + '/' + action, body)
            self.accept(review, row)
            return self.display(review)

    def accept(self, review, row):
        shape(row, 'version server_id request_id intent_hash transaction_hash psbt state resolved signers signed_psbt signed_transaction')
        wire = review.wire
        state = row['state']
        if (type(row['version']) is not int or row['version'] != 1 or row['server_id'] != self.server_id or
                row['request_id'] != wire['request_id'] or row['intent_hash'] != string_digest(canonical(wire)) or
                not isinstance(state, str) or state not in STATES):
            raise ReviewError('Wallet Server returned an unbound preparation response.')
        resolved = row['resolved']
        shape(resolved, 'inputs change')
        expected = unsigned_bytes(resolved['inputs'], wire['payments'], resolved['change'], wire['fee_sats'])
        if row['transaction_hash'] != string_digest(expected):
            raise ReviewError('Wallet Server changed the reviewed transaction fields.')
        old = review.response
        if old and (any(row[k] != old[k] for k in ('transaction_hash', 'psbt', 'resolved')) or
                    old['state'] in ('signed', 'cancelled') and row != old):
            raise ReviewError('Wallet Server changed or replayed a pinned preparation.')
        _, coins = decoded_packet(row['psbt'], expected, wire['fee_sats'])
        signers = row['signers']
        if not isinstance(signers, list) or len(signers) > 64 or state != 'prepared' and signers:
            raise ReviewError('Invalid signing device list.')
        nodes = set()
        for signer in signers:
            shape(signer, 'node_id signer_id hostname')
            if (not hex_id(signer['node_id'], 32) or not hex_id(signer['signer_id'], 64) or
                    not isinstance(signer['hostname'], str) or not 1 <= len(signer['hostname']) <= 256 or
                    any(not ch.isprintable() for ch in signer['hostname']) or signer['node_id'] in nodes):
                raise ReviewError('Invalid signing device identity.')
            nodes.add(signer['node_id'])
        if signers and old and review.selected is not None and old['state'] == 'awaiting_signature':
            raise ReviewError('A signing attempt cannot be reset by a stale proposal.')
        if state in ('awaiting_signature', 'signed') and review.selected is None:
            raise ReviewError('Wallet Server returned an unsolicited signing result.')
        if state == 'cancelled' and review.last_action != 'cancel':
            raise ReviewError('Wallet Server returned an unexpected cancellation.')
        if state == 'signed':
            verify_signatures(expected, coins, wire['fee_sats'], row['signed_psbt'], row['signed_transaction'])
        elif row['signed_psbt'] is not None or row['signed_transaction'] is not None:
            raise ReviewError('Wallet Server returned a signed result in the wrong state.')
        if state == 'prepared' and review.selected and not signers:
            review.declined = True
        if review.declined and state in ('signed', 'awaiting_signature'):
            raise ReviewError('A declined signing attempt cannot later be revived.')
        review.response = row

    def display(self, review):
        row = review.response
        change = row['resolved']['change']
        return {'id': row['request_id'], 'state': row['state'], 
                'payments': [display_output(p) for p in review.wire['payments']],
                'fee_sats': review.wire['fee_sats'], 'change': display_output(change) if change else None,
                'input_count': len(row['resolved']['inputs']), 'signers': [] if review.declined else row['signers'],
                'declined': review.declined, 'can_retry_sign': bool(review.selected and not review.declined and
                    row['state'] == 'prepared' and row['signers']), 'selected': review.selected}
