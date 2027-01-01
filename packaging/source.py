"""Create the Python download from an explicit list of distributable files."""
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import releases
import installer

VERSION = (ROOT / 'packaging/VERSION').read_text('ascii').strip()
FILES = (
    'LICENSE', 'THIRD-PARTY-NOTICES.txt', 'README.md',
    'core.py', 'desk.py', 'web.py', 'phone.py', 'canvas_store.py', 'catalog.py', 'dispatch.py', 'monitor.py',
    'outline_reader.py', 'skill_chat.py', 'skill_sync.py', 'updater.py', 'releases.py', 'installer.py',
    'static/app.js', 'static/updates.js', 'static/canvas.js', 'static/canvas.css',
    'static/phone.html', 'static/phone.css', 'static/phone.js',
    'static/index.html', 'static/style.css', 'static/mark.svg',
    'packaging/VERSION', 'packaging/source.py', 'packaging/START-HERE.txt',
    'frontend/package.json', 'frontend/pnpm-lock.yaml', 'frontend/pnpm-workspace.yaml',
)
SOURCES = ('frontend/src/*.css', 'frontend/src/*.js', 'frontend/src/*.jsx',
           'frontend/test/*.test.js', 'tests/test_*.py')


def build():
    output = ROOT / 'release' / releases.filename(VERSION, 'Python.zip')
    output.parent.mkdir(exist_ok=True)
    files = [ROOT / f for f in FILES]
    files.extend(f for pattern in SOURCES for f in ROOT.glob(pattern))
    hashes = {}
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            if path.resolve() != path or not path.is_file():
                raise ValueError('Unsafe distribution file ' + path.name)
            name = path.relative_to(ROOT).as_posix()
            hashes[name] = installer.digest(path)
            if name == 'packaging/START-HERE.txt':
                archive.write(path, 'EvalDesk/START-HERE.txt')
                hashes['START-HERE.txt'] = hashes[name]
            archive.write(path, 'EvalDesk/' + name)
        archive.writestr('EvalDesk/' + installer.MANIFEST, installer.manifest(VERSION, 'Python.zip', hashes))
    with tempfile.TemporaryDirectory() as folder:
        releases.unpack(output.read_bytes(), VERSION, 'Python.zip', Path(folder))
    print(output.name)
    return output


if __name__ == '__main__':
    build()
