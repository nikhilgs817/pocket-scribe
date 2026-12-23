"""The Automation Hub: everything Pocket Scribe does by itself, with a switch, a time, Run now, a result and a history.

The app keeps the only schedule (in its settings). Command Center sees and runs the same jobs through /mcp.
"""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import __version__, backup, ccmcp, config, llm, phone_inbox, pipeline, store, updater

TRASH_DAYS = 30
HOLD_DAYS = 7                 # an old video is marked, then deleted this many days later
CATCH_UP = 5                  # "Run now" writes at most this many missing documents or invites
EACH = {"doc": "auto_kt_doc", "invite": "auto_invite", "drive": "drive_outputs"}
SWITCH = {"pick": "auto_process_phone", **EACH}
_lock = threading.RLock()
_checked = {"phone": 0.0}
server: ccmcp.CcServer | None = None


# ----------------------------------------------------------------------------- what happened

def _file() -> Path:
    return config.DATA_DIR / "hub.json"


def _state() -> dict:
    data = store._read(_file(), {})
    return {"history": data.get("history", {}), "last": data.get("last", {})}


def note(job: str, text: str, ok: bool = True):
    """Add a line to a job's history. Used by the jobs here and by the work that follows each recording."""
    with _lock:
        data = _state()
        rows = data["history"].setdefault(job, [])
        rows.insert(0, {"at": time.time(), "ok": ok, "text": text[:200]})
        del rows[30:]
        config.ensure_dirs()
        store._write(_file(), data)


def _last(job: str):
    rows = _state()["history"].get(job)
    if not rows:
        return None
    at = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(rows[0]["at"]))
    return {"job": job, "state": "ok" if rows[0]["ok"] else "failed", "message": rows[0]["text"],
            "started": at, "finished": at}


# ----------------------------------------------------------------------------- the jobs

def _pick(args, progress):
    from . import main
    if phone_inbox.folder() is None:
        raise ccmcp.ToolError("The Google Drive folder wasn't found.")
    n = len(main.auto_import_once(force=True))
    return f"{n} new" if n else "Nothing new"


def _missing(part: str) -> list[dict]:
    file = {"doc": "runbook.md", "invite": "invite.json"}.get(part)
    rows = []
    for m in store.list_all():
        if m["status"] != "ready" or store.busy(m):
            continue
        done = (store.sdir(m["id"]) / file).exists() if file else (m.get("drive") or {}).get("state") == "done"
        if not done:
            rows.append(m)
    return rows[:CATCH_UP]


def _each(part: str, kind: str):
    def run(args, progress):
        if part != "drive" and llm.provider(config.load()) == "none":
            raise ccmcp.ToolError("No AI is chosen. Pick one in Settings.")
        if part == "drive" and phone_inbox.folder() is None:
            raise ccmcp.ToolError("The Google Drive folder wasn't found.")
        rows = _missing(part)
        for m in rows:
            store.update(m["id"], **{kind: {"state": "queued", "error": None}})
            pipeline.enqueue(kind, m["id"])
        return f"Started {len(rows)}" if rows else "Nothing was missing"
    return run


def _backup(args, progress):
    made = backup.make()
    text, month = f"{size(made['bytes'])}, checked", time.strftime("%Y-%m")
    if _state()["last"].get("test") != month:            # once a month the copy is really restored, in a folder of its own
        n = backup.test()
        with _lock:
            data = _state()
            data["last"]["test"] = month
            store._write(_file(), data)
        text += f". Test restore worked, {n} recordings"
    return text


def _restore(args, progress):
    if pipeline.current()["sid"]:
        raise ccmcp.ToolError("A recording is being processed. Try again when it's done.")
    name = args.get("backup") or next((b["name"] for b in backup.items()), "")
    done = backup.restore(name)
    return f"{done['recordings']} recordings back to how they were"


def _trash(args, progress):
    n = store.purge_trash(TRASH_DAYS)
    return f"Deleted {n}" if n else "Nothing older than 30 days"


def _videos(args, progress):
    """Mark videos older than the approved age, and delete the ones marked a week ago."""
    s = config.load()
    if not s["clean_videos_ok"]:
        raise ccmcp.ToolError("Turn on this rule in Pocket Scribe first. It deletes videos.")
    now, limit = time.time(), time.time() - int(s["clean_videos_days"]) * 86400
    marked = gone = freed = 0
    for m in store.list_all():
        if m["status"] != "ready" or store.busy(m) or m.get("keep_video") or not store.own_media(m):
            continue
        if m.get("video_goes") and m["video_goes"] <= now:
            freed += store.drop_media(m["id"])
            gone += 1
        elif not m.get("video_goes") and m["created"] < limit:
            store.update(m["id"], video_goes=now + HOLD_DAYS * 86400)
            marked += 1
    parts = [f"Deleted {gone}, {size(freed)} freed"] if gone else []
    if marked:
        parts.append(f"{marked} will go in {HOLD_DAYS} days")
    return ". ".join(parts) or "Nothing is that old yet"


def _update(args, progress):
    if pipeline.current()["sid"]:
        raise ccmcp.ToolError("A recording is being processed. Pocket Scribe updates when it's done.")
    found = updater.check()
    if not found:
        return "Already the newest"
    backup.make()
    updater.install(found, progress)
    return f"Installing {found['version']}, back in a minute"


def _restart(args, progress):
    threading.Timer(0.8, restart).start()
    return "Restarting"


def _reset(args, progress):
    backup.make()
    config.reset()
    return "Settings are back to normal"


# id: (name, what it does, function, needs the person's OK)
JOBS = {
    "pick": ("Pick up phone recordings", "Looks in the Drive folder and starts new ones", _pick, False),
    "doc": ("Write the KT document", "From the transcript and the screenshots", _each("doc", "runbook"), False),
    "invite": ("Draft the follow-up invite", "From the to-do list and open questions", _each("invite", "invite"), False),
    "drive": ("Copy results to Google Drive", "Document, invite and the zip for Claude", _each("drive", "drive"), False),
    "backup": ("Back up", f"Copies the text and settings, and checks the copy. Keeps {backup.KEEP}", _backup, False),
    "update": ("Update Pocket Scribe", "Backs up first, and goes back if the check fails", _update, True),
    "trash": ("Empty the trash", f"Deletes what has been in the trash for {TRASH_DAYS} days", _trash, False),
    "videos": ("Clean up old videos", f"The video goes {HOLD_DAYS} days after it is marked. Documents, transcripts and "
               "screenshots stay", _videos, False),
    "restore": ("Restore a backup", "Puts the text and settings of one night back", _restore, True),
    "restart": ("Restart", "Stops and starts Pocket Scribe", _restart, False),
    "reset": ("Reset settings", "Backs up first. Recordings, keys and the AI choice stay", _reset, True),
}
DAILY = ("backup", "update", "trash", "videos")


# ----------------------------------------------------------------------------- schedule

def _get_schedule(job: str) -> dict:
    row = config.load()["schedule"][job]
    return {"enabled": bool(row["enabled"]), "time": row["time"], "timezone": "local"}


def set_schedule(job: str, enabled: bool | None = None, at: str | None = None):
    rows = config.load()["schedule"]
    row = rows[job]
    if enabled is not None:
        row["enabled"] = bool(enabled)
    if at is not None:
        row["time"] = ccmcp.CcServer._daily({"enabled": True, "time": at, "timezone": "local"})["time"]
    if job == "videos" and row["enabled"] and not config.load()["clean_videos_ok"]:
        raise ccmcp.ToolError("Turn on this rule in Pocket Scribe first. It deletes videos.")
    config.save({"schedule": rows})


def _due(row: dict, last: str, now: time.struct_time) -> bool:
    """A job missed while the PC was asleep runs when it wakes up, once."""
    if not row["enabled"] or last == time.strftime("%Y-%m-%d", now):
        return False
    if row.get("day") is not None and now.tm_wday != row["day"]:
        return False
    return time.strftime("%H:%M", now) >= row["time"]


def tick(now: time.struct_time | None = None) -> list[str]:
    now, started = now or time.localtime(), []
    rows = config.load()["schedule"]
    for job in DAILY:
        with _lock:
            data = _state()
            if not _due(rows[job], data["last"].get(job, ""), now):
                continue
            if job == "update" and pipeline.current()["sid"]:
                continue                       # wait until the recording is done
            data["last"][job] = time.strftime("%Y-%m-%d", now)
            store._write(_file(), data)
        try:
            server.cc_job_run(job, confirm=True, who="schedule")
            started.append(job)
        except ccmcp.ToolError:
            pass
    return started


RETRIES = 3
_tried = {"ai": 0.0, "log": 0.0}


def retry_ai() -> int:
    """The AI was switched off when a recording needed it. When it answers again, carry on where it stopped.

    Only for a model on the person's own computers or AI Bridge. A company's API costs money, so there the person decides.
    """
    s, kinds = config.load(), {"runbook": "runbook", "invite": "invite"}
    if llm.provider(s) not in ("ollama", "openai", "bridge"):
        return 0
    rows = [m for m in store.list_all() if m.get("ai_away") and m.get("ai_tries", 0) < RETRIES and not store.busy(m)]
    if not rows:
        return 0
    try:
        llm.list_models(s)
    except llm.LLMError:
        return 0
    for m in rows:
        store.update(m["id"], ai_away=False, ai_tries=m.get("ai_tries", 0) + 1)
        if m["status"] == "error":
            store.update(m["id"], status="queued", message="Waiting to start", error=None)
            pipeline.enqueue("process", m["id"])
        for part, kind in kinds.items():
            if (m.get(part) or {}).get("state") == "error":
                store.update(m["id"], **{part: {"state": "queued", "error": None}})
                pipeline.enqueue(kind, m["id"])
    return len(rows)


def trim_log(limit=2_000_000, keep=200_000):
    """Keep the end of server.log when it gets big. The program may be writing to it, so its place in the file moves too."""
    log = config.DATA_DIR / "server.log"
    if not log.is_file() or log.stat().st_size <= limit:
        return
    with open(log, "r+b") as f:
        f.seek(-keep, os.SEEK_END)
        end = f.read()
        f.seek(0)
        f.write(end[end.find(b"\n") + 1:])
        f.truncate()
    for fd in (1, 2):
        try:
            if os.path.samestat(os.fstat(fd), log.stat()):
                os.lseek(fd, 0, os.SEEK_END)
        except OSError:
            pass


def _clock():
    while True:
        try:
            tick()
            if time.time() - _tried["ai"] > 120:
                _tried["ai"] = time.time()
                retry_ai()
            if time.time() - _tried["log"] > 86400:
                _tried["log"] = time.time()
                trim_log()
        except Exception as e:
            print(f"hub: {e}", file=sys.stderr)
        time.sleep(20)


def next_run() -> dict | None:
    now, rows, found = time.time(), config.load()["schedule"], []
    for job in DAILY:
        row = rows[job]
        if not row["enabled"]:
            continue
        for d in range(8):
            t = time.localtime(now + d * 86400)
            h, m = map(int, row["time"].split(":"))
            at = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, h, m, 0, 0, 0, -1))
            if at > now and row.get("day") in (None, time.localtime(at).tm_wday):
                found.append({"job": job, "name": JOBS[job][0], "at": at})
                break
    return min(found, key=lambda r: r["at"]) if found else None


# ----------------------------------------------------------------------------- the page's view

def size(n: float) -> str:
    for unit in ("bytes", "KB", "MB"):
        if n < 1000:
            return f"{n:.0f} {unit}"
        n /= 1000
    return f"{n:.1f} GB"


_space = {"at": 0.0, "value": None}


def space() -> dict:
    if time.time() - _space["at"] < 60 and _space["value"]:
        return _space["value"]
    out = {"media": 0, "pictures": 0, "text": 0}
    for root, _, files in os.walk(config.DATA_DIR):
        for f in files:
            try:
                n = os.path.getsize(os.path.join(root, f))
            except OSError:
                continue
            ext = os.path.splitext(f)[1].lower()
            out["pictures" if ext in (".jpg", ".png") else
                "text" if ext in (".json", ".md", ".zip", ".docx", ".pdf", ".log", ".sqlite") else "media"] += n
    _space.update(at=time.time(), value=out)
    return out


def view() -> dict:
    s, history = config.load(), _state()["history"]
    jobs = {}
    for job, (name, about, _, _) in JOBS.items():
        latest = server._latest(job)
        row = {"id": job, "name": name, "about": about, "history": history.get(job, []),
               "running": bool(latest and latest["state"] == "running")}
        if job in SWITCH:
            row["on"] = bool(s[SWITCH[job]])
        if job in DAILY:
            row.update(on=s["schedule"][job]["enabled"], time=s["schedule"][job]["time"], day=s["schedule"][job].get("day"))
        jobs[job] = row
    return {"jobs": jobs, "next": next_run(), "space": space(), "trash": store.trashed(), "backups": backup.items(),
            "videos": {"days": s["clean_videos_days"], "on": s["schedule"]["videos"]["enabled"]},
            "phone": {"checked": _checked["phone"], "every": s["phone_poll_seconds"]}, "version": __version__}


def switch(job: str, on: bool, days: int | None = None):
    """The person's own switch on the page. Turning on the video rule here is their one-time OK for it."""
    if job == "videos":
        days = max(30, min(365, int(days or config.load()["clean_videos_days"])))
        config.save({"clean_videos_ok": on, "clean_videos_days": days})
        set_schedule("videos", on)
        if not on:
            for m in store.list_all():
                if m.get("video_goes"):
                    store.update(m["id"], video_goes=None)
    elif job in SWITCH:
        config.save({SWITCH[job]: on})
    elif job in DAILY:
        set_schedule(job, on)
    else:
        raise KeyError(job)


# ----------------------------------------------------------------------------- Command Center

def _wrap(job: str, fn):
    def run(args, progress):
        try:
            text = fn(args, progress)
        except Exception as e:
            note(job, str(e), ok=False)
            raise
        if not (job == "pick" and text == "Nothing new"):
            note(job, text)
        progress(1, text)
        return text
    return run


def _status() -> dict:
    s, rows = config.load(), store.list_all()
    stopped = [m for m in rows if m["status"] == "error"]
    vitals = [{"label": "Recordings", "value": len(rows), "state": "ok"},
              {"label": "AI", "value": llm.describe(s), "state": "ok"}]
    if stopped:
        return {"state": "warn", "message": f"{len(stopped)} recordings stopped", "vitals": vitals}
    working = pipeline.current()["sid"]
    return {"state": "ok", "message": "Working on a recording" if working else "Running", "vitals": vitals}


SETTINGS = [
    {"id": "auto", "label": "By itself", "fields": [
        {"key": "auto_process_phone", "label": "Start new phone recordings", "type": "switch"},
        {"key": "auto_kt_doc", "label": "Write the KT document", "type": "switch"},
        {"key": "auto_invite", "label": "Draft the follow-up invite", "type": "switch"},
        {"key": "drive_outputs", "label": "Copy results to Google Drive", "type": "switch"},
        {"key": "phone_poll_seconds", "label": "Look for phone recordings every (seconds)", "type": "number",
         "min": 15, "max": 3600}]},
    {"id": "ai", "label": "AI", "fields": [
        {"key": "llm_provider", "label": "AI", "type": "choice", "options": list(llm.PROVIDERS), "flags": ["confirm"],
         "help": "anthropic, chatgpt and gemini send transcripts to that company and bill your key"},
        {"key": "writer_model", "label": "Model for documents", "type": "text"},
        {"key": "assistant_model", "label": "Model for quick answers", "type": "text"},
        {"key": "vision_model", "label": "Model for pictures", "type": "text"}]},
]


def _read() -> dict:
    s = config.load()
    return {f["key"]: s[f["key"]] for g in SETTINGS for f in g["fields"]}


def _write(changes: dict) -> None:
    config.save(config.on_provider_change(changes))


def build() -> ccmcp.CcServer:
    global server
    server = ccmcp.CcServer(llm.APP_ID, "Pocket Scribe Desktop", __version__,
                            history_path=config.DATA_DIR / "runs.sqlite")
    for job, (name, about, fn, ok) in JOBS.items():
        daily = {}
        if job in DAILY and job != "update":
            daily = {"read_schedule": lambda j=job: _get_schedule(j),
                     "write_schedule": lambda c, j=job: set_schedule(j, c["enabled"], c["time"])}
        when = {"pick": "While Pocket Scribe runs", "update": "Every Sunday, 03:00"}.get(job)
        server.add_job(job, name, _wrap(job, fn), about=about, flags=["confirm"] if ok else
                       ["restart"] if job == "restart" else [],
                       args=[{"key": "backup", "label": "Backup file", "type": "text", "help": "Empty is the newest"}]
                       if job == "restore" else [],
                       schedule=when or ("After each recording" if job in EACH else None),
                       last_run=lambda j=job: _last(j), **daily)
    server.add_settings(SETTINGS, _read, _write)
    server.add_logs({"app": config.DATA_DIR / "server.log"})
    server.set_status(_status)
    return server


def start():
    threading.Thread(target=_clock, daemon=True, name="hub-clock").start()


def restart():
    """Start a fresh copy that waits for this one to let go of the port, then leave."""
    flags = 0x08000000 | 0x00000200 if os.name == "nt" else 0       # no window, own process group
    config.ensure_dirs()
    with open(config.DATA_DIR / "server.log", "ab") as log:
        subprocess.Popen([sys.executable, str(config.ROOT / "run.py"), "--no-browser", "--wait"], cwd=config.ROOT,
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=flags, close_fds=True,
                         start_new_session=os.name != "nt")
    os._exit(0)
