"""Checks a published release on a clean Windows PC, with made-up recordings only.

  python scripts/check_release.py v2.4.0 --from v2.0.0

1. Both zips match their SHA256SUMS.txt.
2. The new zip installs into an empty folder, starts from its .exe and opens the demo.
3. The old version, with recordings, is updated the way Command Center does it (new files over the old ones, keeping
   .venv, data, build and the .exe, then setup again), and then put back.
4. The new version's own "Update Pocket Scribe" job installs a newer stand-in release, and goes back by itself when a
   release doesn't start.

It runs the setup, which makes a Desktop icon, and it uses port 8766. Run it on a throwaway PC, such as the
"Check release" workflow's, not on one where you use Pocket Scribe.
"""
import argparse
import functools
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = "nikhilgs817/pocket-scribe"
URL = "http://127.0.0.1:8766"
KEEP = {".venv", "data", "build", "Pocket Scribe Desktop.exe"}   # installhub.json and commandcenter.json
EXE = "Pocket Scribe Desktop.exe"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# Runs inside an installed copy, with that copy's own code, so each version writes recordings the way it does.
SEED = r'''
import json, struct, sys, wave
from app import config, store
for title in sys.argv[1:]:
    m = store.create(title, "", {}, copied=True)
    d = store.sdir(m["id"])
    with wave.open(str(d / "source.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(struct.pack("<h", 1200) * 16000)
    said = f"This is the made-up handover called {title}."
    store.write_json(m["id"], "transcript.json", {"segments": [{"start": 0, "end": 1, "text": said}]})
    store.write_json(m["id"], "summary.json", {"summary": said, "chapters": [], "action_items": [], "open_questions": []})
    store.write_text(m["id"], "runbook.md", f"# {title}\n\n1. {said}\n")
    store.update(m["id"], video_path=str((d / "source.wav").resolve()), status="ready", stage=None, progress=1.0,
                 message="Ready", duration=1, stages={s: "done" for s in store.STAGES},
                 runbook={"state": "done", "updated": m["created"]})
'''


def say(text: str):
    print(f"\n== {text}", flush=True)


def check(ok, text: str):
    print(("  ok    " if ok else "  FAIL  ") + text, flush=True)
    if not ok:
        raise SystemExit("Release check failed: " + text)


def get(path: str, timeout=30):
    with OPENER.open(URL + path, timeout=timeout) as r:
        data = r.read()
    return json.loads(data) if r.headers.get("content-type", "").startswith("application/json") else data.decode("utf-8", "replace")


def post(path: str, body: dict | None = None):
    req = urllib.request.Request(URL + path, data=json.dumps(body or {}).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    with OPENER.open(req, timeout=60) as r:
        return json.loads(r.read())


def running(root: Path | None = None) -> str:
    try:
        return get("/api/version", timeout=2)["version"]
    except urllib.error.HTTPError:               # 2.0.0 has no /api/version: it answers /api/health
        try:
            get("/api/health", timeout=10)
        except OSError:
            return ""
        if not root:
            return "an old version"
        return re.search(r'__version__ = "([^"]+)"', (root / "app" / "__init__.py").read_text(encoding="utf-8"))[1]
    except OSError:
        return ""


def wait_for(version: str, seconds: int, what: str, root: Path | None = None):
    end = time.time() + seconds
    while time.time() < end:
        if running(root) == version:
            return check(True, f"{what}: {version} answers")
        time.sleep(1)
    check(False, f"{what}: {version} did not answer within {seconds} s (got {running(root) or 'nothing'})")


def stop():
    try:
        post("/api/quit")
    except OSError:
        pass
    end = time.time() + 30
    while running() and time.time() < end:
        time.sleep(.5)
    check(not running(), "the app stopped")
    time.sleep(3)                                    # Windows lets go of the files a moment later


def setup(root: Path):
    subprocess.run(["cmd", "/c", "Setup Pocket Scribe Desktop.bat", "hub"], cwd=root, check=True, timeout=1800)
    status = (root / "setup_status.txt").read_text(errors="replace")
    check("DONE" in status.splitlines(), "setup finished")


def start(root: Path, *args, env: dict | None = None):
    log = open(root / "check.log", "ab")
    return subprocess.Popen([str(root / ".venv" / "Scripts" / "python.exe"), "run.py", "--no-browser", *args], cwd=root,
                            stdin=subprocess.DEVNULL, stdout=log, stderr=log, env={**os.environ, **(env or {})},
                            creationflags=0x00000200)


def download(tag: str, cache: Path) -> Path:
    name = f"pocket-scribe-desktop-{tag.lstrip('v')}.zip"
    base = f"https://github.com/{REPO}/releases/download/{tag}/"
    cache.mkdir(parents=True, exist_ok=True)
    for file in (name, "SHA256SUMS.txt"):
        urllib.request.urlretrieve(base + file, cache / file)
    sums = dict(reversed(line.split(maxsplit=1)) for line in (cache / "SHA256SUMS.txt").read_text().splitlines() if line.strip())
    want = next((v for k, v in sums.items() if k.strip().lstrip("*") == name), "")
    check(hashlib.sha256((cache / name).read_bytes()).hexdigest() == want.lower(), f"{name} matches SHA256SUMS.txt")
    return cache / name


def unzip(archive: Path, dest: Path) -> list[str]:
    with zipfile.ZipFile(archive) as z:
        z.extractall(dest)
        return [n for n in z.namelist() if not n.endswith("/") and n.split("/")[0] not in KEEP]


def seed(root: Path, *titles):
    script = root / "check_seed.py"
    script.write_text(SEED, encoding="utf-8")
    subprocess.run([str(root / ".venv" / "Scripts" / "python.exe"), script.name, *titles], cwd=root, check=True, timeout=300)
    script.unlink()


def recordings(root: Path) -> dict:
    """What a person would miss: each recording's title, state and the content of every file it has."""
    out = {}
    for d in sorted((root / "data" / "sessions").iterdir()):
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        files = {str(f.relative_to(d)): hashlib.sha256(f.read_bytes()).hexdigest()
                 for f in sorted(d.rglob("*")) if f.is_file() and f.name != "meta.json"}
        out[d.name] = {"title": meta["title"], "status": meta["status"], "files": files}
    return out


def same_recordings(root: Path, before: dict, when: str):
    after = recordings(root)
    check(after == before, f"{when}: all {len(before)} recordings and their files are unchanged on disk")
    listed = {m["id"]: m["title"] for m in get("/api/sessions")}
    check(listed == {k: v["title"] for k, v in before.items()}, f"{when}: the app lists all {len(before)}")
    for sid, row in before.items():
        said = get(f"/api/sessions/{sid}/transcript")
        check(row["title"] in json.dumps(said), f"{when}: the transcript of '{row['title']}' opens")


def fresh_install(archive: Path, root: Path, version: str, shots: Path):
    say(f"Install {version} in an empty folder")
    unzip(archive, root)
    setup(root)
    check((root / EXE).is_file(), "the .exe was built")
    subprocess.Popen([str(root / EXE)], cwd=root)
    wait_for(version, 90, "started from the .exe")
    check("Pocket Scribe" in get("/"), "the page opens")
    check(get("/api/sessions") == [], "a new install has no recordings")
    stop()
    say("Open the demo")
    start(root, "--demo")
    wait_for(version, 90, "demo")
    demo = get("/api/sessions")
    check(len(demo) > 0, f"the demo has {len(demo)} made-up recordings")
    for m in demo:
        get(f"/api/sessions/{m['id']}")
    check(True, "every demo recording opens")
    edge = Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
    if edge.is_file():
        shots.mkdir(parents=True, exist_ok=True)
        subprocess.run([str(edge), "--headless", "--disable-gpu", "--window-size=1440,900", "--virtual-time-budget=8000",
                        f"--screenshot={shots / 'demo.png'}", URL], timeout=90, check=False)
    stop()


def command_center(old_zip: Path, new_zip: Path, root: Path, old: str, new: str, snapshot: Path):
    say(f"Install {old} and make recordings")
    old_files = unzip(old_zip, root)
    setup(root)
    start(root)
    wait_for(old, 90, "old version", root)
    seed(root, "Payroll server handover", "Certificate renewal", "Nightly batch walkthrough")
    before = recordings(root)
    same_recordings(root, before, old)
    stop()

    say(f"Update {old} to {new}, as Command Center does")
    for name in old_files:
        (snapshot / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / name, snapshot / name)
    new_files = unzip_over(new_zip, root)
    setup(root)
    start(root)
    wait_for(new, 120, "after the update")
    same_recordings(root, before, "after the update")
    run_job("backup")
    run_job("test")
    seed(root, "Recorded after the update")
    before = recordings(root)
    same_recordings(root, before, "new recording")
    stop()

    say(f"Go back to {old}")
    for name in set(new_files) - set(old_files):
        (root / name).unlink(missing_ok=True)
    shutil.copytree(snapshot, root, dirs_exist_ok=True)
    setup(root)
    start(root)
    wait_for(old, 120, "after going back", root)
    same_recordings(root, before, "after going back")
    stop()

    say(f"Forward to {new} again")
    for name in set(old_files) - set(new_files):
        (root / name).unlink(missing_ok=True)
    unzip_over(new_zip, root)
    setup(root)
    start(root)
    wait_for(new, 120, "forward again")
    same_recordings(root, before, "forward again")
    stop()
    return before


def unzip_over(archive: Path, root: Path) -> list[str]:
    with zipfile.ZipFile(archive) as z:
        names = [n for n in z.namelist() if not n.endswith("/") and n.split("/")[0] not in KEEP]
        z.extractall(root, members=names)
    return names


def run_job(job: str):
    started = post(f"/api/hub/{job}/run")
    run = started.get("run") or started.get("id")
    end = time.time() + 600
    while time.time() < end:
        state = get(f"/api/hub/runs/{run}")
        if state.get("state") != "running":
            break
        time.sleep(1)
    check(state.get("state") == "ok", f"job '{job}': {state.get('state')} {state.get('message') or state.get('error') or ''}")


def stand_in(new_zip: Path, folder: Path, version: str, broken: bool):
    """A newer release made from the new one, served from this PC."""
    folder.mkdir(parents=True, exist_ok=True)
    name = f"pocket-scribe-desktop-{version}.zip"
    with zipfile.ZipFile(new_zip) as src, zipfile.ZipFile(folder / name, "w", zipfile.ZIP_DEFLATED) as out:
        for item in src.infolist():
            data = src.read(item)
            if item.filename == "app/__init__.py":
                data = f'"""Pocket Scribe Desktop."""\n\n__version__ = "{version}"\n'.encode()
            if broken and item.filename == "app/main.py":
                data = b"raise RuntimeError('this release is broken on purpose')\n"
            out.writestr(item, data)
    (folder / "SHA256SUMS.txt").write_text(f"{hashlib.sha256((folder / name).read_bytes()).hexdigest()}  {name}\n")
    return name


def own_update(new_zip: Path, root: Path, new: str, before: dict, served: Path):
    say("The app's own update job")
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(served))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def publish(version: str, broken: bool):
        name = stand_in(new_zip, served / version, version, broken)
        (served / "latest.json").write_text(json.dumps({"tag_name": "v" + version, "assets": [
            {"name": n, "browser_download_url": f"{base}/{version}/{n}"} for n in (name, "SHA256SUMS.txt")]}))

    major, minor, patch = (int(x) for x in new.split("."))
    good, bad = f"{major}.{minor}.{patch + 1}", f"{major}.{minor}.{patch + 2}"
    publish(good, broken=False)
    start(root, env={"KTSCRIBE_RELEASES": f"{base}/latest.json"})
    wait_for(new, 90, "before the job")
    post("/api/hub/update/run")
    wait_for(good, 600, "the update job")
    same_recordings(root, before, "after the update job")

    say("A release that doesn't start")
    publish(bad, broken=True)
    time.sleep(5)
    post("/api/hub/update/run")
    log = root / "data" / "update.log"
    end = time.time() + 600
    while time.time() < end and "went back to the old version" not in (log.read_text(errors="replace") if log.exists() else ""):
        time.sleep(2)
    check("went back to the old version" in log.read_text(errors="replace"), "the job went back by itself")
    wait_for(good, 120, "after going back by itself")
    same_recordings(root, before, "after going back by itself")
    stop()
    server.shutdown()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("new", help="the release to check, such as v2.4.0")
    p.add_argument("--from", dest="old", default="v2.0.0", help="the release to update from")
    p.add_argument("--work", default="release-check", help="an empty folder to work in")
    a = p.parse_args()
    if sys.platform != "win32":
        raise SystemExit("This check runs on Windows.")
    check(not running(), "nothing else is using port 8766")
    work = Path(a.work).resolve()
    check(not work.exists() or not any(work.iterdir()), f"{work} is empty")
    new, old = a.new.lstrip("v"), a.old.lstrip("v")
    say("Download both releases")
    new_zip, old_zip = download(a.new, work / "download" / new), download(a.old, work / "download" / old)
    try:
        fresh_install(new_zip, work / "fresh", new, work / "shots")
        before = command_center(old_zip, new_zip, work / "app", old, new, work / "snapshot")
        own_update(new_zip, work / "app", new, before, work / "served")
    finally:
        if running():
            stop()
        for log in (work / "app" / "data" / "update.log", work / "app" / "data" / "server.log",
                    work / "app" / "check.log", work / "fresh" / "check.log", work / "fresh" / "data" / "server.log"):
            if log.exists():
                print(f"\n--- {log.relative_to(work)} (end)\n" + log.read_text(errors="replace")[-3000:])
    say("Passed")


if __name__ == "__main__":
    main()
