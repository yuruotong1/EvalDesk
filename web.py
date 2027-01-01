"""Common response headers for two independent, IP-bound HTTP services."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer

import core


class Server(ThreadingHTTPServer):
    def server_bind(self):
        # Each service binds a known IP. Avoid DNS during offline startup and updates.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


class Response(BaseHTTPRequestHandler):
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
