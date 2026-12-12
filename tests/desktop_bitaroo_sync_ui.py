"""Drive the Wallet Ownership page and Qt's actual dialog interactions with a synthetic API."""
import json
import os
import sys
from threading import Thread
from http.server import ThreadingHTTPServer

from desktop_ui_smoke import Handler, MODE, BITAROO_CALLS, BITAROO_ROWS


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS','--disable-gpu --disable-dev-shm-usage')
    from PyQt6.QtCore import QPoint, QTimer, Qt, QUrl
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtWebEngineWidgets import QWebEngineView

    MODE.update(core=False,server=True,signed_in=True)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    app=QApplication(['wallaby-bitaroo-ui-regression'])
    view=QWebEngineView()
    view.resize(1240,920)
    view.show()
    view.load(QUrl(f'http://127.0.0.1:{server.server_port}/#/ownership'))
    owner='[aria-label="Records for Alice"]'
    personal=f'{owner} [data-bitaroo-connection=personal]'
    smsf=f'{owner} [data-bitaroo-connection=smsf]'
    dialog='dialog.bitaroo-sync-dialog[open]'
    state='cards'
    errors=[]
    checks={
      'cards':f'''(()=>{{const a=document.querySelector({json.dumps(personal)}),b=document.querySelector({json.dumps(smsf)});
      if(!a||!b||!a.parentElement.classList.contains('upload-missing'))return false;
      if(a.disabled||!b.disabled||document.querySelectorAll({json.dumps(owner+' button.upload')}).length!==2)return 'incorrect cards';
      a.click();return true;}})()''',
      'opened':f'''(()=>{{const d=document.querySelector({json.dumps(dialog)});if(!d)return false;
      if(d.querySelectorAll('button').length!==1||!d.querySelector('input[type=password]'))return 'incorrect editor controls';
      d.querySelector('input[type=password]').value='discard-me';return true;}})()''',
      'after_escape':f'''(()=>{{if(document.querySelector({json.dumps(dialog)}))return false;
      const a=document.querySelector({json.dumps(personal)});
      if(document.activeElement!==a)return 'focus not restored after Escape';a.click();
      const d=document.querySelector({json.dumps(dialog)});d.querySelector('input[type=password]').value='read-only-test-key';
      const box=d.querySelector('input[type=file]'),dt=new DataTransfer();
      dt.items.add(new File(['%PDF-fixture'],'history.pdf',{{type:'application/pdf'}}));box.files=dt.files;
      box.dispatchEvent(new Event('change'));return d.textContent.includes('PDFs selected.');}})()''',
      'committed':f'''(()=>{{if(document.querySelector({json.dumps(dialog)}))return false;
      const a=document.querySelector({json.dumps(personal)});
      if(!a.parentElement.classList.contains('upload-complete')||a.disabled)return false;
      const terminal=document.querySelector('[data-route=activity]');
      if(terminal.disabled)return false;
      if(!location.hash.includes('/ownership'))return 'automatically changed page';
      if(document.activeElement!==a)return 'focus not restored after click-away save';
      if(document.body.textContent.includes('read-only-test-key')||document.body.textContent.includes('history.pdf'))return 'saved secret/file visible';
      return true;}})()''',
      'disabled':f'''(()=>{{const a=document.querySelector({json.dumps(personal)});
       return !!a?.disabled&&a.parentElement.classList.contains('upload-inapplicable');}})()''',
    }
    def tick():
        view.page().runJavaScript(checks[state],handle)
    def schedule():
        QTimer.singleShot(130,tick)
    def fail(message):
        errors.append(message)
        app.exit(1)
    def handle(value):
        nonlocal state
        if isinstance(value,str):
            return fail(f'{state}: {value}')
        if not value:
            return schedule()
        target=view.focusProxy() or view
        if state=='cards':
            state='opened'
        elif state=='opened':
            if BITAROO_CALLS:return fail('Key submitted before dismissal.')
            state='after_escape'
            QTest.keyClick(target,Qt.Key.Key_Escape)
        elif state=='after_escape':
            if BITAROO_CALLS:return fail('Escape failed to discard, or file was submitted before click-away.')
            state='committed'
            QTest.mouseClick(target,Qt.MouseButton.LeftButton,pos=QPoint(8,8))
        elif state=='committed':
            if len(BITAROO_CALLS)!=1 or BITAROO_CALLS[0].get('api_key')!='read-only-test-key':
                return fail('Wrong deferred key update.')
            files=BITAROO_CALLS[0].get('files')
            if files!=[{'name':'history.pdf','base64':'JVBERi1maXh0dXJl'}]:
                return fail('Wrong deferred file update.')
            state='disabled'
            view.page().runJavaScript(f'document.querySelector({json.dumps(owner+" [data-account=personal] input[type=checkbox]")}).click()')
        elif state=='disabled':
            if len(BITAROO_CALLS)<2:return schedule()
            if BITAROO_CALLS[1]!={'kind':'personal','enabled':False} or BITAROO_ROWS['smsf']['enabled']:
                return fail('Wrong account changed.')
            app.exit(0)
            return
        schedule()
    try:
        QTimer.singleShot(15000,lambda:fail(f'Timeout at {state}; submitted {len(BITAROO_CALLS)} update(s).'))
        schedule()
        code=app.exec()
        assert code==0,errors
        print('Qt verified one card per account, masked/staged key and PDF, Escape discards, click-away saves, terminal unlocks without navigation, and disable is independent.')
    finally:
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    main()
