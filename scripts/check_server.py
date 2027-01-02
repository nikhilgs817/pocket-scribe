"""Checks a server copy of Pocket Scribe from outside, the way a browser would. Made-up recordings only.

    python scripts/check_server.py shut URL                       nobody gets in without signing in
    python scripts/check_server.py add URL recording.mp4          a real recording becomes a transcript, and a backup
    python scripts/check_server.py same URL                       the recording and the backup are still there
    python scripts/check_server.py restore URL                    the backup puts a changed document back

CHECK_HOST is the public address's host name, CHECK_EMAIL a listed address, and KTSCRIBE_SESSION_KEY the server's own
session key: with it this script makes the cookie that signing in would give. Keep that key out of any real server.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import ccsignin  # noqa: E402

HOST, EMAIL = os.environ.get("CHECK_HOST", "scribe.example.com"), os.environ.get("CHECK_EMAIL", "sam@example.com")
DOOR = ccsignin.Door("KTSCRIBE", "check", {"KTSCRIBE_SESSION_KEY": os.environ.get("KTSCRIBE_SESSION_KEY", "")})
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
TITLE = "Made-up handover"


def ask(path, body=None, method=None, signed=True, host=HOST, raw=None):
    headers = {"Host": host, **({"Cookie": f"{DOOR.cookie}={DOOR.session(EMAIL)}"} if signed else {})}
    data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(sys.argv[2].rstrip("/") + path, data, headers, method=method or ("POST" if data is not None else "GET"))
    try:
        with OPENER.open(req, timeout=120) as r:
            text = r.read().decode("utf-8", "replace")
            return r.status, json.loads(text) if "json" in r.headers.get("content-type", "") else text
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def check(ok, text):
    print(("  ok    " if ok else "  FAIL  ") + text, flush=True)
    if not ok:
        raise SystemExit(1)


def until(what, seconds, look):
    end = time.time() + seconds
    while time.time() < end:
        if found := look():
            return found
        time.sleep(2)
    check(False, f"{what} within {seconds} s")


def job(name, args=None):
    status, row = ask(f"/api/hub/{name}/run", {"args": args or {}})
    check(status == 200, f"job '{name}' starts")
    row = until(f"job '{name}' ends", 120, lambda: (r := ask(f"/api/hub/runs/{row.get('run') or row.get('id')}")[1])["state"] != "running" and r)
    check(row["state"] == "ok", f"job '{name}': {row['state']} {row.get('message') or row.get('error') or ''}")


def mine():
    return next(m for m in ask("/api/sessions")[1] if m["title"] == TITLE)


def shut():
    check(ask("/healthz", signed=False)[0] == 200 and ask("/readyz", signed=False)[0] == 200, "the health checks answer")
    check(ask("/api/sessions", signed=False)[0] == 401, "signed out, nothing is shown")
    check(ask("/api/sessions", signed=False, host="127.0.0.1")[0] == 403, "nobody can pass for the same computer")
    check(ask("/api/sessions", host="other.example.com")[0] == 403, "another host name is refused")
    check(ask("/mcp", {})[0] == 404, "the tools' address isn't there")
    check("Pocket Scribe" in ask("/")[1], "a listed person sees the page")


def add():
    check(ask("/api/settings", {"whisper_model": "tiny", "llm_provider": "none"}, "PUT")[0] == 200, "settings are saved")
    file = Path(sys.argv[3])
    status, row = ask(f"/api/sessions/upload?filename={file.name}&title={TITLE.replace(' ', '%20')}", raw=file.read_bytes())
    check(status == 200, "a recording is uploaded")
    sid = row["id"]
    check(ask(f"/api/sessions/{sid}/resume", {})[0] == 200, "it starts")
    done = until("the recording is ready", 300, lambda: (m := ask(f"/api/sessions/{sid}")[1])["status"] in ("ready", "error") and m)
    check(done["status"] == "ready", f"it is {done['status']} {done.get('error') or ''}")
    said = ask(f"/api/sessions/{sid}/transcript")[1]["segments"]
    check(said, "it was heard as: " + " ".join(s["text"].strip() for s in said)[:120])
    job("backup")
    job("test")


def same():
    sid = mine()["id"]
    check(ask(f"/api/sessions/{sid}/transcript")[1]["segments"], "the recording and its transcript are still there")
    check(ask("/api/hub")[1]["backups"], "so is the backup")


def restore():
    sid = mine()["id"]
    check(ask(f"/api/sessions/{sid}", {"title": "Changed by mistake"}, "PATCH")[0] == 200, "the title is changed")
    job("restore")
    check(mine()["id"] == sid, "the backup put the old title back")


if __name__ == "__main__":
    {"shut": shut, "add": add, "same": same, "restore": restore}[sys.argv[1]]()
    print("Passed")
