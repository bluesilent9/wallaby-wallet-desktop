#!/usr/bin/python3
"""HTML5 Bitcoin pages inside the same non-swapping, write-restricted service."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import json,os
from loopback import valid_origin,same_origin
from protected_memory import enforce,root
from desktop_version import PACKAGE_VERSION, WINDOW_TITLE

close_error=''

def camera_permission_allowed(origin,requested,kind,video_kind):
    return kind==video_kind and same_origin(requested,origin)

def install_camera_permissions(page,origin,confirm):
    """Only local camera capture, explicitly confirmed; never audio or desktop."""
    from PyQt6.QtWebEngineCore import QWebEnginePage
    if hasattr(page,'permissionRequested'):
        from PyQt6.QtWebEngineCore import QWebEnginePermission
        def requested(permission):
            allowed=camera_permission_allowed(origin,permission.origin().toString(),permission.permissionType(),QWebEnginePermission.PermissionType.MediaVideoCapture)
            if allowed and confirm():permission.grant()
            else:permission.deny()
        page.permissionRequested.connect(requested)
    else:
        def requested(security_origin,feature):
            allowed=camera_permission_allowed(origin,security_origin.toString(),feature,QWebEnginePage.Feature.MediaVideoCapture)
            page.setFeaturePermission(security_origin,feature,QWebEnginePage.PermissionPolicy.PermissionGrantedByUser if allowed and confirm() else QWebEnginePage.PermissionPolicy.PermissionDeniedByUser)
        page.featurePermissionRequested.connect(requested)

def review_window_request(origin,view_token,native_token,operation):
    """Notify the protected transaction session of the native window lifecycle."""
    from urllib.parse import urlsplit
    from loopback import Connection
    import http.client

    if not native_token:
        return
    connection=Connection(urlsplit(origin).port,timeout=4)
    try:
        connection.request('POST','/desktop/api/'+operation,b'{}',{
            'Content-Type':'application/json','X-Wallaby-Protected-View':view_token,
            'X-Wallaby-Native-View':native_token})
        connection.getresponse().read(4096)
    except (OSError,http.client.HTTPException):
        # The encrypted review remains available for a read-only status check.
        pass
    finally:
        connection.close()


def close_allowed():
    global close_error
    close_error=''
    from secure_bridge import call
    try:return call('ui.request_close',timeout=40).get('ok') is True
    except ValueError as error:
        from worker_upgrade import unsupported,private_idle
        if unsupported(error):
            try:
                if private_idle(call('status',timeout=6)):return True
                close_error='Finish active wallet operations, queued deliveries and archival wallets before closing the older workspace.'
            except ValueError:close_error='The older workspace could not confirm its state. It remains protected; retry after active operations finish.'
        else:close_error=str(error)
        return False

def recover_renderer(view,page,window,status,code):
    """Reload presentation only. Never stop the worker or replay a wallet action."""
    from PyQt6.QtWebEngineCore import QWebEnginePage
    from PyQt6.QtWidgets import QMessageBox
    if status==QWebEnginePage.RenderProcessTerminationStatus.NormalTerminationStatus or getattr(window,'closing',False):return
    from activity_log import event
    event('viewer.renderer','Renderer stopped · status='+str(status.value)+' · exit_code='+str(code)+' · wallet worker retained')
    QMessageBox.information(view,'Protected window recovered','The protected window renderer stopped. The wallet worker was not restarted. This page will reload its current state; no approval or disc operation will be replayed.')
    view.reload()

def main():
    enforce();settings=json.loads(sys.stdin.buffer.readline(8192));origin=settings['origin'];token=settings['token']
    if not valid_origin(origin) or settings['page'] not in ('authorise','synchronisation','burn','message','peers','wallets','desktop'):raise SystemExit('Invalid local view.')
    from worker_upgrade import inspect_request
    if inspect_request():return
    # Keep Chromium's sandbox enabled. Disable only caching, persistence and dumps.
    os.environ['QTWEBENGINE_CHROMIUM_FLAGS']='--disable-gpu --disable-breakpad --disable-crash-reporter --disable-logging --noerrdialogs --js-flags=--max-old-space-size=128'
    os.environ['XDG_CACHE_HOME']=str(root()/'viewer-cache');os.environ['XDG_DATA_HOME']=str(root()/'viewer-data');os.environ['XDG_CONFIG_HOME']=str(root()/'viewer-config')
    # Prefer the replaceable viewer over the wallet worker if the cgroup is under pressure.
    try:Path('/proc/self/oom_score_adj').write_text('500')
    except OSError:pass
    from PyQt6.QtGui import QIcon
    from PyQt6.QtCore import QObject,Qt,QTimer,QUrl,pyqtSignal
    from PyQt6.QtWidgets import QApplication,QFrame,QLabel,QMainWindow,QMessageBox,QPushButton,QStackedLayout,QVBoxLayout,QWidget
    from PyQt6.QtWebEngineCore import QWebEngineProfile,QWebEnginePage,QWebEngineUrlRequestInterceptor,QWebEngineSettings
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    class Interceptor(QWebEngineUrlRequestInterceptor):
        def interceptRequest(self,info):
            url=info.requestUrl()
            if not same_origin(url.toString(),origin):info.block(True);return
            info.setHttpHeader(b'X-Wallaby-Protected-View',token.encode())
    app=QApplication(sys.argv);app.setApplicationName('Wallaby Wallet');app.setDesktopFileName('wallaby-wallet-desktop');app.setWindowIcon(QIcon('/usr/share/pixmaps/wallaby-wallet-desktop.png'));profile=QWebEngineProfile(app);profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache);profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
    if hasattr(profile,'setPersistentPermissionsPolicy'):profile.setPersistentPermissionsPolicy(QWebEngineProfile.PersistentPermissionsPolicy.AskEveryTime)
    profile.setCachePath(str(root()/'viewer-cache'));profile.setPersistentStoragePath(str(root()/'viewer-data'));interceptor=Interceptor(profile);profile.setUrlRequestInterceptor(interceptor)
    class Page(QWebEnginePage):
        recovery_open=False

        def acceptNavigationRequest(self,url,kind,main):
            if not same_origin(url.toString(),origin):return False
            if settings['page']=='desktop':
                from desktop_vault_dialog import NAVIGATION
                if url.path()==NAVIGATION:
                    if settings.get('native_token') and main and kind==QWebEnginePage.NavigationType.NavigationTypeLinkClicked and not self.recovery_open:
                        self.recovery_open=True
                        QTimer.singleShot(0,self.recover_templates)
                    return False
            return True

        def recover_templates(self):
            from desktop_vault_dialog import recover
            try:recover(window,self,origin,token,settings['native_token'])
            finally:self.recovery_open=False
        def createWindow(self,kind):return None
    class CloseResult(QObject):
        failed=pyqtSignal(str,bool)
        complete=pyqtSignal()
        finalized=pyqtSignal()
        progress=pyqtSignal(dict)

    class Window(QMainWindow):
        def install_close_overlay(self,view):
            panel=QWidget(self)
            stack=QStackedLayout(panel)
            stack.setStackingMode(QStackedLayout.StackingMode.StackAll)
            stack.addWidget(view)
            shade=QWidget(panel)
            shade.setObjectName('shutdownShade')
            shade.setStyleSheet('#shutdownShade {background-color: rgba(0,0,0,165);}')
            shade_layout=QVBoxLayout(shade)
            shade_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            card=QFrame(shade)
            card.setObjectName('shutdownCard')
            card.setStyleSheet('#shutdownCard {background: palette(window); border-radius: 10px;}')
            card.setMaximumWidth(480)
            card_layout=QVBoxLayout(card)
            card_layout.setContentsMargins(32,24,32,24)
            self.close_message=QLabel(card)
            self.close_message.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.close_message.setWordWrap(True)
            self.close_message.setTextFormat(Qt.TextFormat.PlainText)
            self.retry_close=QPushButton('Retry shutdown',card)
            self.retry_close.clicked.connect(self.desktop_close)
            self.return_to_wallet=QPushButton('Return to Wallet',card)
            self.return_to_wallet.clicked.connect(self.dismiss_close_overlay)
            card_layout.addWidget(self.close_message)
            card_layout.addWidget(self.retry_close)
            card_layout.addWidget(self.return_to_wallet)
            shade_layout.addWidget(card)
            stack.addWidget(shade)
            stack.setCurrentWidget(view)
            shade.hide()
            self.close_view=view
            self.close_stack=stack
            self.close_shade=shade
            self.setCentralWidget(panel)
            self.close_result=CloseResult(self)
            self.close_result.failed.connect(self.close_failed)
            self.close_result.complete.connect(self.close_complete)
            self.close_result.finalized.connect(lambda:app.exit(0))
            self.close_result.progress.connect(self.show_shutdown_progress)

        def dismiss_close_overlay(self):
            review_window_request(origin,token,settings.get('native_token'),'resume-native-window')
            self.review_close_started=False
            self.close_view.page().runJavaScript('WallabyDesktop.finishShutdownView()')
            self.close_shade.hide()
            self.close_stack.setCurrentWidget(self.close_view)
            self.close_view.setEnabled(True)
            self.closing=False

        def show_shutdown_progress(self,progress):
            import json
            self.close_view.page().runJavaScript('WallabyDesktop.shutdownProgress('+json.dumps(progress)+')')

        def close_complete(self):
            self.show_shutdown_progress({'server':'off','core':'off'})
            QTimer.singleShot(300,self.finish_native_shutdown)

        def finish_native_shutdown(self):
            import threading
            def finalize():
                try:
                    from desktop_broker import call
                    call('session.finalize-shutdown')
                    self.close_result.finalized.emit()
                except (ValueError,OSError,RuntimeError) as error:
                    self.close_result.failed.emit(str(error),False)
            threading.Thread(target=finalize,daemon=True).start()

        def close_failed(self,message,can_return):
            self.shutdown_running=False
            self.close_message.setText(message)
            self.retry_close.show()
            self.return_to_wallet.setVisible(can_return)

        def desktop_close(self):
            if getattr(self,'shutdown_running',False):return
            self.closing=True
            self.shutdown_running=True
            self.close_view.page().runJavaScript('WallabyDesktop.beginShutdownView()',lambda _:self.launch_shutdown())

        def launch_shutdown(self):
            import threading
            self.close_message.setText('Closing the Wallet, please wait...')
            self.retry_close.hide()
            self.return_to_wallet.hide()
            self.close_view.setEnabled(False)
            self.close_shade.show()
            self.close_stack.setCurrentWidget(self.close_shade)
            self.close_shade.raise_()
            done=threading.Event()
            def observe():
                from desktop_broker import call
                latest={}
                while not done.wait(.2):
                    try:
                        progress=call('session.shutdown-progress')
                        if progress and progress!=latest:
                            latest=progress;self.close_result.progress.emit(progress)
                    except (ValueError,OSError,RuntimeError):
                        return
            def shutdown():
                try:
                    from desktop_broker import call
                    if not getattr(self,'review_close_started',False):
                        self.review_close_started=True
                        review_window_request(origin,token,settings.get('native_token'),'close-unsigned-review')
                    call('session.shutdown')
                    self.close_result.complete.emit()
                except Exception as error:
                    can_return=False
                    try:
                        from secure_bridge import call as protected
                        status=protected('service_status',timeout=3)
                        can_return=status.get('closing') is False
                    except (ValueError,OSError):pass
                    self.close_result.failed.emit(str(error),can_return)
                finally:done.set()
            threading.Thread(target=observe,daemon=True).start()
            threading.Thread(target=shutdown,daemon=True).start()

        def closeEvent(self,event):
            if settings['page']=='desktop':
                event.ignore()
                if not getattr(self,'closing',False):self.desktop_close()
                return
            if not close_allowed():
                QMessageBox.information(self,'Protected workspace could not close',close_error or 'The worker did not confirm safe closure. Retry after active operations finish.');event.ignore();return
            self.closing=True;event.accept()
    view=QWebEngineView();page=Page(profile,view);view.setPage(page)
    install_camera_permissions(page,origin,lambda:QMessageBox.question(view,'Read a QR code','Allow the local QR reader to use your camera? Camera images stay in this protected workspace. The microphone is not used.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes)
    page.renderProcessTerminated.connect(lambda status,code:recover_renderer(view,page,window,status,code))
    page.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard,True);page.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanPaste,False);page.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows,False)
    if settings['page']=='desktop':
        from desktop_downloads import install
        install(profile,view,origin)
    else:profile.downloadRequested.connect(lambda download:download.cancel())
    window=Window();window.setWindowTitle(WINDOW_TITLE);window.resize(1240,850);
    if settings['page']=='desktop':window.install_close_overlay(view)
    else:window.setCentralWidget(view)
    view.load(QUrl(origin+(f'/?build={PACKAGE_VERSION}#/connectivity' if settings['page']=='desktop' else '/?page='+settings['page'])));
    if settings['page']=='desktop':window.showMaximized()
    else:window.show()
    window.raise_();window.activateWindow();app.exec()

if __name__=='__main__':main()
