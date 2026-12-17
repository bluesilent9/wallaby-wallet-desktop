"""Exercise ZIP selection and explicit correction through the packaged Qt Wallet UI."""
import json
import os
from http.server import ThreadingHTTPServer
from threading import Thread

import desktop_ui_smoke as ui


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS','--disable-gpu --disable-dev-shm-usage')
    from PyQt6.QtCore import QTimer, QUrl
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtWebEngineWidgets import QWebEngineView

    ui.MODE.update(core=False, server=True, signed_in=True)
    ui.BITAROO_ROWS['personal'].update(verified=False,verification={
        'financial_year':'2025–26','status':'due','years':[{'year':2026,'verified':False}]})
    calls=[]
    def response():
        return {'accounts':ui.BITAROO_ROWS,'activity':ui.BITAROO_ACTIVITY,
                'key_controls_version':1,'verification_version':1,'annual_zip_version':1}
    ui.bitaroo_snapshot=response

    class Handler(ui.Handler):
        def do_GET(self):
            if self.path=='/wallet-api/family':
                wallet={'kind':'exchange','name':'Bitaroo Exchange','owner_name':'Alice',
                        'state':'neutral','btc':'0','value_aud':0}
                return self.json({'loaded':True,'user':ui.USER,'users':ui.USERS,'ownership':[],
                                  'node_ready':True,'descriptors_ready':True,
                                  'balance_report':{'balances':{'wallets':[wallet]}}})
            return super().do_GET()

        def do_POST(self):
            if self.path != '/desktop/api/bitaroo.sync':
                return super().do_POST()
            body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            calls.append(body)
            row=ui.BITAROO_ROWS['personal']
            review={'id':'a'*32,'year':2026,'pending':0,'page':0,'rows':[]}
            if body.get('annual_action')=='upload':
                review.update(pending=1,rows=[{'id':'b'*32,'when':'2025-08-02T01:00:00+00:00',
                    'kind':'Deposit','before':'AUD 10','after':'AUD 11'}])
            elif body.get('annual_action')=='accept':
                row.update(status='green',verified=True,message='')
                row['verification']['years'][0]['verified']=True
            row['annual_review']=review
            return self.json(response())

    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    app=QApplication(['wallaby-annual-review-fixture'])
    view=QWebEngineView()
    view.resize(1240,920)
    view.show()
    view.load(QUrl(f'http://127.0.0.1:{server.server_port}/#/ownership'))
    checks=[
        """(()=>{const card=document.querySelector('[data-owner="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"][data-bitaroo-connection=personal]');
          if(!card||card.disabled)return false;card.click();return true;})()""",
        """(()=>{const d=document.querySelector('.bitaroo-sync-dialog[open]');
          if(!d)return false;
          const year=d.querySelector('.year-unverified button'),input=d.querySelector('input[type=file]');
          if(!year||input.multiple||input.accept.indexOf('.zip')<0||d.textContent.includes('Upload Bitaroo PDFs'))return 'wrong year upload controls';
          input.click=()=>{};year.click();const transfer=new DataTransfer();
          transfer.items.add(new File(['ZIP-fixture'],'year.zip',{type:'application/zip'}));
          input.files=transfer.files;input.dispatchEvent(new Event('change'));return true;})()""",
        """(()=>{const table=document.querySelector('.bitaroo-discrepancies table');
          if(!table)return false;
          if(!table.textContent.includes('AUD 10')||!table.textContent.includes('AUD 11'))return 'missing comparison';
          const apply=table.querySelector('[aria-label^="Correct Deposit"]');
          if(!apply||apply.disabled)return false;apply.click();return true;})()""",
        """(()=>{const d=document.querySelector('.bitaroo-sync-dialog[open]');
          if(!d?.querySelector('.year-verified button'))return false;
          if(!d.textContent.includes('No discrepancies remain.'))return 'missing reviewed result';
          d.dispatchEvent(new Event('cancel'));
          location.hash='/balances';return true;})()""",
        """(()=>{const card=document.querySelector('.exchange-balance-card');if(!card)return false;
          card.focus();card.click();card.dispatchEvent(new PointerEvent('pointerleave'));
          const controls=card.querySelector('.desktop-card-actions');
          return !card.contains(document.activeElement)&&!document.querySelector('dialog[open]')
            &&getComputedStyle(controls).display==='none'||'exchange pointer exit retained actions';})()""",
    ]
    index=0
    failures=[]
    def tick():
        view.page().runJavaScript(checks[index],handle)
    def handle(result):
        nonlocal index
        if isinstance(result,str):
            failures.append(result)
            app.exit(1)
        elif result:
            index+=1
            if index==len(checks):
                app.exit(0)
            else:
                QTimer.singleShot(120,tick)
        else:
            QTimer.singleShot(120,tick)
    try:
        QTimer.singleShot(15000,lambda:app.exit(1))
        QTimer.singleShot(250,tick)
        assert app.exec()==0,(index,failures)
        assert calls==[
            {'kind':'personal','annual_action':'upload','year':2026,'zip':'WklQLWZpeHR1cmU='},
            {'kind':'personal','annual_action':'accept','review_id':'a'*32,'discrepancy_id':'b'*32}]
        print('Qt verified single ZIP selection from the year button, discrepancy approval, and exchange pointer exit.')
    finally:
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    main()
