"""Launch the packaged Desktop with a saved browser cache containing an old footer."""
import io
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

ROOT = Path(os.environ.get('WALLABY_TEST_INSTALLED_ROOT', Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT/'src'))
from desktop_http import handler
from desktop_version import PACKAGE_VERSION
from loopback import Connection, IPv6HTTPServer, origin

from PyQt6.QtCore import QTimer, QUrl
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication, QMainWindow


def warm_cache(url, root):
    """Use an on-disk profile to plant and then independently load the old footer."""
    app=QApplication(['wallaby-old-build-cache'])
    profile=QWebEngineProfile('previous-build',app)
    profile.setPersistentStoragePath(str(root/'viewer-data'))
    profile.setCachePath(str(root/'viewer-cache'))
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.DiskHttpCache)
    page=QWebEnginePage(profile)
    completed=[]
    def loaded(ok):
        if ok:
            page.runJavaScript("document.querySelector('#app-version')?.textContent",
                               lambda value:(completed.append(value),QTimer.singleShot(250,app.quit)))
        else:
            app.quit()
    page.loadFinished.connect(loaded)
    page.load(QUrl(url))
    QTimer.singleShot(10000,app.quit)
    app.exec()
    assert completed==['V1 BUILD 22'],completed
    from PyQt6 import sip
    sip.delete(page)


def verify(expected):
    with tempfile.TemporaryDirectory(prefix='wallaby-build-ui-') as directory:
        root=Path(directory)
        owner=SimpleNamespace(view_token='test-view-token',view_native_token='test-native-token')
        base=handler(owner)
        previous_requests=[]
        cache_only=True

        class Fixture(base):
            def do_GET(self):
                path=urlsplit(self.path)
                if cache_only and path.path=='/':
                    previous_requests.append(path.query)
                    document=b'<!doctype html><title>Previous build</title><div id="app-version">V1 BUILD 22</div>'
                    self.send_response(200)
                    self.send_header('Content-Type','text/html')
                    self.send_header('Cache-Control','public, max-age=3600')
                    self.send_header('Content-Length',str(len(document)))
                    self.end_headers()
                    self.wfile.write(document)
                    return
                if path.path=='/desktop/api/state':
                    return self.reply(200,{'core':False,'server':False,'chain':None,'settings':{}})
                if path.path=='/desktop/api/report':
                    return self.reply(200,None)
                super().do_GET()

        with IPv6HTTPServer(('::1',0),Fixture) as server:
            listener=threading.Thread(target=server.serve_forever,daemon=True)
            listener.start()
            server.token='test-agent'
            url=origin(server.server_port)
            start=url+'/?build='+PACKAGE_VERSION+'#/connectivity'
            for _ in range(2):
                subprocess.run([sys.executable,__file__,'--warm',start,str(root)],check=True,timeout=15)
            assert previous_requests==['build='+PACKAGE_VERSION],previous_requests
            assert any(path.is_file() for path in (root/'viewer-cache').rglob('*'))
            cache_only=False
            connection=Connection(server.server_port,timeout=4)
            try:
                connection.request('GET','/?build='+PACKAGE_VERSION,headers={'X-Wallaby-Protected-View':owner.view_token})
                response=connection.getresponse()
                assert response.status==200 and response.getheader('Cache-Control')=='no-store'
                html=response.read()
                assert expected.upper().encode() in html and b'V1 BUILD 22' not in html
            finally:
                connection.close()
            with patch.dict(os.environ),patch('runtime.ensure_current_monitor'),patch('subprocess.run'),patch(
                    'desktop_broker.call',side_effect=lambda *_:{'version':PACKAGE_VERSION}),patch('secure_bridge.start'),patch(
                    'secure_bridge.call') as worker,patch.object(sys,'argv',['wallaby-wallet-desktop']):
                run_path(str(ROOT/'src/desktop_start.py'),run_name='__main__')
            worker.assert_called_once_with('ui.open','desktop')

            collected=[]
            real_exec=QApplication.exec

            def inspect():
                window=next(w for w in QApplication.topLevelWidgets() if isinstance(w,QMainWindow))
                view=window.findChild(QWebEngineView)
                def seen(value):
                    if not value:
                        QTimer.singleShot(100,inspect)
                        return
                    profile=view.page().profile()
                    collected.append((value,window.windowTitle(),view.url().toString(),
                                      profile.isOffTheRecord(),profile.httpCacheType()==QWebEngineProfile.HttpCacheType.NoCache))
                    QApplication.exit(0)
                view.page().runJavaScript("""(()=>{
                    const footer=document.querySelector('#app-version'),sidebar=document.querySelector('.sidebar-foot span');
                    return footer&&sidebar&&[footer.textContent,footer.title,sidebar.textContent,document.title];
                })()""",seen)

            def with_test():
                QTimer.singleShot(250,inspect)
                QTimer.singleShot(10000,lambda:QApplication.exit(1))
                return real_exec()

            config={'origin':url,'page':'desktop','token':owner.view_token,'native_token':owner.view_native_token}
            import protected_viewer
            with patch.dict(os.environ),patch('protected_viewer.enforce'),patch('protected_viewer.root',return_value=root),patch(
                    'worker_upgrade.inspect_request',return_value=False),patch.object(QApplication,'exec',side_effect=with_test),patch.object(
                    sys,'stdin',SimpleNamespace(buffer=io.BytesIO(json.dumps(config).encode()+b'\n'))),patch.object(
                    sys,'argv',['wallaby-wallet-desktop']):
                protected_viewer.main()
            window_title=f'Wallaby Wallet Desktop · {expected}'
            assert collected==[([expected.upper(),window_title,expected,window_title],window_title,start,True,True)],collected
            server.shutdown()
            listener.join(3)
    print(f'{PACKAGE_VERSION} showed {expected.upper()} in the packaged renderer despite a saved cached Build 22 page.')


if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--warm':
        warm_cache(sys.argv[2],Path(sys.argv[3]))
    else:
        verify(sys.argv[1])
