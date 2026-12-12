"""Qt check for the Administration chooser and offline-only management."""
import json
import os
from pathlib import Path
from runpy import run_path
import sys
from threading import Thread
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

from desktop_ui_smoke import Handler, ROOT, MODE, USERS, USER

STATUS = {'Ben': True}
CHANGES = []


class AdministrationFixture(Handler):
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/wallet-api/presence':
            return self.json({'account_presence_version':1,'users':[
                {**u,'account_signed_in':STATUS.get(u['name'],u['id']==USER['id']),
                 'online':False,'presence':'offline'} for u in USERS]})
        return super().do_GET()

    def do_POST(self):
        path=urlsplit(self.path).path
        if path in ('/wallet-api/users/delete','/wallet-api/users/save'):
            length=int(self.headers.get('Content-Length','0'))
            CHANGES.append(json.loads(self.rfile.read(length)))
            return self.json({'loaded':True,'users':USERS,'user':USER})
        return super().do_POST()


def main():
    MODE.update(server=True,core=False,signed_in=True)
    os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS','--disable-gpu --disable-dev-shm-usage')
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    from PyQt6.QtCore import QEventLoop,QPoint,QTimer,QUrl,Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    app=QApplication(['wallaby-admin-ui'])
    server=ThreadingHTTPServer(('127.0.0.1',0),AdministrationFixture)
    server.daemon_threads=True
    Thread(target=server.serve_forever,daemon=True).start()
    view=QWebEngineView()
    view.resize(1350,950)
    view.show()

    def load():
        view.setUrl(QUrl(f'http://127.0.0.1:{server.server_port}/#/admin'))

    sys.path.insert(0,str(ROOT/'src'))
    from desktop_broker import VERSION
    with patch.dict(os.environ),patch('runtime.ensure_current_monitor'),patch('subprocess.run'),          patch('desktop_broker.call',side_effect=lambda action:{'version':VERSION} if action=='health' else {}),          patch('secure_bridge.start'),patch('secure_bridge.call',side_effect=lambda *_:load()),          patch.object(sys,'argv',['wallaby-wallet-desktop']):
        run_path(str(ROOT/'src/desktop_start.py'),run_name='__main__')

    def js(code):
        values=[]
        loop=QEventLoop()
        view.page().runJavaScript(code,lambda v:(values.append(v),loop.quit()))
        QTimer.singleShot(2000,loop.quit)
        loop.exec()
        return values[0] if values else None

    def wait(code):
        for _ in range(80):
            if js(code):return
            QTest.qWait(100)
        raise AssertionError((code,js("[...document.querySelectorAll('.profile-chooser button')].map(b=>[b.textContent,b.getAttribute('aria-label'),b.disabled])")))

    try:
        own='document.querySelector(\'button[aria-label="Edit Alice"]\')'
        bob='document.querySelector(\'button[aria-label="Edit Ben"]\')'
        remove='document.querySelector(\'button[aria-label="Delete Ben"]\')'
        wait(own+"?.hidden && !document.querySelector('.family-admin-list')")
        assert js("document.querySelector('[aria-label=\"Choose user\"] .family-actions').firstElementChild.textContent")=='Log out'
        wait("!!document.querySelector('[aria-label=\"Account password and recovery\"]')")
        js("document.querySelector('#user-administration button[aria-label=\"Next user\"]').click()")
        wait(bob+"?.hidden && "+remove+"?.hidden")
        STATUS['Ben']=False
        wait(bob+" && !"+bob+".hidden && !"+remove+".hidden && !"+bob+".disabled && !"+remove+".disabled")
        js(bob+".click()")
        wait("document.querySelector('#user-editor-title')?.textContent==='Edit Ben'")
        assert js("""(()=>{const p=document.querySelector('.family-profile-preview'),a=p.firstElementChild;
          const text=a.nextElementSibling;
          return text.textContent==='Profile preview' &&
            getComputedStyle(p).flexDirection==='column' &&
            getComputedStyle(p).alignItems==='center' &&
            ![...document.querySelectorAll('dialog[open] button')].some(b=>b.textContent==='Close');})()""")
        js("document.querySelector('#family-name').value='Unsaved fixture edit'")
        QTest.mouseClick(view.focusProxy() or view,Qt.MouseButton.LeftButton,pos=QPoint(8,8))
        wait("!document.querySelector('#user-editor-title')")
        assert not CHANGES
        js(bob+".click()")
        wait("document.querySelector('#family-name')?.value==='Ben'")
        QTest.mouseClick(view.focusProxy() or view,Qt.MouseButton.LeftButton,pos=QPoint(8,8))
        wait("!document.querySelector('#user-editor-title')")
        js("[...document.querySelectorAll('#main button')].find(b=>b.textContent==='Create User').click()")
        wait("document.querySelector('#user-editor-title')?.textContent==='Create User'&&!document.querySelector('#family-name').value")
        js("document.querySelector('#family-name').value='Unsaved synthetic user'")
        QTest.mouseClick(view.focusProxy() or view,Qt.MouseButton.LeftButton,pos=QPoint(8,8))
        wait("!document.querySelector('#user-editor-title')")
        assert not CHANGES
        STATUS['Ben']=True
        wait(bob+"?.hidden && "+remove+"?.hidden")
        print('Administration chooser, account-session gating, centred preview and clicking away without saves passed.')
    finally:
        view.close()
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    main()
