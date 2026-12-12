"""Stage public downloads in protected RAM, then save through a native chooser."""
import base64,secrets,threading
from pathlib import Path

def install(profile,view,origin):
    from PyQt6.QtCore import QObject,pyqtSignal
    from PyQt6.QtWidgets import QMessageBox
    from PyQt6.QtWebEngineCore import QWebEngineDownloadRequest
    from protected_memory import root,enforce
    from loopback import same_origin
    class Feedback(QObject):failed=pyqtSignal(str)
    feedback=Feedback(view);feedback.failed.connect(lambda text:QMessageBox.information(view,'Public export',text))
    def request(download):
        url=download.url().toString();name=Path(download.suggestedFileName()).name
        if not (same_origin(url,origin) or url.startswith('blob:') and same_origin(url[5:],origin)) or Path(name).suffix.lower() not in ('.html','.json','.txt','.log','.csv','.psbt','.7z','.zip'):
            download.cancel();return
        enforce();folder=root()/'public-exports';folder.mkdir(mode=0o700,exist_ok=True);path=folder/(secrets.token_hex(16)+'.pending')
        download.setDownloadDirectory(str(folder));download.setDownloadFileName(path.name)
        def completed():
            if not download.isFinished():return
            if download.state()!=QWebEngineDownloadRequest.DownloadState.DownloadCompleted:path.unlink(missing_ok=True);return
            def save():
                try:
                    if path.stat().st_size>40*1024*1024:raise ValueError('This public export exceeds the 40 MiB desktop download limit.')
                    from desktop_broker import call
                    call('export.save',{'filename':name,'base64':base64.b64encode(path.read_bytes()).decode()})
                except Exception as error:feedback.failed.emit(str(error)[:1024])
                finally:path.unlink(missing_ok=True)
            threading.Thread(target=save,daemon=True).start()
        download.isFinishedChanged.connect(completed);download.accept()
    profile.downloadRequested.connect(request)
