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
      d.querySelector('.bitaroo-key-save').click();return true;}})()''',
      'saved':f'''(()=>{{const d=document.querySelector({json.dumps(dialog)});if(!d)return false;
      const key=d.querySelector('.bitaroo-key-value');if(key?.textContent!=='read-only-test-key')return false;
      if(key.dataset.health!=='working'||d.querySelector('input[type=password]'))return 'saved key state is wrong';
      if(d.querySelector('.bitaroo-check-details h3')?.textContent==='Errors')return 'healthy account shows Errors';
      d.dispatchEvent(new Event('cancel'));return true;}})()''',
      'delete_ready':f'''(()=>{{const d=document.querySelector({json.dumps(dialog)});if(!d)return false;
      if(!d.querySelector('.bitaroo-key-delete'))return false;d.querySelector('.bitaroo-key-delete').click();return true;}})()''',
      'deleted':f'''(()=>{{const d=document.querySelector({json.dumps(dialog)});return !!d?.querySelector('.bitaroo-key-save')&&!d.querySelector('.bitaroo-key-value');}})()''',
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
            state='saved'
        elif state=='saved':
            if BITAROO_CALLS[:2]!=[{'kind':'personal','api_key':'read-only-test-key'},{'kind':'personal','reveal_key':True}]:
                return fail('Wrong explicit save/reveal requests.')
            state='delete_ready'
            view.page().runJavaScript(f'document.querySelector({json.dumps(personal)}).click()')
        elif state=='delete_ready':
            state='deleted'
        elif state=='deleted':
            if {'kind':'personal','api_key':''} not in BITAROO_CALLS:
                return fail('No explicit deletion request.')
            state='disabled'
            QTest.keyClick(target,Qt.Key.Key_Escape)
            view.page().runJavaScript(f'document.querySelector({json.dumps(owner+" [data-account=personal] input[type=checkbox]")}).click()')
        elif state=='disabled':
            if BITAROO_CALLS[-1]!={'kind':'personal','enabled':False} or BITAROO_ROWS['smsf']['enabled']:
                return fail('Wrong account changed.')
            app.exit(0)
            return
        schedule()
    try:
        QTimer.singleShot(15000,lambda:fail(f'Timeout at {state}; submitted {len(BITAROO_CALLS)} update(s).'))
        schedule()
        code=app.exec()
        assert code==0,errors
        print('Qt verified explicit key save and reveal, green saved-key box, explicit deletion, and independent account settings.')
    finally:
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    main()
