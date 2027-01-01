"""Replace only files belonging to an extracted EvalDesk installation."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

import core
from core import check
import releases

MANIFEST = 'INSTALL.json'
DOCS = {'LICENSE', 'THIRD-PARTY-NOTICES.txt', 'README.md', 'START-HERE.txt',
        'CERTIFI-LICENSE.txt', 'PYTHON-LICENSE.txt'}


def allowed(name, build):
    if name in DOCS:
        return True
    if build != 'Python.zip':
        return name in ('VERSION', 'EvalDesk.exe' if build.startswith('Windows-') else 'EvalDesk')
    return name in ('packaging/VERSION', 'packaging/source.py', 'packaging/START-HERE.txt',
                    'frontend/package.json', 'frontend/pnpm-lock.yaml', 'frontend/pnpm-workspace.yaml') or bool(
        re.fullmatch(r'(?:[a-zA-Z][a-zA-Z0-9_]*\.py|static/[a-zA-Z0-9_-]+\.(?:js|css|html|svg)|'
                     r'frontend/src/[a-zA-Z0-9_-]+\.(?:jsx?|css)|frontend/test/[a-zA-Z0-9_-]+\.test\.js|'
                     r'tests/test_[a-zA-Z0-9_]+\.py)', name))


def digest(path):
    check(path.is_file() and path.stat().st_size <= releases.MAX_CONTENTS, 'Invalid program file.')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(version, build, hashes):
    check(all(allowed(name, build) for name in hashes), 'Unexpected file in distribution.')
    return core.js(dict(version=version, build=build, files=hashes)).encode()


def read(root, build):
    path = root / MANIFEST
    check(not path.is_symlink() and path.is_file() and path.stat().st_size <= 65536,
          'Missing installation manifest.')
    info = json.loads(path.read_bytes())
    check(isinstance(info, dict) and info.get('build') == build, 'Invalid installation manifest.')
    releases.number(info.get('version'))
    files = info.get('files')
    check(isinstance(files, dict) and 0 < len(files) <= 256 and
          all(allowed(name, build) and isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value)
              for name, value in files.items()), 'Invalid program file list.')
    return info['version'], files


def verify(root, version, build):
    found, files = read(root, build)
    check(found == version, 'Installation manifest version mismatch.')
    actual = {path.relative_to(root).as_posix() for path in root.rglob('*') if path.is_file()}
    check(actual == set(files) | {MANIFEST} and all(digest(root/name) == value for name, value in files.items()),
          'Installation manifest does not match the package.')
    return files


def installation():
    return Path(sys.executable).parent.resolve() if getattr(sys, 'frozen', False) else core.BASE


def cleanup_windows(root):
    # A running exe can stay locked until the parent process exits.
    if sys.platform == 'win32' and getattr(sys, 'frozen', False):
        for path in root.glob('.evaldesk-*.old'):
            try:
                match = re.fullmatch(r'[.]evaldesk-([a-f0-9]{64})[.]old', path.name)
                if match and not path.is_symlink() and path.is_file() and digest(path) == match[1]:
                    path.unlink()
            except (ValueError, OSError):
                pass


def replace(source, dest, old_hash):
    try:
        os.replace(source, dest)
    except PermissionError:
        if dest.name != 'EvalDesk.exe' or not old_hash:
            raise
        old = dest.with_name('.evaldesk-' + old_hash + '.old')
        check(not old.exists() and not old.is_symlink(), 'Previous executable is still in use.')
        os.rename(dest, old)
        try:
            os.replace(source, dest)
        except BaseException:
            os.replace(old, dest)
            raise


def apply(root, source, version, build):
    """Commit a healthy release in place. A read-only or edited install can run from cache."""
    if (root/'.git').exists() or not (root/MANIFEST).is_file():
        return False
    old_version, old = read(root, build)
    if releases.number(old_version) >= releases.number(version):
        return False
    new = verify(source, version, build)
    changed = []
    for name in sorted(set(old) | set(new)):
        dest = root/name
        check(dest.resolve() == dest and not dest.is_symlink(), 'Unsafe installation path.')
        if dest.exists():
            actual = digest(dest)
            if actual == new.get(name):
                continue
            check(actual == old.get(name), 'A local program file was edited.')
        elif name not in new:
            continue
        changed.append(name)
    # Keep the version marker and inventory until all program files are in place.
    changed.sort(key=lambda name: name in ('VERSION', 'packaging/VERSION'))
    changed.append(MANIFEST)
    with tempfile.TemporaryDirectory(dir=root, prefix='.evaldesk-', ignore_cleanup_errors=True) as work:
        before, after = Path(work)/'before', Path(work)/'after'
        for name in changed:
            if (root/name).exists():
                (before/name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(root/name, before/name)
            if name in new or name == MANIFEST:
                (after/name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source/name, after/name)
        applied = []
        try:
            for name in changed:
                dest = root/name
                dest.parent.mkdir(parents=True, exist_ok=True)
                if (after/name).exists():
                    replace(after/name, dest, old.get(name))
                else:
                    dest.unlink()
                applied.append(name)
        except BaseException:
            for name in reversed(applied):
                if (before/name).exists():
                    os.replace(before/name, root/name)
                else:
                    (root/name).unlink(missing_ok=True)
            raise
    return True
