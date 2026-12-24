"""Backups of the text and the settings: transcripts, documents, summaries, invites, chats. No videos or pictures, no keys.

One zip per night in data/backups. Each one is read back after writing, and the newest KEEP are kept.
"""
import json
import re
import tempfile
import time
import zipfile
from pathlib import Path

from . import config, store

KEEP = 14
TEXT = (".json", ".md")
_NAME = re.compile(r"backup-\d{8}-\d{6}\.zip")
_ENTRY = re.compile(r"settings\.json|sessions/([\w-]{1,40})/([\w.-]+\.(?:json|md))")


def folder() -> Path:
    return config.DATA_DIR / "backups"


def items() -> list[dict]:
    if not folder().is_dir():
        return []
    files = sorted((p for p in folder().iterdir() if _NAME.fullmatch(p.name)), reverse=True)
    return [{"name": p.name, "made": p.stat().st_mtime, "bytes": p.stat().st_size} for p in files]


def make() -> dict:
    folder().mkdir(parents=True, exist_ok=True)
    stamp = time.time()
    while (dest := folder() / time.strftime("backup-%Y%m%d-%H%M%S.zip", time.localtime(stamp))).exists():
        stamp += 1
    tmp, count = dest.with_suffix(".tmp"), 0
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            # an API key an older version left in the settings stays out of the copy
            safe = {k: v for k, v in config.load().items() if not k.endswith("_key_enc")}
            z.writestr("settings.json", json.dumps(safe, indent=2))
            for d in sorted(config.SESSIONS_DIR.iterdir()):
                for f in sorted(d.iterdir()) if d.is_dir() else []:
                    if f.is_file() and f.suffix in TEXT:
                        z.write(f, f"sessions/{d.name}/{f.name}")
                        count += 1
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None or len(z.namelist()) != count + 1:
                raise RuntimeError("The copy could not be read back, so it was thrown away.")
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)
    for old in items()[KEEP:]:
        (folder() / old["name"]).unlink(missing_ok=True)
    return {"name": dest.name, "bytes": dest.stat().st_size, "files": count}


def test() -> int:
    """Restore the newest backup into an empty folder and open every file. Returns how many recordings came back."""
    newest = folder() / items()[0]["name"]
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(newest) as z:
        names = z.namelist()
        if not all(_ENTRY.fullmatch(n) for n in names) or "settings.json" not in names:
            raise RuntimeError(f"The test restore of {newest.name} found files that don't belong there.")
        z.extractall(tmp)
        for n in names:
            text = (Path(tmp) / n).read_text("utf-8")
            if n.endswith(".json"):
                json.loads(text)
        return len({n.split("/")[1] for n in names if n.endswith("/meta.json")})


def restore(name: str) -> dict:
    """Put the text and settings of one night back. Makes a backup of today's first.

    Recordings added since then stay as they are. One in the trash stays in the trash. One that is gone comes back
    without its video.
    """
    if not _NAME.fullmatch(name or "") or not (folder() / name).is_file():
        raise ValueError("That backup isn't there any more.")
    with zipfile.ZipFile(folder() / name) as z:
        found = {n: z.read(n) for n in z.namelist() if _ENTRY.fullmatch(n)}
    settings = json.loads(found.pop("settings.json"))
    before = make()
    in_trash = {m["id"] for m in store.trashed()}
    back = set()
    for entry, data in found.items():
        sid, file = _ENTRY.fullmatch(entry).groups()
        if sid in in_trash:
            continue
        store.sdir(sid).mkdir(parents=True, exist_ok=True)
        store.frames_dir(sid).mkdir(exist_ok=True)
        store.write_text(sid, file, data.decode("utf-8").replace("\r\n", "\n"))
        back.add(sid)
    config.save({k: v for k, v in settings.items() if k in config.DEFAULTS})
    store.recover_interrupted(go_on=False)
    return {"recordings": len(back), "before": before["name"]}
