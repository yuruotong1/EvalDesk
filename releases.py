"""Download only stable EvalDesk release assets from the project on GitHub."""
import hashlib
import io
import json
import os
import platform
import re
import ssl
import stat
import sys
import tarfile
import urllib.request
from urllib.parse import urlsplit
import zipfile

from core import check

REPO = 'yuruotong1/EvalDesk'
LATEST = 'https://api.github.com/repos/' + REPO + '/releases/latest'
DOWNLOAD = 'https://github.com/' + REPO + '/releases/download/'
TARGETS = ('Python.zip', 'macOS-x64.zip', 'macOS-arm64.zip', 'Windows-x64.zip', 'Linux-x64.tar.gz')
MAX_PACKAGE = 100 * 1024 * 1024
MAX_CONTENTS = 200 * 1024 * 1024


def number(version):
    check(isinstance(version, str) and
          re.fullmatch(r'(?:0|[1-9]\d{0,7})(?:\.(?:0|[1-9]\d{0,7})){2}', version, re.ASCII),
          'Expected a stable release version.')
    return tuple(map(int, version.split('.')))


def target():
    if not getattr(sys, 'frozen', False):
        return 'Python.zip'
    system = {'win32':'Windows', 'darwin':'macOS', 'linux':'Linux'}.get(sys.platform)
    arch = {'amd64':'x64', 'x86_64':'x64', 'arm64':'arm64', 'aarch64':'arm64'}.get(platform.machine().lower())
    name = f'{system}-{arch}' + ('.tar.gz' if system == 'Linux' else '.zip')
    return name if name in TARGETS else None


def filename(version, build):
    number(version)
    check(build in TARGETS, 'Unsupported update platform.')
    return f'EvalDesk-v{version}-{build}'


class AssetRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        check(req.full_url != LATEST and dest.scheme == 'https' and dest.netloc in
              ('release-assets.githubusercontent.com', 'objects.githubusercontent.com'),
              'Unexpected release redirect.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def tls_context():
    context = ssl.create_default_context()
    if getattr(sys, 'frozen', False):
        import certifi
        context.load_verify_locations(certifi.where())
    return context


def open_remote(url, offset=0):
    client = urllib.request.build_opener(AssetRedirect(), urllib.request.HTTPSHandler(context=tls_context()))
    headers = {'User-Agent':'EvalDesk-Updater',
               'Accept':'application/vnd.github+json' if url == LATEST else 'application/octet-stream'}
    if offset:
        headers['Range'] = f'bytes={offset}-'
    return client.open(urllib.request.Request(url, headers=headers), timeout=20)


def fetch(url, limit, partial=None):
    if partial is not None:
        return resume(url, limit, partial)
    with open_remote(url) as response:
        check(response.status == 200, 'Unexpected response from GitHub.')
        data = response.read(limit + 1)
    check(len(data) <= limit, 'Update exceeds the size limit.')
    return data


def resume(url, size, partial):
    """A partial file is keyed by the authenticated digest, never by a redirect URL."""
    check(not partial.is_symlink(), 'Unsafe update cache.')
    offset = 0
    if partial.exists():
        check(partial.is_file() and partial.stat().st_nlink == 1, 'Unsafe update cache.')
        offset = partial.stat().st_size
        if offset > size:
            partial.unlink()
            offset = 0
    if offset < size:
        with open_remote(url, offset) as response:
            if response.status == 206:
                check(offset and response.headers.get('Content-Range') == f'bytes {offset}-{size-1}/{size}',
                      'Unexpected download range.')
            else:
                check(response.status == 200, 'Unexpected download response.')
                offset = 0  # A server without Range support sent the whole file.
            with partial.open('ab' if offset else 'wb') as output:
                while offset < size:
                    data = response.read1(min(256*1024, size-offset))
                    if not data:
                        raise OSError('Interrupted update.')
                    output.write(data)
                    offset += len(data)
    return partial.read_bytes()


def latest():
    info = json.loads(fetch(LATEST, 1024*1024))
    check(isinstance(info, dict) and info.get('draft') is False and info.get('prerelease') is False,
          'No stable release is available.')
    tag = info.get('tag_name')
    check(isinstance(tag, str) and tag.startswith('v'), 'Invalid release tag.')
    number(tag[1:])
    return tag[1:], info.get('assets')


def download(version, build, assets, cache=None):
    """Trust GitHub's TLS-authenticated asset digests and require the release checksums to agree."""
    package = filename(version, build)
    check(isinstance(assets, list), 'Missing release metadata.')

    def asset(name, limit, expected=None):
        matches = [a for a in assets if isinstance(a, dict) and a.get('name') == name]
        check(len(matches) == 1, 'This release has no matching package or checksum file.')
        item = matches[0]
        url = DOWNLOAD + 'v' + version + '/' + name
        check(item.get('browser_download_url') == url and item.get('state') == 'uploaded',
              'Invalid release asset.')
        size = item.get('size')
        check(type(size) is int and 0 < size <= limit, 'Invalid update size.')
        digest = item.get('digest')
        check(isinstance(digest, str) and re.fullmatch('sha256:[0-9a-f]{64}', digest),
              'Missing GitHub checksum.')
        check(expected is None or digest[7:] == expected, 'Release checksums do not agree.')
        if expected and cache is not None:
            partial = cache / (expected + '.part')
            for path in cache.glob('*.part'):
                if path != partial and re.fullmatch('[0-9a-f]{64}[.]part', path.name):
                    path.unlink(missing_ok=True)
            data = fetch(url, size, partial=partial)
            partial.unlink(missing_ok=True)
        else:
            data = fetch(url, size)
        check(len(data) == size and hashlib.sha256(data).hexdigest() == digest[7:],
              'The download did not match the GitHub checksum.')
        return data

    checksums = asset('SHA256SUMS.txt', 16*1024).decode('ascii').splitlines()
    digests = [parts[0] for line in checksums if len(parts := line.split()) == 2 and parts[1] == package]
    check(len(digests) == 1 and re.fullmatch('[0-9a-f]{64}', digests[0]), 'Missing package checksum.')
    return asset(package, MAX_PACKAGE, digests[0]), digests[0]


def unpack(data, version, build, folder):
    """Only materialize known application files, never arbitrary paths or links."""
    import installer
    number(version)
    check(0 < len(data) <= MAX_PACKAGE, 'Invalid update size.')
    check(build in TARGETS, 'Unsupported update platform.')
    python = build == 'Python.zip'
    entry = 'desk.py' if python else 'EvalDesk.exe' if build.startswith('Windows-') else 'EvalDesk'
    version_file = 'packaging/VERSION' if python else 'VERSION'
    required = {entry, version_file, installer.MANIFEST}
    if python:
        required.update(('updater.py', 'releases.py', 'installer.py', 'static/index.html', 'static/app.js', 'static/updates.js',
                         'static/canvas.js', 'static/canvas.css', 'static/style.css', 'static/mark.svg'))
    seen, total = set(), 0

    def save(name, size, source=None):
        nonlocal total
        total += size
        check(0 <= size and total <= MAX_CONTENTS and len(seen) < 256, 'Update contents exceed limits.')
        if source is None:
            check(size == 0, 'Invalid archive directory.')
            name = name.rstrip('/')
        check((name.startswith('EvalDesk/') or source is None and name == 'EvalDesk')
              and re.fullmatch(r'[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*', name)
              and all(not x.startswith('.') for x in name.split('/')) and name.lower() not in seen,
              'Unsafe or duplicate update path.')
        seen.add(name.lower())
        if source is None:
            return
        rel = name[len('EvalDesk/'):]
        check(rel == installer.MANIFEST or installer.allowed(rel, build), 'Unexpected application file.')
        dest = folder / rel
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with source() as src, dest.open('xb') as output:
            content = src.read(size + 1)
            check(len(content) == size, 'Truncated update.')
            output.write(content)

    if build.endswith('.zip'):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for item in archive.infolist():
                kind = stat.S_IFMT(item.external_attr >> 16)
                check(kind in (0, stat.S_IFREG, stat.S_IFDIR) and not item.flag_bits & 1,
                      'Unsupported link or encrypted update.')
                save(item.filename, item.file_size, None if item.is_dir() else lambda: archive.open(item))
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
            for item in archive:
                check(item.isdir() or item.isfile(), 'Unsupported link in update.')
                save(item.name, item.size, None if item.isdir() else lambda: archive.extractfile(item))
    check(all((folder / f).is_file() for f in required), 'Incomplete update.')
    check((folder / version_file).read_text('ascii').strip() == version, 'Package version does not match release.')
    installer.verify(folder, version, build)
    if not python:
        os.chmod(folder / entry, 0o700)
    return folder / entry
