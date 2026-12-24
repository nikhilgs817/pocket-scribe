"""Files Pocket Scribe made for itself and no longer needs. Nothing goes until the person has seen the list and said yes.

Each group is (id, name, what it means, the files). A recording's video, texts and screenshots are never in here.
"""
import time
from pathlib import Path

from . import config, media, store

DAYS = 7


def _old(p: Path, limit: float) -> int | None:
    """The size of a file older than the limit, or None. A file that is gone or in use is left alone."""
    try:
        s = p.stat()
    except OSError:
        return None
    return s.st_size if p.is_file() and s.st_mtime < limit else None


def _sound(limit):
    """The copy of the sound that the transcript was made from. It is made again from the video when needed."""
    for m in store.list_all():
        if m["status"] == "ready" and not store.busy(m) and Path(m.get("video_path") or "").is_file():
            p = store.sdir(m["id"]) / "audio.wav"
            if (n := _old(p, limit)) is not None:
                yield p, n, m["title"]


def _exports(limit):
    for m in store.list_all():
        folder = store.sdir(m["id"]) / "exports"
        for p in sorted(folder.iterdir()) if folder.is_dir() else []:
            if (n := _old(p, limit)) is not None:
                yield p, n, p.name


def _partials(limit):
    for p in sorted(config.DATA_DIR.glob("phone-*.partial")):
        if (n := _old(p, limit)) is not None:
            yield p, n, p.name


GROUPS = (("sound", "Copies of the sound", "Made for the transcript. The video keeps its own sound", _sound),
          ("exports", "Old downloads", "Word and PDF files you already saved. They can be made again", _exports),
          ("partials", "Broken-off copies from the phone", "The recording itself is in your Drive", _partials))


def review(days: int = DAYS) -> list[dict]:
    """What a clean-up would take now. Looks only."""
    limit, out = time.time() - days * 86400, []
    for key, name, about, find in GROUPS:
        rows = list(find(limit))
        out.append({"id": key, "name": name, "about": about, "count": len(rows), "bytes": sum(n for _, n, _ in rows),
                    "examples": [label for _, _, label in rows[:5]]})
    return out


def clean(days: int = DAYS) -> tuple[int, int]:
    """Delete it. Returns how many files and how many bytes."""
    limit, count, freed = time.time() - days * 86400, 0, 0
    for key, _, _, find in GROUPS:
        for p, n, _ in list(find(limit)):
            if key == "sound" and not store.get(p.parent.name).get("peaks"):
                store.update(p.parent.name, peaks=media.peaks(p))       # the page draws the sound wave from these
            try:
                p.unlink()
            except OSError:
                continue                 # in use: the next night will do
            count, freed = count + 1, freed + n
    return count, freed
