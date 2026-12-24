"""Recordings made in the page with this PC's webcam and microphone.

The browser records with MediaRecorder and sends a small piece every couple of seconds,
so a long meeting never sits in the browser's memory and a crash keeps what was recorded.
Pieces are appended in order to data/webcam/<id>/recording.webm. When recording stops,
ffmpeg copies the streams into a fresh WebM (browsers leave the length out of the file
header) and the result becomes a normal session, processed like any other recording.
"""
import json
import re
import shutil
import threading
import time
import uuid
from pathlib import Path

from . import config, media, store

MAX_CHUNK = 64 * 1024 * 1024          # one piece; the page sends a few MB at most
STALE_SECONDS = 60                     # no piece for this long: treat as left over, not live
_ID = re.compile(r"[0-9a-f]{32}")
_lock = threading.RLock()
_finishing: set[str] = set()


class RecordingError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def root() -> Path:
    return config.DATA_DIR / "webcam"


def _dir(rid: str) -> Path:
    if not isinstance(rid, str) or not _ID.fullmatch(rid):
        raise RecordingError(404, "Recording not found")
    return root() / rid


def _info_path(rid: str) -> Path:
    return _dir(rid) / "info.json"


def _read(rid: str) -> dict:
    try:
        return json.loads(_info_path(rid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise RecordingError(404, "Recording not found") from None


def _write(rid: str, info: dict):
    p = _info_path(rid)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(info, indent=1), encoding="utf-8")
    config.patient(lambda: tmp.replace(p))


def _clean_options(raw) -> dict:
    o = raw if isinstance(raw, dict) else {}
    keep = ("language", "vocabulary", "frame_sensitivity", "describe_frames")
    return {k: o[k] for k in keep if k in o}


def start(title: str = "", options: dict | None = None, kind: str = "video") -> dict:
    """Open a new recording file and return its info."""
    rid = uuid.uuid4().hex
    d = root() / rid
    d.mkdir(parents=True, exist_ok=False)
    (d / "recording.webm").write_bytes(b"")
    now = time.time()
    info = {"id": rid, "title": (title or "").strip()[:200], "options": _clean_options(options),
            "kind": "audio" if kind == "audio" else "video", "started": now, "updated": now,
            "next_seq": 0, "bytes": 0}
    _write(rid, info)
    return info


def append(rid: str, seq: int, data: bytes) -> dict:
    """Add piece number `seq`. A piece sent twice (a retry) is accepted once; a gap is refused."""
    if len(data) > MAX_CHUNK:
        raise RecordingError(413, "That piece of the recording is too large")
    with _lock:
        info = _read(rid)
        if info.get("finished"):
            raise RecordingError(409, "This recording has already been stopped")
        expected = int(info["next_seq"])
        if seq < expected:
            return info                      # already have it
        if seq > expected:
            raise RecordingError(409, f"Missing piece {expected} of the recording")
        with open(_dir(rid) / "recording.webm", "ab") as f:
            f.write(data)
        info.update(next_seq=expected + 1, bytes=int(info["bytes"]) + len(data), updated=time.time())
        _write(rid, info)
        return info


def _remux(src: Path, dest: Path) -> bool:
    """Copy the streams into a new WebM so it has a length and can be seeked. No re-encoding."""
    try:
        r = media._run(["-hide_banner", "-y", "-fflags", "+genpts", "-i", str(src),
                        "-map", "0", "-c", "copy", "-f", "webm", str(dest)])
        return r.returncode == 0 and dest.is_file() and dest.stat().st_size > 0
    except Exception:
        return False


def finish(rid: str) -> dict:
    """Turn the recording into a session and return the session's meta. The caller queues it."""
    with _lock:
        if rid in _finishing:
            raise RecordingError(409, "This recording is already being saved")
        info = _read(rid)
        d = _dir(rid)
        raw = d / "recording.webm"
        if not raw.is_file() or raw.stat().st_size == 0:
            raise RecordingError(400, "Nothing was recorded")
        info["finished"] = True
        _write(rid, info)
        _finishing.add(rid)
    try:
        return _make_session(rid, info, d, raw)
    finally:
        with _lock:
            _finishing.discard(rid)


def _make_session(rid: str, info: dict, d: Path, raw: Path) -> dict:
    fixed = d / "fixed.webm"
    source = fixed if _remux(raw, fixed) else raw
    title = info.get("title") or time.strftime("Recording %b %d %H:%M",
                                               time.localtime(info.get("started") or time.time()))
    try:
        meta = store.create(title, "", info.get("options") or {}, copied=True,
                            staged_source=(source, ".webm"))
    except OSError:
        with _lock:
            info["finished"] = False
            _write(rid, info)
        raise RecordingError(500, "Could not save the recording. Check free disk space.") from None
    meta = store.update(meta["id"], title_auto=not info.get("title"), source="webcam",
                        webcam_kind=info.get("kind", "video"))
    shutil.rmtree(d, ignore_errors=True)
    return meta


def discard(rid: str):
    d = _dir(rid)
    if rid in _finishing:
        raise RecordingError(409, "This recording is being saved")
    if not d.is_dir():
        raise RecordingError(404, "Recording not found")
    shutil.rmtree(d, ignore_errors=True)


def active() -> bool:
    """A recording on this PC got a piece in the last seconds, so this is no moment to restart."""
    for info in root().glob("*/info.json") if root().is_dir() else []:
        try:
            if time.time() - info.stat().st_mtime < STALE_SECONDS:
                return True
        except OSError:
            pass
    return False


def leftovers(now: float | None = None) -> list[dict]:
    """Recordings that stopped getting pieces without being finished, e.g. the page was closed."""
    now = now or time.time()
    out = []
    base = root()
    if not base.is_dir():
        return out
    for d in base.iterdir():
        if not d.is_dir() or not _ID.fullmatch(d.name):
            continue
        try:
            info = _read(d.name)
        except RecordingError:
            continue
        if info.get("bytes", 0) > 0 and now - float(info.get("updated", 0)) > STALE_SECONDS:
            out.append({k: info.get(k) for k in ("id", "title", "kind", "started", "updated", "bytes")})
        elif info.get("bytes", 0) == 0 and now - float(info.get("updated", 0)) > STALE_SECONDS:
            shutil.rmtree(d, ignore_errors=True)   # opened, never recorded anything
    out.sort(key=lambda r: r["started"] or 0, reverse=True)
    return out
