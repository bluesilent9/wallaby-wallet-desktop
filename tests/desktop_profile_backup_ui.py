"""Exercise the packaged profile save passphrase flow without a live account."""
import base64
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

    class Handler(ui.Handler):
        def do_GET(self):
            if self.path!='/wallet-api/profile/save':
                return super().do_GET()
            value=self.headers.get('X-Wallaby-Profile-Passphrase')
            calls.append(value)
            if value is None:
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
    checks=[
        """(()=>{const card=document.querySelector('.profile-management');
          const save=card&&[...card.querySelectorAll('button')].find(b=>b.textContent.trim()==='Save');
          if(!save||save.disabled)return false;save.click();return true;})()""",
        """(()=>{const dialog=document.querySelector('dialog[aria-label="Set a backup passphrase"][open]');
          if(!dialog)return false;const inputs=dialog.querySelectorAll('input[type=password]');
          if(inputs.length!==2)return false;
          for(const input of inputs)input.value='Synthetic Qt backup phrase';
          dialog.querySelector('[type=submit]').click();return true;})()""",
        """document.querySelector('.profile-management')?.textContent.includes('Profile download ready')"""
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
        assert calls[0] is None and len(calls)==2
        assert base64.urlsafe_b64decode(calls[1]+'='*(-len(calls[1])%4))==b'Synthetic Qt backup phrase'
        print('Qt verified a profile save requests and confirms a backup passphrase only when needed.')
    finally:
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    main()
