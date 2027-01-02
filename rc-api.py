#!/usr/bin/env python3
# REST server over the Clauster API, and the web interface rc.html at /rc. Listens on this machine only, Caddy gives access from outside.
# Requests and responses: see rc-api.md.

import fnmatch
import importlib.util
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote, urlsplit
from urllib.request import Request, urlopen

HOST = '127.0.0.1'
PORT = 8080
CLAUSTER = 'http://127.0.0.1:7621/api'
TOKEN = os.path.expanduser('~/.clauster/rc-api.token')        # clauster api-token issue
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INFO = os.path.join(SCRIPT_DIR, 'rc-info.py')
CONF = os.path.join(SCRIPT_DIR, 'rc.conf')
PAGE = os.path.join(SCRIPT_DIR, 'rc.html')
TITLE_LENGTH = 60
LIVE = ('starting', 'running')
FAILED = ('crashed', 'error')

JSON = 'application/json; charset=utf-8'
TEXT = 'text/plain; charset=utf-8'
HTML = 'text/html; charset=utf-8'

# rc-info.py reads the session logs; its name has a dash, so it cannot be imported by name
spec = importlib.util.spec_from_file_location('rc_info', INFO)
rc_info = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc_info)


def clauster(method, path, body=None):
    """Request to the Clauster API; its refusal becomes an error with the Clauster text."""
    with open(TOKEN, encoding='utf-8') as file:
        headers = {'Authorization': 'Bearer ' + file.read().strip(), 'Content-Type': 'application/json'}
    data = None if body is None else json.dumps(body).encode()
    try:
        with urlopen(Request(CLAUSTER + path, data, headers, method=method), timeout=60) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(f'Clauster: {json.load(error).get("detail", error.reason)}')


def hidden_patterns():
    """HIDE of rc.conf; without the file, the same patterns rc.sh writes into it."""
    if not os.path.exists(CONF):
        return ['~*', '.*']
    with open(CONF, encoding='utf-8') as file:
        return re.search(r'^HIDE="(.*)"', file.read(), re.M).group(1).split()


def projects():
    """Folder name -> project of Clauster, without the hidden folders."""
    patterns = hidden_patterns()
    return {project['name']: project for project in clauster('GET', '/v1/projects')
            if not any(fnmatch.fnmatchcase(project['name'], pattern) for pattern in patterns)}


def project_of(folder):
    found = projects().get(folder)
    if not found:
        raise RuntimeError(f'folder not found: {folder}')
    return found


def instances_of(folder):
    """Servers of one folder in Clauster, the oldest first."""
    return [i for i in clauster('GET', '/v1/instances') if i['project'] == folder]


def live_instances_of(folder):
    return [i for i in instances_of(folder) if i['status'] in LIVE]


def state(instances):
    """State of a folder from its servers; old stopped servers stay in the list of Clauster."""
    if any(i['status'] in LIVE for i in instances):
        return 'running'
    return 'failed' if instances and instances[-1]['status'] in FAILED else 'stopped'


def servers():
    instances = clauster('GET', '/v1/instances')
    return [{'name': name, 'state': state([i for i in instances if i['project'] == name])}
            for name in projects()]


def start(folder):
    project = project_of(folder)
    if live_instances_of(folder):
        raise RuntimeError(f'already running: {folder}')
    if project['trust_state'] != 'trusted':
        clauster('POST', f'/projects/{quote(folder)}/trust')
    body = {'project': folder}
    if not project['is_git_repo']:
        body['spawn_mode'] = 'same-dir'      # the default of clauster.yml, worktree, needs git
    clauster('POST', '/v1/instances', body)


def stop(folder):
    project_of(folder)
    instances = live_instances_of(folder)
    if not instances:
        raise RuntimeError(f'not running: {folder}')
    for instance in instances:
        clauster('DELETE', '/v1/instances/' + instance['instance_id'])


def title_of(session_id):
    """Start of the first message of a person, without tags; claude.ai titles are not on this machine."""
    log = rc_info.find_session_log(session_id)
    for record in rc_info.log_records(log) if log else []:
        if record.get('type') != 'user' or record.get('isMeta'):
            continue
        content = record['message']['content']
        if not isinstance(content, str):
            content = '\n'.join(part.get('text', '') for part in content)
        for line in re.sub(r'<[^>]*>', '', content).splitlines():
            if line.strip():
                return line.strip()[:TITLE_LENGTH]
    return session_id


def info(folder):
    project_of(folder)
    ids = [i['instance_id'] for i in live_instances_of(folder)]
    if not ids:
        raise RuntimeError(f'server is not running: {folder}')
    tracked = clauster('GET', '/v1/sessions/tracked')
    sessions = sorted((s for i in ids for s in tracked.get(i, [])), key=lambda s: s['started_at'])
    return rc_info.describe_sessions(folder, [(s['local_uuid'], title_of(s['local_uuid'])) for s in sessions])


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/rc':
            with open(PAGE, 'rb') as page:
                self.answer(200, HTML, page.read())
        elif url.path == '/servers':
            self.run(servers)
        elif url.path == '/info':
            self.run(info, folder_of(url))
        else:
            self.send_error(404)

    def do_POST(self):
        # a browser sends the saved password with requests from other sites too
        if self.headers.get('Sec-Fetch-Site', 'same-origin') != 'same-origin':
            self.send_error(403)
            return
        url = urlsplit(self.path)
        if url.path == '/start':
            self.run(start, folder_of(url))
        elif url.path == '/stop':
            self.run(stop, folder_of(url))
        else:
            self.send_error(404)

    def run(self, function, *args):
        """Answers with the result of the function, or with code 400 and the error text."""
        try:
            result = function(*args)
        except (RuntimeError, OSError) as error:
            self.answer(400, TEXT, str(error).encode())
            return
        self.answer(200, JSON, b'' if result is None else json.dumps(result, ensure_ascii=False).encode())

    def answer(self, code, content_type, body):
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def folder_of(url):
    return parse_qs(url.query).get('folder', [''])[0]


ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
