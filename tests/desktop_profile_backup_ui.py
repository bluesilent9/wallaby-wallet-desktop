"""Exercise passwordless profile Save and old-server handling from the installed UI."""
import os
from http.server import ThreadingHTTPServer
from threading import Thread

import desktop_ui_smoke as ui


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS','--disable-gpu --disable-dev-shm-usage')
    from PyQt6.QtCore import QTimer,QUrl
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    ui.MODE.update(core=False,server=True,signed_in=True)
    calls=[]
    old=os.environ.get('WALLABY_TEST_OLD_PROFILE_SAVE')=='1'

    class Handler(ui.Handler):
        def do_GET(self):
            if self.path!='/wallet-api/profile/save':
                return super().do_GET()
            value=self.headers.get('X-Wallaby-Profile-Passphrase')
            calls.append(value)
            if old:
                return self.json({'error':'Set a backup passphrase to include the Bitaroo API keys.'},428)
            body=b'fixture archive bytes only'
            self.send_response(200)
            self.send_header('Content-Type','application/x-7z-compressed')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    app=QApplication(['wallaby-profile-crypto-fixture'])
    view=QWebEngineView()
    view.resize(1200,900)
    view.show()
    view.load(QUrl(f'http://127.0.0.1:{server.server_port}/#/admin'))
    downloads=[]
    view.page().profile().downloadRequested.connect(lambda download: (downloads.append(download.downloadFileName()), download.cancel()))
    checks=[
        """(()=>{const card=document.querySelector('.profile-management');
          const save=card&&[...card.querySelectorAll('button')].find(b=>b.textContent.trim()==='Save');
          if(!save||save.disabled||card.querySelector('h2').textContent!=='Wallet Dashboard Profile')return false;save.click();return true;})()""",
        """!document.querySelector('dialog[open] input[type=password]') &&
          document.querySelector('.profile-management')?.textContent.includes("""+
        repr('Update Dashboard to V2 Build 1' if old else 'Profile download ready')+""")"""
    ]
    index=0
    def tick():
        view.page().runJavaScript(checks[index],handle)
    def handle(result):
        nonlocal index
        if result:index+=1
        if index==len(checks):app.exit(0)
        else:QTimer.singleShot(120,tick)
    try:
        QTimer.singleShot(15000,lambda:app.exit(1))
        QTimer.singleShot(250,tick)
        assert app.exec()==0,index
        assert calls==[None],calls
        assert downloads==([] if old else ['profile.7z']),downloads
        print('Qt verified one save request, no password prompt, and correct file or upgrade message.')
    finally:
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    main()
