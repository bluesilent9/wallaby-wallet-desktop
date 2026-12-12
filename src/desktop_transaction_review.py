"""Protected, independent verification of Desktop fixed-amount native SegWit plans."""
from dataclasses import dataclass
import base64
import re

from vendor.embit.base import EmbitError
from vendor.embit.descriptor import Descriptor
from vendor.embit.networks import NETWORKS
from vendor.embit.ec import PublicKey, Signature
from vendor.embit.hashes import hash160
from vendor.embit.script import Script, Witness, address_to_scriptpubkey, p2pkh_from_p2wpkh
from vendor.embit.transaction import Transaction
from wallet_ops import MAX_SATS, rpc, sats

MAX_INPUTS = 32
MAX_OUTPUTS = 32
MAX_WIRE = 512 * 1024
NETWORKS_BY_CHAIN = {'main': 'main', 'test': 'test', 'signet': 'signet', 'regtest': 'regtest', 'testnet4': 'test'}


class ReviewError(ValueError):
    pass


def p2wpkh(script):
    return len(script) == 22 and script[:2] == b'\x00\x14'


def units(value, label, minimum=1):
    if type(value) is not int or not minimum <= value <= MAX_SATS:
        raise ReviewError(f'Invalid {label}.')
    return value


def script_bytes(value):
    if not isinstance(value, str) or len(value) != 44 or not re.fullmatch(r'[0-9a-f]{44}', value):
        raise ReviewError('Only ordinary native SegWit v0 single-signature scripts are supported.')
    result = bytes.fromhex(value)
    if not p2wpkh(result):
        raise ReviewError('Only ordinary native SegWit v0 single-signature scripts are supported.')
    return result


def address_script(chain, address):
    if chain not in NETWORKS_BY_CHAIN or not isinstance(address, str) or not 14 <= len(address) <= 90:
        raise ReviewError('Enter the independently verified destination address for this Bitcoin network.')
    try:
        script = address_to_scriptpubkey(address)
        if script.script_type() not in ('p2wpkh', 'p2pkh') or script.address(NETWORKS[NETWORKS_BY_CHAIN[chain]]) != address:
            raise ValueError()
        return script.data
    except (ValueError, EmbitError, TypeError):
        raise ReviewError('Enter a native SegWit v0 or P2PKH address for this Bitcoin network.') from None


def ready_chain(core):
    info = rpc(core, 'getblockchaininfo', timeout=5)
    if (info.get('chain') not in NETWORKS_BY_CHAIN or info.get('initialblockdownload') is not False or
            type(info.get('blocks')) is not int or type(info.get('headers')) is not int or
            info['blocks'] < 0 or info['blocks'] != info['headers']):
        raise ReviewError('A synchronised local Bitcoin Core node is required to verify this transaction.')
    return info


def own_script(core, wallet, address, script, *, change=False):
    info = rpc(core, 'getaddressinfo', [address], wallet, timeout=5)
    if (info.get('ismine') is not True or info.get('solvable') is not True or
            info.get('iswatchonly') is True or info.get('ischange') is not change or
            script_bytes(info.get('scriptPubKey')) != script):
        raise ReviewError('The local wallet did not verify the required ownership or change policy.')


def change_policy(core, wallet, rows, chain):
    candidates = [row for row in rows if row.get('active') and row.get('internal') and row['desc'].startswith('wpkh(')]
    if len(candidates) != 1:
        raise ReviewError('The local source must have one unambiguous active native SegWit change descriptor.')
    item = candidates[0]
    try:
        index = item.get('next_index', item.get('next'))
        if type(index) is not int or not 0 <= index < 2**31:
            raise ValueError()
        derived = Descriptor.from_string(item['desc']).derive(index).script_pubkey()
        address = derived.address(NETWORKS[NETWORKS_BY_CHAIN[chain]])
        script = address_script(chain, address)
    except (ValueError, KeyError, TypeError, EmbitError):
        raise ReviewError('The active local change script could not be derived.') from None
    own_script(core, wallet, address, script, change=True)
    return address, script, index


@dataclass(frozen=True)
class Coin:
    txid: str
    vout: int
    sats: int
    script: bytes
    address: str


def confirmed(core, coin):
    row = rpc(core, 'gettxout', [coin.txid, coin.vout, True], timeout=5)
    if (not row or type(row.get('confirmations')) is not int or row['confirmations'] < 1 or
            (row.get('coinbase') and row['confirmations'] < 101) or sats(row['value']) != coin.sats or
            script_bytes(row['scriptPubKey']['hex']) != coin.script):
        raise ReviewError('A selected input is no longer confirmed, unspent, or equal to its reviewed local output.')


def parse_tx(data, *, previous=False):
    try:
        if not 1 <= len(data) <= MAX_WIRE:
            raise ValueError()
        transaction = Transaction.parse(data)
        if transaction.serialize() != data or not transaction.vin or not transaction.vout:
            raise ValueError()
        if not previous and (len(transaction.vin) > MAX_INPUTS or len(transaction.vout) > MAX_OUTPUTS + 1):
            raise ValueError()
        return transaction
    except (ValueError, OverflowError, EmbitError, IndexError, AssertionError, RuntimeError):
        raise ReviewError('Invalid or unsupported Bitcoin transaction bytes.') from None


def previous_output(binary, coin):
    previous = parse_tx(binary, previous=True)
    if previous.txid().hex() != coin.txid or coin.vout >= len(previous.vout):
        raise ReviewError('The previous transaction does not match the confirmed local outpoint.')
    output = previous.vout[coin.vout]
    if output.value != coin.sats or output.script_pubkey.data != coin.script:
        raise ReviewError('The previous transaction disagrees with the locally verified input.')


class Packet:
    """Bounded PSBT envelope. Bitcoin Core independently parses BIP174 semantics."""
    def __init__(self, raw):
        self.raw = raw
        self.position = 5

    def take(self, size):
        end = self.position + size
        if end > len(self.raw):
            raise ReviewError('Truncated PSBT.')
        data = self.raw[self.position:end]
        self.position = end
        return data

    def compact(self):
        marker = self.take(1)[0]
        if marker < 253:
            return marker
        size, minimum = {253: (2, 253), 254: (4, 65536), 255: (8, 2**32)}[marker]
        value = int.from_bytes(self.take(size), 'little')
        if value < minimum:
            raise ReviewError('Noncanonical PSBT field length.')
        return value

    def mapping(self, allowed):
        fields = {}
        while (length := self.compact()):
            key = self.take(length)
            if key in fields or not allowed(key):
                raise ReviewError('PSBT contains an unexpected, duplicate or unsupported field.')
            fields[key] = self.take(self.compact())
        return fields


def decoded_packet(packet, expected, expected_fee, *, signed=False):
    if not isinstance(packet, str) or not 8 <= len(packet) <= 4 * MAX_WIRE // 3 + 4:
        raise ReviewError('Invalid or oversized PSBT.')
    try:
        raw = base64.b64decode(packet, validate=True)
    except (ValueError, TypeError):
        raise ReviewError('Invalid PSBT encoding.') from None
    if len(raw) > MAX_WIRE or not raw.startswith(b'psbt\xff') or base64.b64encode(raw).decode() != packet:
        raise ReviewError('Invalid PSBT encoding.')
    fields = Packet(raw)
    tx_bytes = fields.mapping(lambda key: key == b'\x00').get(b'\x00')
    if tx_bytes != expected:
        raise ReviewError('The PSBT changed the exact reviewed Bitcoin transaction.')
    tx = parse_tx(tx_bytes)
    if tx.is_segwit or any(item.script_sig.data for item in tx.vin):
        raise ReviewError('Unexpected transaction input or script.')

    coins, signatures = [], []
    for txin in tx.vin:
        scope = fields.mapping(lambda key: key in (b'\x00', b'\x01') or signed and key == b'\x08')
        prev = parse_tx(scope.get(b'\x00', b''), previous=True)
        if prev.txid() != txin.txid or txin.vout >= len(prev.vout):
            raise ReviewError('The PSBT previous transaction does not bind to its input.')
        output = prev.vout[txin.vout]
        spk = script_bytes(output.script_pubkey.data.hex())
        coins.append(Coin(txin.txid.hex(), txin.vout, units(output.value, 'input amount'),
                          spk, output.script_pubkey.address(NETWORKS['main'])))
        if scope.get(b'\x01') != output.serialize():
            raise ReviewError('The PSBT witness output disagrees with the previous transaction.')
        if signed:
            encoded = scope.get(b'\x08', b'')
            try:
                if not 1 <= len(encoded) <= 109:
                    raise ValueError()
                witness = Witness.parse(encoded)
                der, pub = witness.items
                if witness.serialize() != encoded or len(pub) != 33 or pub[0] not in (2, 3) or not der or der[-1] != 1:
                    raise ValueError()
            except (ValueError, EmbitError, IndexError, RuntimeError):
                raise ReviewError('The signed PSBT needs one canonical SIGHASH_ALL witness per input.') from None
            signatures.append((pub, der))
    for _ in tx.vout:
        fields.mapping(lambda key: False)
    if fields.position != len(raw):
        raise ReviewError('Trailing PSBT data.')
    total = sum(coin.sats for coin in coins)
    if total > MAX_SATS or total - sum(output.value for output in tx.vout) != expected_fee:
        raise ReviewError('The PSBT does not pay the exact reviewed fee.')
    return (tx, coins, signatures) if signed else (tx, coins)


def verify_signatures(expected, coins, fee, packet, raw_hex):
    tx, signed_coins, signatures = decoded_packet(packet, expected, fee, signed=True)
    if coins != signed_coins or not isinstance(raw_hex, str) or not 2 <= len(raw_hex) <= 2 * MAX_WIRE:
        raise ReviewError('The signing result changed its prevouts or has invalid final bytes.')
    try:
        binary = parse_tx(bytes.fromhex(raw_hex))
        for index, (coin, (pub, der)) in enumerate(zip(coins, signatures)):
            if hash160(pub) != coin.script[2:]:
                raise ReviewError('The signing key does not own the reviewed input.')
            message = tx.sighash_segwit(index, p2pkh_from_p2wpkh(Script(coin.script)), coin.sats, sighash=1)
            signature = Signature.parse(der[:-1])
            if signature.serialize() != der[:-1] or not PublicKey.parse(pub).verify(signature, message):
                raise ReviewError('A returned signature failed independent verification.')
            tx.vin[index].witness = Witness([der, pub])
    except (EmbitError, ValueError, TypeError, IndexError, AssertionError, RuntimeError):
        raise ReviewError('The returned signature or witness is invalid.') from None
    if tx.serialize() != binary.serialize() or raw_hex != binary.serialize().hex():
        raise ReviewError('The final signed bytes differ from the verified PSBT.')


def verify_signer(core, wallet, review, packet, expected):
    if ready_chain(core)['chain'] != 'main':
        raise ReviewError('Confirm this payment with a synchronised mainnet Bitcoin Core node.')
    wallet_info = rpc(core, 'getwalletinfo', [], wallet, timeout=5)
    rows = rpc(core, 'listdescriptors', [False], wallet, timeout=5)['descriptors']
    if (wallet_info.get('private_keys_enabled') is not True or wallet_info.get('descriptors') is not True or
            wallet_info.get('scanning') is not False or wallet_info.get('external_signer') or
            not rows or not all(row['desc'].startswith('wpkh(') for row in rows)):
        raise ReviewError('The local source is not a ready native SegWit private-key-enabled wallet.')
    tx, coins = decoded_packet(packet, expected, review['fee_sats'])
    # Core's vetted parser and embit must interpret the candidate identically.
    decoded = rpc(core, 'decodepsbt', [packet], timeout=5)
    if decoded['tx']['txid'] != tx.txid().hex() or sats(decoded['fee']) != review['fee_sats']:
        raise ReviewError('Bitcoin Core decoded a different transaction or fee.')
    available = {(row['txid'], row['vout']): row for row in rpc(core, 'listunspent',
                 [1, 9999999, sorted({coin.address for coin in coins}), False], wallet, timeout=5)}
    for coin in coins:
        row = available.get((coin.txid, coin.vout), {})
        if any(row.get(flag) is not True for flag in ('safe', 'spendable', 'solvable')):
            raise ReviewError('Every selected input must be safely spendable by this exact wallet.')
        confirmed(core, coin)
        facts = rpc(core, 'getaddressinfo', [coin.address], wallet, timeout=5)
        own_script(core, wallet, coin.address, coin.script, change=facts.get('ischange') is True)
        try:
            raw = rpc(core, 'getrawtransaction', [coin.txid, False], timeout=5)
        except ValueError:
            raw = rpc(core, 'gettransaction', [coin.txid, True], wallet, timeout=5)['hex']
        if not isinstance(raw, str) or len(raw) > 2 * MAX_WIRE:
            raise ReviewError('The full previous transaction is unavailable on local Bitcoin Core.')
        previous_output(bytes.fromhex(raw), coin)
    change = review['change']
    if change:
        _, local_script, local_index = change_policy(core, wallet, rows, 'main')
        if local_script.hex() != change['script'] or local_index != change['index']:
            raise ReviewError('The candidate uses a different change script from the active local policy.')
    for payment in review['payments']:
        address = Script(bytes.fromhex(payment['script'])).address(NETWORKS['main'])
        if rpc(core, 'getaddressinfo', [address], wallet, timeout=5).get('ischange') is True:
            raise ReviewError('A payment was mislabelled as an external destination.')
