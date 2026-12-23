"""Updates Pocket Scribe from its GitHub releases, for people who don't use Command Center.

check() looks for a newer release. install() downloads the zip, compares it with SHA256SUMS.txt and starts this file as
a separate program, because the app can't replace itself while it runs. That program waits for the app to stop, swaps
the files, starts the new version and asks it for its version. If that fails, the old files go back.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

RELEASES = os.environ.get("KTSCRIBE_RELEASES", "https://api.github.com/repos/nikhilgs817/pocket-scribe/releases/latest")
KEEP = {".venv", "data", "build", ".git", "Pocket Scribe Desktop.exe"}
MAX_ZIP = 200 * 1024 * 1024


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", text)[:3])


def _get(url: str, limit: int = 2_000_000) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "app-updater", "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise RuntimeError("The download is larger than expected.")
    return data


def check() -> dict | None:
    from . import __version__
    try:
        rel = json.loads(_get(RELEASES))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise RuntimeError("No release was found on GitHub.") from None
        raise RuntimeError(f"GitHub answered with error {e.code}.") from None
    except OSError:
        raise RuntimeError("GitHub couldn't be reached.") from None
    if rel.get("draft") or rel.get("prerelease") or _version(rel["tag_name"]) <= _version(__version__):
        return None
    files = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
    name = next((n for n in files if re.fullmatch(r"pocket-scribe-desktop-[\w.]+\.zip", n)), None)
    if not name or "SHA256SUMS.txt" not in files:
        raise RuntimeError("The new release has no download for this app.")
    return {"version": rel["tag_name"].lstrip("v"), "name": name, "zip": files[name], "sums": files["SHA256SUMS.txt"]}


def unpack(data: bytes, dest: Path):
    """Unzip into an empty folder. The zip may hold one top folder or the files themselves."""
    import io
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():
            if n.startswith(("/", "\\")) or ".." in Path(n).parts or ":" in n:
                raise RuntimeError("The download holds an unsafe path.")
        z.extractall(dest)
    inner = [p for p in dest.iterdir()]
    if len(inner) == 1 and inner[0].is_dir():
        top = inner[0]
        for p in list(top.iterdir()):
            p.replace(dest / p.name)
        top.rmdir()
    if not (dest / "run.py").is_file() or not (dest / "app" / "__init__.py").is_file():
        raise RuntimeError("The download isn't Pocket Scribe.")


def install(found: dict, progress=lambda f, m="": None):
    from . import config
    if (config.ROOT / ".git").exists():
        raise RuntimeError("This copy runs from its source code. Update it with git.")
    progress(.1, "Downloading")
    data = _get(found["zip"], MAX_ZIP)
    sums = dict(reversed(line.split(maxsplit=1)) for line in _get(found["sums"]).decode().splitlines() if line.strip())
    want = next((v for k, v in sums.items() if k.strip().lstrip("*") == found["name"]), None)
    if want is None or hashlib.sha256(data).hexdigest() != want.lower():
        raise RuntimeError("The download doesn't match its checksum, so nothing was changed.")
    work = config.DATA_DIR / "update"
    unpack(data, work / "new")
    helper = work / "updater.py"
    shutil.copy2(__file__, helper)          # runs from outside the folder it replaces
    flags = 0x08000000 | 0x00000200 if os.name == "nt" else 0
    with open(config.DATA_DIR / "update.log", "wb") as log:
        subprocess.Popen([sys.executable, str(helper), str(config.ROOT), str(work), found["version"], str(os.getpid())],
                         cwd=work, stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=flags,
                         close_fds=True, start_new_session=os.name != "nt")
    import threading
    threading.Timer(1.5, lambda: os._exit(0)).start()


# ----------------------------------------------------------------------------- the separate program

def _url() -> str:
    return f"http://127.0.0.1:{os.environ.get('KTSCRIBE_PORT', '8766')}/api/version"


def _answers(timeout: float) -> str:
    """The version the running app reports, or "" when it doesn't answer in time."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    end = time.time() + timeout
    while time.time() < end:
        try:
            with opener.open(_url(), timeout=2) as r:
                return json.loads(r.read())["version"]
        except (OSError, ValueError, KeyError):
            time.sleep(.5)
    return ""


def _move(src: Path, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    for p in list(src.iterdir()):
        if p.name in KEEP:
            continue
        for attempt in range(20):            # Windows may hold a file for a moment
            try:
                shutil.move(str(p), str(dest / p.name))
                break
            except OSError:
                if attempt == 19:
                    raise
                time.sleep(.5)


def _start(root: Path) -> subprocess.Popen:
    flags = 0x08000000 | 0x00000200 if os.name == "nt" else 0
    log = open(root / "data" / "server.log", "ab")
    return subprocess.Popen([sys.executable, "run.py", "--no-browser", "--wait"], cwd=root, stdin=subprocess.DEVNULL,
                            stdout=log, stderr=log, creationflags=flags, close_fds=True, start_new_session=os.name != "nt")


def _packages(root: Path):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r",
                    str(root / "requirements.txt")], check=True, timeout=1800)


def swap(root: Path, work: Path, version: str) -> bool:
    end = time.time() + 60
    while _answers(1) and time.time() < end:
        time.sleep(.5)
    old = work / "old"
    shutil.rmtree(old, ignore_errors=True)
    same = (root / "requirements.txt").read_bytes() == (work / "new" / "requirements.txt").read_bytes()
    proc = None
    try:
        _move(root, old)
        _move(work / "new", root)
        if not same:
            _packages(root)
        proc = _start(root)
        if _answers(120) == version:
            return True
        print("the new version did not start")
    except Exception as e:
        print(f"update failed: {e}")
    if proc:
        proc.kill()
        proc.wait()
    bad = work / "bad"
    shutil.rmtree(bad, ignore_errors=True)
    _move(root, bad)
    _move(old, root)
    if not same:
        try:
            _packages(root)
        except Exception as e:
            print(f"old packages: {e}")
    _start(root)
    return False


if __name__ == "__main__":
    ok = swap(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
    print("updated" if ok else "went back to the old version")
