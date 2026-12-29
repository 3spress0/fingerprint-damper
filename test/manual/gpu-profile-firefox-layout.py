"""Isolated Firefox reflow and keyboard navigation checks for the manual settings panel.

Linux: FIREFOX_BIN=/path/to/firefox GECKODRIVER_BIN=/path/to/geckodriver
  python3 test/manual/gpu-profile-firefox-layout.py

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
HTML = HTML.replace("</body>", '<script src="gpu-profile-ui.js"></script></body>')
FRAME = b'<!doctype html><html lang="en"><title>Narrow layout fixture</title><iframe id="frame" title="Options fixture" src="/" style="width:320px;height:750px;border:0"></iframe></html>'


def validate():
    with tempfile.TemporaryDirectory(prefix="gpu-panel-layout-", dir=ROOT) as temp:
        work = Path(temp)
        profile_root = work / "profiles"
        profile_root.mkdir()
        class FixtureHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                files = {
                    "/": (HTML.encode(), "text/html"),
                    "/gpu-profile-ui.js": (HELPER, "text/javascript"),
                    "/frame": (FRAME, "text/html"),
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
                def keys(css, value):
                    call("POST", "/element/" + element(css) + "/value", {"text": value})
                assert execute("return location.hostname") == "127.0.0.1"
                assert execute("return document.getElementById('gpu-profile-config').value") == EXPECTED
                summary = "details:has(#gpu-profile-config) > summary"
                # Native keyboard navigation: open disclosure and traverse its controls.
                assert not execute("return document.querySelector('#gpu-profile-config').closest('details').open")
                keys(summary, "\ue004")
                assert execute("return !document.querySelector('#gpu-profile-config').closest('details').contains(document.activeElement)")
                keys(summary, "\ue007")
                assert execute("return document.querySelector('#gpu-profile-config').closest('details').open")
                keys(summary, "\ue004")
                assert execute("return document.activeElement.id") == "gpu-profile-config"
                keys("#gpu-profile-config", "\ue004")
                assert execute("return document.activeElement.id") == "gpu-profile-copy"
                keys("#gpu-profile-copy", "\ue008\ue004\ue000")
                assert execute("return document.activeElement.id") == "gpu-profile-config"
                print("PASS: closed disclosure skips hidden controls; Enter opens; forward and reverse Tab order")
                # Firefox's minimum outer-window width is 500px. Use a same-origin
                # fixture frame to exercise actual narrow content widths instead.
                call("POST", "/url", {"url": f"http://127.0.0.1:{server.server_port}/frame"})
                for width in (320, 400, 560, 800):
                    execute("document.getElementById('frame').style.width=arguments[0]+'px'", width)
                    frame_id = element("#frame")
                    call("POST", "/frame", {"id": {"element-6066-11e4-a52e-4f735466cecf": frame_id}})
                    execute("document.querySelector('#gpu-profile-config').closest('details').open=true")
                    result_layout = execute("""
                    const panel = document.querySelector('section[aria-labelledby=gpu-profile-heading]');
                    const r = panel.getBoundingClientRect();
                    const bad = Array.from(panel.querySelectorAll('h2,p,div,summary,ol,li,label,textarea,button')).filter(e => e.getBoundingClientRect().width && (e.getBoundingClientRect().left < r.left-1 || e.getBoundingClientRect().right > r.right+1)).map(e => e.id || e.tagName);
                    return {width: innerWidth, panelWidth: r.width, overflow: bad, scroll:panel.scrollWidth, client:panel.clientWidth};
                    """)
                    print("Reflow", width, result_layout)
                    assert result_layout["width"] == width, result_layout
                    assert not result_layout["overflow"], result_layout
                    assert result_layout["scroll"] <= result_layout["client"] + 1, result_layout
                    call("POST", "/frame", {"id": None})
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
