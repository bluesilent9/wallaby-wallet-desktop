"""Authoritative Desktop package version and derived local display labels."""
import re

PACKAGE_VERSION = '1.0.0~dev45'
_release = re.fullmatch(r'([1-9][0-9]*)\.[0-9]+\.[0-9]+~dev([1-9][0-9]*)', PACKAGE_VERSION)
if not _release:
    raise ValueError('Use a version in the form major.minor.patch~devbuild for Wallaby Wallet Desktop.')

MAJOR, BUILD = _release.groups()
BUILD_LABEL = f'V{MAJOR} Build {BUILD}'
WINDOW_TITLE = f'Wallaby Wallet Desktop · {BUILD_LABEL}'


def render_home(html):
    """Render installed metadata before the protected renderer loads its scripts."""
    return (html.replace(b'<title>Wallaby Wallet Desktop</title>',
                         f'<title>{WINDOW_TITLE}</title>'.encode())
            .replace(b'title="Wallaby Wallet Desktop version"', f'title="{WINDOW_TITLE}"'.encode())
            .replace(b'<!-- desktop-build -->Development build', BUILD_LABEL.encode())
            .replace(b'<!-- desktop-build-uppercase -->DEVELOPMENT BUILD', f'Client: Version {MAJOR} Build {BUILD}'.encode()))
