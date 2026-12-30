#!/usr/bin/env python3
# REST server over rc.sh and rc-info.py, and the web interface rc.html at /rc. Listens on this machine only, Caddy gives access from outside.
# Requests and responses: see rc-api.md.

import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

HOST = '127.0.0.1'
PORT = 8080
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RC = os.path.join(SCRIPT_DIR, 'rc.sh')
INFO = os.path.join(SCRIPT_DIR, 'rc-info.py')
PAGE = os.path.join(SCRIPT_DIR, 'rc.html')

JSON = 'application/json; charset=utf-8'
TEXT = 'text/plain; charset=utf-8'
HTML = 'text/html; charset=utf-8'


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/rc':
            with open(PAGE, 'rb') as page:
                self.answer(200, HTML, page.read())
        elif url.path == '/servers':
            self.run_script(RC, 'status')
        elif url.path == '/info':
            self.run_script(INFO, folder_of(url))
        else:
            self.send_error(404)

    def do_POST(self):
        # a browser sends the saved password with requests from other sites too
        if self.headers.get('Sec-Fetch-Site', 'same-origin') != 'same-origin':
            self.send_error(403)
            return
        url = urlsplit(self.path)
        if url.path == '/start':
            self.run_script(RC, 'start', folder_of(url))
        elif url.path == '/stop':
            self.run_script(RC, 'stop', folder_of(url))
        else:
            self.send_error(404)

    def run_script(self, *command):
        """Answers with the output of the script, or with code 400 and its error text."""
        result = subprocess.run(command, capture_output=True)
        if result.returncode == 0:
            self.answer(200, JSON, result.stdout)
        else:
            self.answer(400, TEXT, result.stderr)

    def answer(self, code, content_type, body):
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def folder_of(url):
    return parse_qs(url.query).get('folder', [''])[0]


ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
