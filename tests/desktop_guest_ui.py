"""Packaged Qt entry point with isolated guest/Core and authenticated fixtures."""
import json
import os
from pathlib import Path
from runpy import run_path
import sys
from threading import Event, Thread
from unittest.mock import patch
from http.server import ThreadingHTTPServer

from desktop_ui_smoke import Handler, ROOT, MODE, USER

GUEST_TXID = 'a'*64
LATE_TXID = 'b'*64
MISSING_TXID = 'd'*64
UNINDEXED_TXID = 'e'*64
PENDING_STARTED = Event()
LATE_STARTED = Event()
LATE_RELEASE = Event()
ACCOUNT_LOOKUP_STARTED = Event()
ACCOUNT_LOOKUP_RELEASE = Event()
PERSISTENCE = []
PASSWORD_TESTS = []
FEE_REQUESTS = []
GUEST_REFRESHES = []
SERVER_LOOKUPS = []
BLOCK = {'timestamp': 1760000000, 'height': 95, 'weight': 3000000, 'tx_count': 3, 'hash': 'c'*64}
PROJECTION = {'weight': 3320000, 'vsize': 830000, 'median_rate': '2', 'tx_count': 6, 'estimated_minutes': 10}


def transaction_fixture(txid):
    return {'kind': 'transaction', 'available': True, 'query': txid,
            'transaction': {'txid': txid, 'vsize': 120, 'size': 140, 'weight': 480,
                            'version': 2, 'locktime': 0, 'fee': None, 'fee_rate': None,
                            'status': {'confirmed': False, 'confirmations': 0}, 'vin': [], 'vout': []}}


class GuestFixture(Handler):
    def do_GET(self):
        if self.path.startswith('/wallet-api/explorer?'):
            ACCOUNT_LOOKUP_STARTED.set()
            ACCOUNT_LOOKUP_RELEASE.wait(12)
            return self.json(transaction_fixture(self.path.split('q=', 1)[1]))
        if self.path.startswith('/wallet-api/fees'):
            FEE_REQUESTS.append(self.path)
            return self.json({'mempool_transactions': 0, 'recent_blocks': [BLOCK]})
        return super().do_GET()

    def do_POST(self):
        length = int(self.headers.get('Content-Length', '0'))
        data = json.loads(self.rfile.peek(length)[:length] if length else b'{}')
        if self.path == '/desktop/api/logout':
            MODE['signed_in'] = False
            return self.json({'loaded': True, 'user': None, 'users': [USER]})
        if self.path.startswith('/desktop/api/mempool.'):
            PERSISTENCE.append((self.path, data))
            return self.json({})
        if self.path == '/desktop/api/local':
            action = data['action']
            if action == 'wallets':
                return self.json({'wallets': [
                    {'wallet': 'Locked fixture', 'descriptor_id': 'd'*64, 'sats': '10000',
                     'private_keys_enabled': True, 'password_test_supported': True},
                    {'wallet': 'Extinct Watch fixture', 'descriptor_id': 'e'*64, 'sats': '20000',
                     'private_keys_enabled': False, 'password_test_supported': False},
                    {'wallet': 'Unencrypted fixture', 'descriptor_id': 'f'*64, 'sats': '30000',
                     'private_keys_enabled': True, 'password_test_supported': False}]})
            if action == 'password.test':
                PASSWORD_TESTS.append(data['data']['wallet'])
                return self.json({'result': 'incorrect'})
            if action == 'mempool.guest.snapshot':
                payload = data['data']
                GUEST_REFRESHES.append(payload)
                if not isinstance(payload, dict) or set(payload) != {'refresh'} or type(payload['refresh']) is not bool:
                    return self.json({'error': 'Invalid guest Mempool request.'}, 400)
                PENDING_STARTED.set()
                if MODE['feed']=='server_unavailable':
                    return self.json({'error':'This data is unavailable through Wallet Server.'},400)
                if MODE['feed']=='unavailable':
                    return self.json({'network_error': True, 'warning': 'Synthetic Core outage'})
                if MODE['feed']=='loading':
                    return self.json({'loading': True})
                if MODE['feed']=='failed':
                    return self.json({'projection_error':'Synthetic projection failure',
                                      'mempool_transactions': 6, 'recent_blocks': [BLOCK]})
                recent = ([{**BLOCK, 'height': 96, 'weight': 2000000, 'hash': 'f'*64}, BLOCK]
                          if MODE.get('next_block') else [BLOCK])
                return self.json({'mempool_transactions': 0 if MODE['feed']=='empty' else 6,
                                  'recent_blocks': recent,
                                  'projected_blocks': [] if MODE['feed']=='empty' else [PROJECTION]})
            if action == 'mempool.guest.transaction':
                txid = data['data']['txid']
                if txid == LATE_TXID:
                    LATE_STARTED.set()
                    LATE_RELEASE.wait(8)
                if MODE['server'] and not MODE['signed_in']:
                    SERVER_LOOKUPS.append(txid)
                    return self.json({'txid':txid,'status':'confirmed','block_height':95,'block_hash':BLOCK['hash']})
                if txid in (MISSING_TXID,UNINDEXED_TXID):
                    return self.json({'kind':'transaction','available':False,'query':txid,
                                      'status':'not_found' if txid==MISSING_TXID else 'unavailable',
                                      'message':'Fixture lookup unavailable.'})
                return self.json(transaction_fixture(txid))
        return super().do_POST()


def main():
    MODE.update(core=True, server=False, signed_in=False, feed='loading')
    os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS', '--disable-gpu --disable-dev-shm-usage')
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PyQt6.QtCore import QEventLoop, QPoint, QTimer, QUrl, Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    app = QApplication(['wallaby-guest-test'])
    server = ThreadingHTTPServer(('127.0.0.1', 0), GuestFixture)
    Thread(target=server.serve_forever, daemon=True).start()
    view = QWebEngineView()
    view.resize(1650, 900)
    view.show()
    sys.path.insert(0, str(ROOT/'src'))
    import desktop_broker

    def load():
        view.setUrl(QUrl(f'http://127.0.0.1:{server.server_port}/#/connectivity'))

    with patch.dict(os.environ), patch('runtime.ensure_current_monitor'), patch('subprocess.run'), \
            patch('desktop_broker.call', side_effect=lambda action: {'version': desktop_broker.VERSION} if action=='health' else {}), \
            patch('secure_bridge.start'), patch('secure_bridge.call', side_effect=lambda *_:load()) as worker, \
            patch.object(sys, 'argv', ['wallaby-wallet-desktop']):
        run_path(str(ROOT/'src/desktop_start.py'), run_name='__main__')
        worker.assert_called_once_with('ui.open','desktop')

    def js(code):
        loop, result = QEventLoop(), []
        view.page().runJavaScript(code, lambda value: (result.append(value), loop.quit()))
        QTimer.singleShot(2000, loop.quit)
        loop.exec()
        return result[0] if result else None

    def until(code):
        for _ in range(60):
            if result := js(code):
                return result
            QTest.qWait(100)
        raise AssertionError(f'Fixture condition timed out: {code}')

    def search(txid):
        js(f"""document.querySelector('#track-txid').value={json.dumps(txid)};
          document.querySelector('#track-txid').dispatchEvent(new Event('input'));
          document.querySelector('.node-track-form button').click();""")

    def pointer(element):
        x, y = js(f'''(()=>{{const n={element};n.scrollIntoView({{block:'nearest'}});
          const r=n.getBoundingClientRect();return [Math.floor(r.x+r.width/2),Math.floor(r.y+r.height/2)];}})()''')
        target=view.focusProxy() or view
        QTest.mouseMove(target, QPoint(x, y))
        QTest.qWait(100)

    checks = []
    try:
        until("!!document.querySelector('[data-connection=core].connection-green')")
        js("location.hash='/balances'")
        until("document.querySelectorAll('.balance-card').length===3")
        assert js("""[...document.querySelectorAll('.balance-card')].map(card=>
          card.querySelector('button[aria-label="Test wallet password"]').disabled)""")==[False,True,True]
        checks.append('locked encrypted wallet enabled; Extinct Watch and unencrypted wallets disabled')
        js("""document.querySelectorAll('button[aria-label="Test wallet password"]')[1].click();
              document.querySelectorAll('button[aria-label="Test wallet password"]')[2].click();""")
        assert not PASSWORD_TESTS
        for label in ['Make Extinct','Archive','Rename','Delete local wallet','Test wallet password']:
            selector=json.dumps(f'.balance-card:first-child button[aria-label="{label}"]')
            card="document.querySelector('.balance-card')"
            pointer(card+'.querySelector("strong")')
            assert js("getComputedStyle(document.querySelector('.balance-card .balance-btc')).display")== 'none'
            assert js("[...document.querySelectorAll('.desktop-action-tip')].every(t=>getComputedStyle(t).display==='none')")
            pointer(f'document.querySelector({selector})')
            assert js(f'''(()=>{{const b=document.querySelector({selector}),t=b.parentElement.querySelector('[role=tooltip]');
              const a=b.getBoundingClientRect(),r=t.getBoundingClientRect();
              return !b.title&&getComputedStyle(t).display!=='none'&&r.y>=a.bottom&&r.x>a.left&&
                [...document.querySelectorAll('.desktop-action-tip')].filter(n=>getComputedStyle(n).display!=='none').length===1;
            }})()'''), label
        checks.append('five action tooltips are exclusive and placed below/right; body stays hidden')
        pointer("document.querySelector('[data-route=fees]')")
        assert js("getComputedStyle(document.querySelector('.balance-card .balance-btc')).visibility")=='visible'
        js("location.hash='/fees'")
        until("document.querySelectorAll('[data-placeholder=LOADING] .node-block-loading').length===6")
        for _ in range(20):
            if PENDING_STARTED.is_set():
                break
            QTest.qWait(75)
        assert PENDING_STARTED.is_set()
        assert js("document.querySelector('#track-txid').maxLength") == 64
        assert js("document.querySelector('.confirmation-clock')===null")
        loading_y=js("""(()=>{const label=document.querySelector('.pending-blocks .node-block-loading');
           return label.getBoundingClientRect().y-label.parentElement.getBoundingClientRect().y;})()""")
        out = Path(sys.argv[1])
        out.mkdir(parents=True,exist_ok=True)
        js("document.querySelector('.node-block-panel').scrollIntoView({block:'center'})")
        QTest.qWait(150)
        view.grab().save(str(out/'Guest-Mempool-loading.png'))
        MODE['feed']='unavailable'
        until("document.querySelectorAll('[data-placeholder=UNAVAILABLE]').length===6")
        assert any(payload == {'refresh': False} for payload in GUEST_REFRESHES), GUEST_REFRESHES
        unavailable_y=js("""(()=>{const label=document.querySelector('.pending-blocks [data-placeholder=UNAVAILABLE] .node-block-main');
           if(!label)return null;
           return label.getBoundingClientRect().y-label.parentElement.getBoundingClientRect().y;})()""")
        assert unavailable_y is not None and abs(unavailable_y-loading_y)<1,(unavailable_y,loading_y)
        assert js("""[...document.querySelectorAll('[data-placeholder=UNAVAILABLE]')].every(cube=>{
            const label=cube.querySelector('.node-block-main'), a=cube.getBoundingClientRect();
            if (!label) return false;const b=label.getBoundingClientRect();
            return b.top>=a.top&&b.bottom<=a.bottom&&label.scrollWidth<=label.clientWidth&&getComputedStyle(label).animationName==='none';
        })""")
        assert not js("document.querySelector('.fees-page').textContent.includes('Invalid guest Mempool request')")
        MODE['feed']='failed'
        js("document.querySelector('#refresh-fees').click()")
        until("document.querySelector('.node-block-panel').textContent.includes('Synthetic projection failure')")
        assert js("document.querySelectorAll('.pending-blocks [data-placeholder=UNAVAILABLE]').length")==3
        assert js("document.querySelector('.mined-block[data-block-height=\"95\"] .cube-refilling')!==null")
        until("document.querySelector('.mined-block[data-block-height=\"95\"] .cube-frame').dataset.sprite==='green:75'")
        QTest.qWait(180)
        MODE['feed']='ready'
        js("document.querySelector('#refresh-fees').click()")
        until("!!document.querySelector('.pending-blocks .node-block-rate')")
        ready_y=js("""(()=>{const label=document.querySelector('.pending-blocks .node-block-main');
           return label.getBoundingClientRect().y-label.parentElement.getBoundingClientRect().y;})()""")
        assert abs(ready_y-loading_y)<1,(ready_y,loading_y)
        checks.append('routine signed-out refresh sends false; loading and unavailable labels stay on their cubes')
        search(MISSING_TXID)
        until("document.querySelector('.confirmation-clock')?.classList.contains('clock-missing')")
        search(UNINDEXED_TXID)
        until("document.querySelector('.confirmation-clock')?.getAttribute('aria-label')==='Transaction status unavailable'")
        assert not js("document.querySelector('.confirmation-clock')?.classList.contains('clock-missing')")
        search(GUEST_TXID)
        until("!!document.querySelector('.node-track-marker')&&document.querySelector('.node-explorer').textContent.includes('Unconfirmed')")
        assert js("document.querySelector('.confirmation-clock').classList.contains('clock-unconfirmed')")
        MODE['next_block']=True
        js("document.querySelector('#refresh-fees').click()")
        until("document.querySelector('.mined-block[data-block-height=\"96\"] .cube-frame')?.dataset.sprite==='green:50'")
        assert js("document.querySelector('.mined-block[data-block-height=\"95\"] .cube-frame').dataset.sprite==='green:75' && !document.querySelector('.mined-block .cube-refilling')")
        checks.append('Mempool fills green once, keeps settled amounts through a new block, and distinguishes clock states')
        assert not FEE_REQUESTS and not PERSISTENCE
        MODE['feed']='empty'
        QTest.qWait(400)
        js("document.querySelector('#refresh-fees').click()")
        until("document.querySelectorAll('.pending-blocks [data-placeholder=EMPTY]').length===3")
        checks.append('guest TXID and loaded-empty states use local fixtures with no server fee or persistence calls')
        search(LATE_TXID)
        for _ in range(20):
            if LATE_STARTED.is_set():
                break
            QTest.qWait(75)
        assert LATE_STARTED.is_set()
        MODE.update(server=True,signed_in=True)
        js("WallabyDesktop.poll(true)")
        until("document.querySelector('#track-txid')?.maxLength===180")
        LATE_RELEASE.set()
        QTest.qWait(550)
        assert js("document.querySelector('#track-txid').value===''&&!document.querySelector('.node-explorer')")
        assert all(not data for _,data in PERSISTENCE),PERSISTENCE
        checks.append('late guest lookup is discarded after sign-in')
        search(LATE_TXID)
        for _ in range(20):
            if ACCOUNT_LOOKUP_STARTED.is_set():
                break
            QTest.qWait(75)
        assert ACCOUNT_LOOKUP_STARTED.is_set()
        js("location.hash='/admin'")
        until("[...document.querySelectorAll('#main button')].some(n=>n.textContent==='Log out')")
        js("[...document.querySelectorAll('#main button')].find(n=>n.textContent==='Log out').click()")
        until("!!document.querySelector('.profile-chooser')&&!([...document.querySelectorAll('#main button')].some(n=>n.textContent==='Log out'))")
        js("WallabyDesktop.poll(true)")
        QTest.qWait(500)
        js("location.hash='/fees'")
        until("document.querySelector('#track-txid')?.maxLength===64")
        ACCOUNT_LOOKUP_RELEASE.set()
        QTest.qWait(550)
        assert js("document.querySelector('#track-txid').value===''&&!document.querySelector('.node-explorer')")
        assert all(not data for _,data in PERSISTENCE),PERSISTENCE
        checks.append('sign-out discards a late account lookup and starts a fresh guest session')

        assert js("document.querySelector('.fees-page').textContent.includes('through Wallet Server')")
        until("document.querySelector('#refresh-fees')?.disabled===false")
        MODE['feed']='server_unavailable'
        js("document.querySelector('#refresh-fees').click()")
        until("document.querySelector('.fees-page').textContent.includes('Fee refresh failed')")
        assert js("document.querySelectorAll('.pending-blocks [data-placeholder=UNAVAILABLE]').length") == 3
        old_document = js("performance.timeOrigin")
        view.reload()
        until(f"performance.timeOrigin!=={old_document}&&document.querySelectorAll('[data-placeholder=UNAVAILABLE]').length===6")
        assert js("document.querySelector('.fees-page').textContent.includes('through Wallet Server')")
        MODE['feed']='ready'
        js("document.querySelector('#refresh-fees').click()")
        until("!!document.querySelector('.pending-blocks .node-block-rate')")
        search(GUEST_TXID)
        until("document.querySelector('.fees-page').textContent.includes('Confirmed in block 95')")
        assert SERVER_LOOKUPS==[GUEST_TXID],SERVER_LOOKUPS
        checks.append('signed-out Server lookup with local Core enabled; unavailable and recovery retain cube graphics')
        old_document = js("performance.timeOrigin")
        view.reload()
        until(f"performance.timeOrigin!=={old_document}&&!!document.querySelector('#track-txid')")
        until("document.querySelector('#track-txid')?.maxLength===64")
        assert js("document.querySelector('#track-txid').value===''&&!document.querySelector('.node-explorer')")
        checks.append('fresh renderer does not restore guest transaction')
        (out/'guest-checks.json').write_text(json.dumps(checks,indent=2)+'\n')
        print(json.dumps(checks))
    finally:
        LATE_RELEASE.set()
        ACCOUNT_LOOKUP_RELEASE.set()
        view.close()
        server.shutdown()


if __name__=='__main__':
    main()
