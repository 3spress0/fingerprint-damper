#!/usr/bin/env python3
"""Exercise the packaged extension in Firefox using only loopback fixtures."""

import argparse
from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import socket
import subprocess
from tempfile import TemporaryDirectory
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener


CANVAS_PROBE = """
const c = document.createElement('canvas');
c.width = c.height = 32;
const ctx = c.getContext('2d');
ctx.fillStyle = '#38719b';
ctx.fillRect(0, 0, c.width, c.height);
return Array.from(ctx.getImageData(0, 0, c.width, c.height).data);
"""


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        html = '<!doctype html><title>Local canvas probe</title>'
        if self.path == '/parent':
            html += f'<iframe src="http://127.0.0.1:{self.server.server_port}/child"></iframe>'
        body = html.encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def make_client(port):
    # WebDriver is bound to loopback; do not send its requests through a proxy.
    client = build_opener(ProxyHandler({}))

    def request(path, data=None, method=None):
        body = None if data is None else json.dumps(data).encode()
        req = Request(f'http://127.0.0.1:{port}{path}', data=body, method=method,
                      headers={'Content-Type': 'application/json'})
        try:
            with client.open(req, timeout=40) as response:
                return json.load(response)['value']
        except HTTPError as exc:
            value = json.load(exc).get('value', {})
            raise RuntimeError(f'{path}: {value.get("message", exc.reason)}') from exc

    return request


@contextmanager
def firefox(request, binary, profile):
    result = request('/session', {'capabilities': {'alwaysMatch': {
        'browserName': 'firefox',
        'moz:firefoxOptions': {'binary': binary, 'args': ['-headless', '-profile', profile]},
    }}})
    session = '/session/' + result['sessionId']
    try:
        yield session, result['capabilities']['browserVersion']
    finally:
        request(session, method='DELETE')


def sample(request, session, url=None, frame=False):
    if url is not None:
        request(session + '/url', {'url': url})
    if frame:
        request(session + '/frame', {'id': 0})
    try:
        # Wait for the extension's asynchronous config round trip. The later
        # cross-origin iframe assertion also rejects its unpartitioned fallback.
        time.sleep(0.35)
        params = {'script': CANVAS_PROBE, 'args': []}
        first = request(session + '/execute/sync', params)
        second = request(session + '/execute/sync', params)
        require(first == second, 'Canvas output changed between consecutive reads.')
        return hashlib.sha256(bytes(first)).digest()
    finally:
        if frame:
            request(session + '/frame', {'id': None})


def smoke(request, binary, profile, package, a, b):
    with firefox(request, binary, profile) as (session, version):
        native = sample(request, session, a)
        request(session + '/moz/addon/install', {'path': package, 'temporary': True})
        first = sample(request, session, a + '/one')
        require(first != native, 'The extension did not damp the fixture canvas.')
        require(first == sample(request, session, a + '/two'), 'Same-origin navigation changed damping.')
        request(session + '/refresh', {})
        require(first == sample(request, session), 'Reload changed damping.')
        require(first != sample(request, session, b), 'Different origins produced the same damped output.')
        embedded_here = sample(request, session, a + '/parent', frame=True)
        embedded_elsewhere = sample(request, session, b + '/parent', frame=True)
        require(first == embedded_here, 'A same-origin frame did not match its top-level page.')
        require(embedded_here != embedded_elsewhere, 'Embedding origin did not partition the child frame.')

    with firefox(request, binary, profile) as (session, _):
        request(session + '/moz/addon/install', {'path': package, 'temporary': True})
        fresh = sample(request, session, a)
        require(fresh != native, 'Damping was missing after restarting Firefox.')
        require(fresh != first, 'A full Firefox restart reused the original damped output.')
    print(f'PASS: Firefox {version} canvas damping, reload stability, origin/frame isolation and session rotation.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xpi', type=Path, help='Packaged Fingerprint Damper XPI')
    parser.add_argument('--firefox', default=shutil.which('firefox'), help='Firefox 142+ executable')
    parser.add_argument('--geckodriver', default=shutil.which('geckodriver'), help='GeckoDriver executable')
    args = parser.parse_args()
    if not args.firefox or not args.geckodriver or not args.xpi.is_file():
        parser.error('An XPI file and Firefox and GeckoDriver executables are required.')

    with TemporaryDirectory(prefix='fpd-smoke-') as tmp, ThreadingHTTPServer(('127.0.0.1', 0), Fixture) as server:
        profile = Path(tmp, 'profile')
        profile.mkdir()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        request = make_client(port)
        with open(Path(tmp, 'driver.log'), 'w+', encoding='utf-8') as log:
            driver = subprocess.Popen([args.geckodriver, '--host', '127.0.0.1', '--port', str(port)],
                                      stdout=log, stderr=log)
            try:
                for _ in range(60):
                    if driver.poll() is not None:
                        raise RuntimeError('GeckoDriver exited before startup.')
                    try:
                        if request('/status')['ready']:
                            break
                    except URLError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError('GeckoDriver did not become ready.')
                smoke(request, str(Path(args.firefox).resolve()), str(profile), str(args.xpi.resolve()),
                      f'http://127.0.0.1:{server.server_port}', f'http://localhost:{server.server_port}')
            except Exception:
                log.seek(0)
                print(log.read()[-6000:])
                raise
            finally:
                driver.terminate()
                try:
                    driver.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    driver.kill()
                    driver.wait()
                server.shutdown()


if __name__ == '__main__':
    main()
