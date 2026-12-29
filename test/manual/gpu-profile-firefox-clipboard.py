"""Trusted-gesture clipboard smoke test for the manual settings panel.

Linux: FIREFOX_BIN=/path/to/firefox GECKODRIVER_BIN=/path/to/geckodriver
  python3 test/manual/gpu-profile-firefox-clipboard.py

Requires a headless Firefox and compatible geckodriver. Uses the exact panel
markup and helper in an isolated loopback page; never installs the complete
extension, opens remote websites, or touches a normal user profile.
"""
import json
import os
import re
import socket
import subprocess
import tempfile
import time
import urllib.request
import urllib.error
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIREFOX = Path(os.environ["FIREFOX_BIN"]).resolve()
DRIVER = Path(os.environ["GECKODRIVER_BIN"]).resolve()
EXPECTED = "\n".join(
    line for line in (ROOT / "profiles/gpu-restriction/user.js").read_text().splitlines()
    if line.startswith("user_pref(")
)
HTML = (ROOT / "src/options.html").read_text()
HELPER = (ROOT / "src/gpu-profile-ui.js").read_bytes()
# Test only the exact manual-panel markup and helper, not the other scripts.
HTML = re.sub(r"<script\b[^>]*>.*?</script>", "", HTML, flags=re.I | re.S)
HTML = HTML.replace("</body>", """
<label for="fixture-paste-target">Test paste target</label>
<textarea id="fixture-paste-target"></textarea>
<button id="fixture-seed" type="button">Seed test clipboard</button>
<script src="gpu-profile-ui.js"></script>
<script src="fixture-seed.js"></script>
</body>""")


def validate():
    with tempfile.TemporaryDirectory(prefix="gpu-panel-clipboard-", dir=ROOT) as temp:
        work = Path(temp)
        profile_root = work / "profiles"
        profile_root.mkdir()
        class FixtureHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                files = {
                    "/": (HTML.encode(), "text/html"),
                    "/gpu-profile-ui.js": (HELPER, "text/javascript"),
                    "/fixture-seed.js": (b"document.getElementById('fixture-seed').addEventListener('click', async () => { await navigator.clipboard.writeText('disposable-fixture-sentinel'); document.getElementById('fixture-seed').textContent = 'Seeded'; });", "text/javascript"),
                }
                if self.path not in files:
                    self.send_error(404)
                    return
                body, mime = files[self.path]
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        serving = threading.Thread(target=server.serve_forever, daemon=True)
        serving.start()
        # The test browser and driver communicate only with local fixtures.
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = dict(os.environ, HOME=temp, XDG_CONFIG_HOME=temp, XDG_CACHE_HOME=temp)
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        driver_log = work / "driver.log"
        def request(method, route, payload=None):
            data = None if payload is None else json.dumps(payload).encode()
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}{route}", method=method, data=data,
                headers={"Content-Type": "application/json"},
            )
            try:
                with opener.open(req, timeout=30) as resp:
                    response = json.load(resp)
                    return response.get("value")
            except urllib.error.HTTPError as e:
                raise RuntimeError(e.read().decode()) from e
        session = None
        with driver_log.open("wb") as log:
            proc = subprocess.Popen(
                [str(DRIVER), "--host", "127.0.0.1", "--port", str(port),
                 "--profile-root", str(profile_root)],
                env=env, stdout=log, stderr=subprocess.STDOUT,
            )
            try:
                for _ in range(100):
                    if proc.poll() is not None:
                        raise RuntimeError("Driver exited early")
                    try:
                        request("GET", "/status")
                        break
                    except OSError:
                        time.sleep(.05)
                else:
                    raise RuntimeError("Driver startup timed out")
                result = request("POST", "/session", {"capabilities": {
                    "alwaysMatch": {"browserName": "firefox", "moz:firefoxOptions": {
                        "binary": str(FIREFOX), "args": ["-headless"],
                    }}}})
                session = "/session/" + result["sessionId"]
                def call(method, route, value=None):
                    return request(method, session + route, value)
                call("POST", "/url", {"url": f"http://127.0.0.1:{server.server_port}/"})
                def execute(script, *args):
                    return call("POST", "/execute/sync", {"script": script, "args": list(args)})
                def element(css):
                    result = call("POST", "/element", {"using": "css selector", "value": css})
                    return result["element-6066-11e4-a52e-4f735466cecf"]
                def click(css):
                    call("POST", "/element/" + element(css) + "/click", {})
                def keys(css, value):
                    call("POST", "/element/" + element(css) + "/value", {"text": value})
                def status():
                    for _ in range(100):
                        s = execute("return document.getElementById('gpu-profile-status').textContent")
                        if s:
                            return s
                        time.sleep(.05)
                    raise RuntimeError("Copy feedback did not appear")
                def paste():
                    # Only paste data just copied by this disposable browser.
                    # No clipboard read permission or script-level clipboard read.
                    call("POST", "/element/" + element("#fixture-paste-target") + "/clear", {})
                    keys("#fixture-paste-target", "\ue009v\ue000")
                    return execute("return document.getElementById('fixture-paste-target').value")
                def seed():
                    execute("document.getElementById('fixture-seed').textContent = 'Seed test clipboard'")
                    click("#fixture-seed")
                    for _ in range(100):
                        if execute("return document.getElementById('fixture-seed').textContent") == "Seeded":
                            break
                        time.sleep(.05)
                    else:
                        raise RuntimeError("Test clipboard seed failed")
                    assert paste() == "disposable-fixture-sentinel", "Clipboard seed round trip failed"

                assert execute("return location.hostname") == "127.0.0.1"
                assert execute("return isSecureContext")
                assert execute("return document.getElementById('gpu-profile-config').value") == EXPECTED
                click("details:has(#gpu-profile-config) > summary")
                seed()
                click("#gpu-profile-copy")
                assert status().startswith("Settings copied."), status()
                assert paste() == EXPECTED, "Trusted click clipboard round trip failed"
                print("PASS: real loopback-origin clipboard copy and paste after trusted click")
                # Reset only the test feedback, then activate the button with Enter.
                execute("document.getElementById('gpu-profile-status').textContent = ''")
                seed()
                keys("#gpu-profile-copy", "\ue007")
                assert status().startswith("Settings copied."), status()
                assert paste() == EXPECTED, "Keyboard activation clipboard round trip failed"
                print("PASS: real clipboard copy and paste after keyboard activation")
                print("Firefox", result["capabilities"]["browserVersion"])
            except Exception:
                print(driver_log.read_text(errors="replace")[-3500:])
                raise
            finally:
                if session:
                    try:
                        request("DELETE", session)
                    except (OSError, RuntimeError):
                        pass
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                server.shutdown()
                server.server_close()
                serving.join(timeout=3)


if __name__ == "__main__":
    validate()
