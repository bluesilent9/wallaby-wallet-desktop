"""Authoritative Desktop package version and derived local display labels."""
import re

PACKAGE_VERSION = '1.0.0~dev52'
_VERSION = re.compile(r'([1-9][0-9]*)\.[0-9]+\.[0-9]+(?:~dev([1-9][0-9]*))?')


def parse_version(version):
    if not isinstance(version, str) or len(version) > 40:
        return None
    match = _VERSION.fullmatch(version)
    return match.groups() if match else None


def dashboard_release(data):
    parts = parse_version(data.get('server_version'))
    if not parts:
        return None
    major, build = parts
    if build and (type(data.get('server_build')) is not int or int(build) != data['server_build']):
        return None
    return {'major': major, 'build': build}


_release = parse_version(PACKAGE_VERSION)
if not _release:
    raise ValueError('Invalid Wallaby Wallet Desktop package version.')

MAJOR, BUILD = _release
BUILD_LABEL = f'V{MAJOR}' + (f' Build {BUILD}' if BUILD else '')
CLIENT_LABEL = f'Client: Version {MAJOR}' + (f' Build {BUILD}' if BUILD else '')
WINDOW_TITLE = f'Wallaby Wallet Desktop · {BUILD_LABEL}'


def render_home(html):
    """Render installed metadata before the protected renderer loads its scripts."""
    return (html.replace(b'<title>Wallaby Wallet Desktop</title>',
                         f'<title>{WINDOW_TITLE}</title>'.encode())
            .replace(b'title="Wallaby Wallet Desktop version"', f'title="{WINDOW_TITLE}"'.encode())
            .replace(b'<!-- desktop-build -->Development build', BUILD_LABEL.encode())
            .replace(b'<!-- desktop-build-uppercase -->DEVELOPMENT BUILD', CLIENT_LABEL.encode()))
