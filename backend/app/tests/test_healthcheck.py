"""The server health check (backend/deploy/healthcheck.py): when it alerts, reminds and clears."""

import http.server
import importlib.util
import threading
import time
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("healthcheck", Path(__file__).parents[2] / "deploy" / "healthcheck.py")
hc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hc)


def test_a_problem_alerts_on_its_second_run_then_reminds_then_clears():
    down = {"site:x": "x is unreachable"}
    state, lines = hc.update({}, down, now=0)
    assert lines == []  # one bad run could be a blip

    state, lines = hc.update(state, down, now=300)
    assert lines == [":red_circle: x is unreachable"]

    state, lines = hc.update(state, down, now=600)
    assert lines == []  # already reported
    state, lines = hc.update(state, down, now=300 + hc.REMIND_SECONDS)
    assert lines == [":large_orange_circle: still: x is unreachable"]

    state, lines = hc.update(state, {"site:x": None}, now=300 + hc.REMIND_SECONDS + 300)
    assert lines == [":large_green_circle: fixed: x is unreachable"] and state == {}


def test_a_single_blip_never_alerts_or_clears():
    state, _ = hc.update({}, {"disk": "disk 90% full"}, now=0)
    state, lines = hc.update(state, {"disk": None}, now=300)
    assert lines == [] and state == {}


def test_a_removed_container_that_was_alerted_counts_as_cleared():
    state = {"container:old": {"fails": 3, "alerted": 1, "problem": "container old: Exited (1)"}}
    _, lines = hc.update(state, {}, now=600)
    assert lines == [":large_green_circle: fixed: container old: Exited (1) (no longer checked)"]


@pytest.fixture
def server():
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            code = {"/ok": 200, "/login": 401, "/moved": 303}.get(self.path, 500)
            self.send_response(code)
            if code == 303:
                self.send_header("Location", "/ok")
            self.end_headers()

        def log_message(self, *args):
            pass

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def test_site_check_compares_the_status_without_following_redirects(server):
    assert hc.check_site(f"{server}/ok", 200) is None
    assert hc.check_site(f"{server}/login", 401) is None  # a password prompt is the expected answer
    assert hc.check_site(f"{server}/moved", 303) is None  # not followed to /ok
    assert "answered 500" in hc.check_site(f"{server}/broken", 200)
    assert "unreachable" in hc.check_site("http://127.0.0.1:9/", 200, timeout=2)


def test_backup_age_and_memory(tmp_path):
    dump = tmp_path / "app-1.dump"
    dump.write_bytes(b"x")
    assert hc.check_backup(str(tmp_path / "*.dump"), 26, now=time.time()) is None
    assert "hours old" in hc.check_backup(str(tmp_path / "*.dump"), 26, now=time.time() + 30 * 3600)
    assert "no backup" in hc.check_backup(str(tmp_path / "*.missing"), 26, now=time.time())

    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal: 1000 kB\nMemFree: 10 kB\nMemAvailable: 50 kB\n")
    assert "5% of memory" in hc.check_memory(str(meminfo))
