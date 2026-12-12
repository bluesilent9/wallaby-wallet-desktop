"""Native-only recovery UI. Recovery passwords are never serialized."""
import json
import threading
from urllib.parse import urlsplit

from desktop_vault import VaultError, recover_wrap
from loopback import Connection

NAVIGATION = '/desktop/recover-templates'


def native_request(origin, view_token, native_token, action, data):
    body = json.dumps(data, separators=(',', ':')).encode()
    connection = Connection(urlsplit(origin).port, timeout=18)
    try:
        connection.request('POST', '/desktop/api/template-vault.recover.' + action, body, {
            'Content-Type': 'application/json',
            'X-Wallaby-Protected-View': view_token,
            'X-Wallaby-Native-View': native_token,
        })
        response = connection.getresponse()
        raw = response.read(8193)
        if len(raw) > 8192:
            raise VaultError('The native recovery response was too large.')
        result = json.loads(raw)
        if response.status != 200:
            raise VaultError(str(result.get('error', 'Could not open template vault recovery.'))[:350])
        return result
    except (KeyError, OSError, ValueError) as error:
        if isinstance(error, VaultError):
            raise
        raise VaultError('The protected desktop did not confirm template vault recovery.') from None
    finally:
        connection.close()


def recover(parent, page, origin, view_token, native_token):
    from PyQt6.QtCore import QObject, Qt, pyqtSignal
    from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QLineEdit,
                                 QVBoxLayout)

    class Completion(QObject):
        finished = pyqtSignal(str)

    class RecoveryDialog(QDialog):
        busy = False

        def reject(self):
            if not self.busy:
                super().reject()

    dialog = RecoveryDialog(parent)
    dialog.setWindowTitle('Recover encrypted transaction templates')
    dialog.setWindowModality(Qt.WindowModality.WindowModal)
    dialog.setMinimumWidth(430)
    layout = QVBoxLayout(dialog)
    prompt = QLabel('Enter the password that previously unlocked your templates. '
                    'Wallaby Wallet will protect the existing vault with your current password.')
    prompt.setWordWrap(True)
    layout.addWidget(prompt)
    label = QLabel('Previous password')
    field = QLineEdit(dialog)
    field.setEchoMode(QLineEdit.EchoMode.Password)
    field.setInputMethodHints(Qt.InputMethodHint.ImhSensitiveData | Qt.InputMethodHint.ImhNoPredictiveText)
    field.setMaxLength(1024)
    label.setBuddy(field)
    layout.addWidget(label)
    layout.addWidget(field)
    status = QLabel()
    status.setTextFormat(Qt.TextFormat.PlainText)
    status.setWordWrap(True)
    layout.addWidget(status)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    submit = buttons.button(QDialogButtonBox.StandardButton.Ok)
    submit.setText('Recover templates')
    submit.setEnabled(False)
    layout.addWidget(buttons)
    completion = Completion(dialog)

    def finished(message):
        dialog.busy = False
        if not message:
            dialog.accept()
            page.runJavaScript("window.dispatchEvent(new Event('wallaby-template-vault-changed'))")
            return
        status.setText(message)
        buttons.setEnabled(True)
        field.setEnabled(True)
        field.setFocus()

    def start():
        password = field.text()
        if dialog.busy or not password:
            return
        dialog.busy = True
        field.clear()
        field.setEnabled(False)
        buttons.setEnabled(False)
        status.setText('Unlocking templates…')

        def run(secret):
            try:
                challenge = native_request(origin, view_token, native_token, 'prepare', {})
                wrap = recover_wrap(challenge, secret)
                native_request(origin, view_token, native_token, 'commit', {'id': challenge['id'], 'wrap': wrap})
            except VaultError as error:
                completion.finished.emit(str(error))
            except Exception:
                completion.finished.emit('Could not complete native template recovery.')
            else:
                completion.finished.emit('')

        threading.Thread(target=run, args=(password,), daemon=True).start()

    completion.finished.connect(finished)
    buttons.accepted.connect(start)
    buttons.rejected.connect(dialog.reject)
    field.textChanged.connect(lambda text: submit.setEnabled(bool(text)))
    field.setFocus()
    dialog.exec()
