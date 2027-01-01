"""Serve the local Skills library, flow canvas and execution monitor."""
import json
import os
import sys
import threading
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer
from urllib.parse import parse_qs, urlsplit

import catalog
import canvas_store
import monitor
import core
import skill_chat
import updater
from core import check
from outline_reader import extract

PORT = int(os.environ.get('EVALDESK_PORT', 18767))
ADDR = f'127.0.0.1:{PORT}'
ORIGIN = 'http://' + ADDR
ASSETS = {
    '/': ('index.html', 'text/html'),
    '/app.js': ('app.js', 'text/javascript'),
    '/updates.js': ('updates.js', 'text/javascript'),
    '/canvas.js': ('canvas.js', 'text/javascript'),
    '/canvas.css': ('canvas.css', 'text/css'),
    '/style.css': ('style.css', 'text/css'),
    '/mark.svg': ('mark.svg', 'image/svg+xml'),
}
SERVICE = 'evaldesk-skills-1'


class LocalServer(ThreadingHTTPServer):
    def server_bind(self):
        # The loopback address is known. Avoid DNS during offline startup and updates.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, mime='application/json', code=200):
        if not isinstance(data, bytes):
            data = core.js(data).encode('utf-8')
        self.send_response(code)
        for k, v in {
            'Content-Type': mime + ('; charset=utf-8' if mime != 'application/zip' else ''),
            'Content-Length': str(len(data)),
            'Cache-Control': 'no-store',
            'X-Content-Type-Options': 'nosniff',
            'X-Frame-Options': 'DENY',
            'Cross-Origin-Resource-Policy': 'same-origin',
            'Referrer-Policy': 'no-referrer',
            'Content-Security-Policy': "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'",
        }.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def error(self, message, code=400):
        self.reply({'error': message}, code=code)

    def post(self, path, query):
        if path == '/api/progress':
            check(self.headers.get_content_type() == 'application/json', 'Invalid request type')
            size = int(self.headers.get('Content-Length','0'))
            check(0 < size <= 4096, 'Invalid event size')
            data = json.loads(self.rfile.read(size))
            check(isinstance(data,dict),'Invalid event.')
            return self.reply(monitor.event(data,self.headers.get('X-Flow-Token')))
        if path not in ('/api/skill-import','/api/library','/api/skill-chat','/api/preview',
                        '/api/canvas','/api/archive','/api/monitor','/api/sync','/api/updates'):
            return self.error('Not found', 404)
        check(self.headers.get('Origin') == ORIGIN and self.headers.get('X-EvalDesk') == '1', 'Invalid request origin')
        size = int(self.headers.get('Content-Length', '0'))
        if path == '/api/skill-import':
            check(self.headers.get_content_type() == 'application/octet-stream', 'Invalid file upload')
            check(0 < size <= catalog.MAX, 'Select a file up to 16 MB.')
            kind = query['type'][0]
            check(kind in ('zip', 'md'), 'Choose a Markdown file or ZIP.')
            return self.reply(catalog.store(self.rfile.read(size), kind))
        check(self.headers.get_content_type() == 'application/json', 'Invalid request type')
        check(0 < size <= 800000, 'Request too large')
        data = json.loads(self.rfile.read(size))
        check(isinstance(data, dict), 'Invalid request')
        if path == '/api/updates':
            return self.reply(self.server.updates.command(data))
        if path == '/api/canvas':
            return self.reply(canvas_store.save(data))
        if path == '/api/sync':
            return self.reply(canvas_store.sync(data))
        if path == '/api/archive':
            return self.reply(canvas_store.archive(data))
        if path == '/api/monitor':
            return self.reply(monitor.command(data))
        if path == '/api/preview':
            body = catalog.decode(core.text(data.get('body'), 120000).encode('utf-8'))
            entry = catalog.describe('preview', 'Preview', body.encode('utf-8'), 'Untitled skill')
            return self.reply(dict(**entry, files={'SKILL.md': len(body.encode('utf-8'))},
                                   body=body, path='SKILL.md', flow=extract(body), chat=None))
        if path == '/api/skill-chat':
            return self.reply(skill_chat.action(data))
        self.reply(catalog.library(data))

    def handle_request(self):
        if self.headers.get('Host') != ADDR or self.headers.get('Origin', ORIGIN) != ORIGIN:
            return self.error('Invalid origin', 403)
        url = urlsplit(self.path)
        path = url.path
        query = parse_qs(url.query)
        if self.command == 'POST':
            if path == '/api/updates':
                return self.post(path, query)
            with self.server.updates.writing():
                return self.post(path, query)
        if path in ASSETS:
            file, mime = ASSETS[path]
            return self.reply((core.BASE / 'static' / file).read_bytes(), mime)
        if path == '/api/health':
            return self.reply({'service': SERVICE})
        if path == '/api/updates':
            return self.reply(self.server.updates.status())
        if path == '/api/library':
            return self.reply(catalog.library())
        if path == '/api/monitor':
            return self.reply(monitor.fetch(query['id'][0]))
        if path in ('/api/skill', '/api/skill-zip'):
            key = query['id'][0]
            check(not key.startswith('system:'),'Managed skill unavailable.')
            if path == '/api/skill-zip':
                return self.reply(catalog.export(key), 'application/zip')
            entry = catalog.detail(key, query.get('file', [catalog.MAIN])[0])
            if entry['path'] == catalog.MAIN:
                if key.startswith('canvas:'):
                    entry['layout'] = canvas_store.read_layout(key)
                    entry['sync'] = canvas_store.sync_status(key)
                else:
                    entry['flow'] = extract(entry['body'])
                entry['chat'] = skill_chat.binding(key)
            return self.reply(entry)
        self.error('Not found', 404)

    def dispatch(self):
        try:
            self.handle_request()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (UnicodeError, json.JSONDecodeError):
            self.error('Cannot read this file. Use UTF-8 text.')
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError) as error:
            self.error(str(error) if isinstance(error, ValueError) else 'Invalid request')
        except Exception:
            self.error('Unable to open the local library. Try refreshing.', 500)

    do_GET = do_POST = dispatch


def serve(updates, open_browser):
    core.init()
    monitor.init()
    try:
        server = LocalServer(('127.0.0.1', PORT), Handler)
    except OSError:
        if open_browser:
            with urllib.request.urlopen(ORIGIN + '/api/health', timeout=3) as response:
                if json.load(response).get('service') == SERVICE:
                    webbrowser.open(ORIGIN)
                    return
        raise
    server.updates = updates
    if open_browser:
        threading.Timer(.25, webbrowser.open, args=(ORIGIN,)).start()
    print(f'EvalDesk Skills v{updater.VERSION} - {ORIGIN}   Press Ctrl+C to stop.', flush=True)
    with server:
        updates.start(server.shutdown)
        try:
            server.serve_forever(poll_interval=.15)
        finally:
            updates.close()
    return updater.RESTART if updates.restart else 0


def main():
    return updater.launch(serve, ORIGIN, '--open' in sys.argv)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
