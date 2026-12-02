#!/usr/bin/env python3
"""Server health alerts, run every 5 minutes by quantara-health.timer (see DEPLOY.md).

Checks the sites in HEALTH_CONF and their certificates, disk, memory, containers, failed
systemd units and backup age. A problem has to show up on two runs in a row before it is
reported (one slow response is not an outage). Slack gets one message when problems start,
a reminder every 6 hours while they last, and one when they clear.

Config, one check per line (the server's addresses live there, not in this public repo):
    site https://example.org/ 200       expected status; redirects are not followed
    backup /srv/backups/app/*.dump 26   newest match must be younger than N hours
    unit apps-deploy.service            must not be in the failed state

Standard library only: it runs with the server's python3.
"""

import glob
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

CONF = Path(os.environ.get("HEALTH_CONF", "/srv/ops/health.conf"))
STATE = Path(os.environ.get("HEALTH_STATE", "/var/lib/quantara-health/state.json"))
ENV_FILE = Path(os.environ.get("HEALTH_ENV_FILE", "/home/ubuntu/Quantara/backend/.env"))
CONFIRM_RUNS = 2  # consecutive failing runs before an alert
REMIND_SECONDS = 6 * 3600
DISK_MAX_PCT = 85
MEM_MIN_AVAILABLE_PCT = 10
CERT_MIN_DAYS = 14


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:  # report the 3xx itself
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def check_site(url: str, expected: int, timeout: float = 20) -> str | None:
    try:
        status = _opener.open(urllib.request.Request(url, method="GET"), timeout=timeout).status
    except urllib.error.HTTPError as e:
        status = e.code
    except Exception as e:  # DNS, refused, timeout, TLS
        return f"{url} is unreachable ({type(e).__name__}: {str(e)[:80]})"
    return None if status == expected else f"{url} answered {status}, expected {expected}"


def check_cert(host: str) -> str | None:
    try:
        with socket.create_connection((host, 443), timeout=15) as sock:
            with ssl.create_default_context().wrap_socket(sock, server_hostname=host) as tls:
                not_after = str((tls.getpeercert() or {}).get("notAfter", ""))
    except Exception as e:
        return f"{host}: can't read its certificate ({type(e).__name__})"
    days = (ssl.cert_time_to_seconds(not_after) - time.time()) / 86400
    return None if days >= CERT_MIN_DAYS else f"{host}: certificate expires in {days:.0f} days"


def check_backup(pattern: str, max_hours: float, now: float) -> str | None:
    files = glob.glob(pattern)
    if not files:
        return f"no backup matches {pattern}"
    age = (now - max(os.path.getmtime(f) for f in files)) / 3600
    return None if age <= max_hours else f"newest backup for {pattern} is {age:.0f} hours old"


def check_disk(path: str = "/") -> str | None:
    usage = shutil.disk_usage(path)
    pct = usage.used * 100 / usage.total
    return None if pct <= DISK_MAX_PCT else f"disk {pct:.0f}% full ({usage.free // 2**30} GB free)"


def check_memory(meminfo: str = "/proc/meminfo") -> str | None:
    info = {k: int(v.split()[0]) for k, v in (line.split(":", 1) for line in Path(meminfo).read_text().splitlines())}
    pct = info["MemAvailable"] * 100 / info["MemTotal"]
    return None if pct >= MEM_MIN_AVAILABLE_PCT else f"only {pct:.0f}% of memory available"


def check_containers() -> dict[str, str | None]:
    out = subprocess.run(["docker", "ps", "-a", "--format", "{{.Names}}|{{.Status}}"],
                         capture_output=True, text=True, timeout=30)
    if out.returncode:
        return {"docker": f"docker ps failed: {out.stderr.strip()[:100]}"}
    found: dict[str, str | None] = {}
    for line in out.stdout.splitlines():
        name, status = line.split("|", 1)
        bad = "unhealthy" in status or status.startswith(("Exited", "Restarting", "Dead"))
        found[f"container:{name}"] = f"container {name}: {status}" if bad else None
    return found


def check_unit(unit: str) -> str | None:
    state = subprocess.run(["systemctl", "is-failed", unit], capture_output=True, text=True).stdout.strip()
    return f"{unit} failed (journalctl -u {unit})" if state == "failed" else None


def run_checks(conf: str, now: float) -> dict[str, str | None]:
    results: dict[str, str | None] = {"disk": check_disk(), "memory": check_memory()}
    results.update(check_containers())
    for raw in conf.splitlines():
        parts = raw.split("#", 1)[0].split()
        if not parts:
            continue
        kind, args = parts[0], parts[1:]
        if kind == "site":
            results[f"site:{args[0]}"] = check_site(args[0], int(args[1]))
            host = urlparse(args[0]).hostname or ""
            results[f"cert:{host}"] = check_cert(host)
        elif kind == "backup":
            results[f"backup:{args[0]}"] = check_backup(args[0], float(args[1]), now)
        elif kind == "unit":
            results[f"unit:{args[0]}"] = check_unit(args[0])
    return results


def update(state: dict, results: dict[str, str | None], now: float) -> tuple[dict, list[str]]:
    """New state and the lines to send. state: key -> {"fails", "alerted", "problem"}."""
    new_state, started, still, cleared = {}, [], [], []
    for key, problem in results.items():
        prev = state.get(key)
        if problem is None:
            if prev and prev.get("alerted"):
                cleared.append(prev["problem"])
            continue
        entry = {"fails": (prev or {}).get("fails", 0) + 1, "alerted": (prev or {}).get("alerted", 0), "problem": problem}
        if entry["fails"] >= CONFIRM_RUNS:
            if not entry["alerted"]:
                started.append(problem)
                entry["alerted"] = now
            elif now - entry["alerted"] >= REMIND_SECONDS:
                still.append(problem)
                entry["alerted"] = now
        new_state[key] = entry
    for key, prev in state.items():  # a check that no longer exists (container removed) counts as cleared
        if key not in results and prev.get("alerted"):
            cleared.append(prev["problem"] + " (no longer checked)")
    lines = ([f":red_circle: {p}" for p in started] + [f":large_orange_circle: still: {p}" for p in still]
             + [f":large_green_circle: fixed: {p}" for p in cleared])
    return new_state, lines


def webhook() -> str | None:
    if not ENV_FILE.exists():
        return None
    for line in ENV_FILE.read_text().splitlines():
        if line.startswith("SLACK_WEBHOOK_URL="):
            return line.split("=", 1)[1].strip() or None
    return None


def send(lines: list[str], dry_run: bool) -> None:
    text = f"Server health ({socket.gethostname()}):\n" + "\n".join(lines)
    hook = None if dry_run else webhook()
    if hook is None:
        print(text)
        return
    req = urllib.request.Request(hook, data=json.dumps({"text": text}).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=15)


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    now = time.time()
    results = run_checks(CONF.read_text() if CONF.exists() else "", now)
    if dry_run:
        for key, problem in sorted(results.items()):
            print(f"{'FAIL' if problem else 'ok  '} {key}" + (f": {problem}" if problem else ""))
        return 0
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    new_state, lines = update(state, results, now)
    if lines:
        send(lines, dry_run)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(new_state))
    print(f"{datetime.now(UTC):%F %T} {sum(p is not None for p in results.values())} problem(s), "
          f"{len(results)} checks, {len(lines)} message line(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
