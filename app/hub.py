"""The Automation Hub: everything Pocket Scribe does by itself, with a switch, a time, Run now, a result and a history.

The app keeps the only schedule (in its settings). Command Center sees and runs the same jobs through /mcp.
"""
import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from . import __version__, backup, ccmcp, config, leftovers, llm, phone_inbox, pipeline, startup, store, updater, webcam

TRASH_DAYS = 30
HOLD_DAYS = 7                 # an old video is marked, then deleted this many days later
CATCH_UP = 5                  # "Run now" writes at most this many missing documents or invites
EACH = {"doc": "auto_kt_doc", "invite": "auto_invite", "drive": "drive_outputs"}
SWITCH = {"pick": "auto_process_phone", **EACH, "carry": "auto_carry", "retry": "auto_retry"}
REVIEW = {"videos": "clean_videos_ok", "leftovers": "clean_leftovers_ok"}       # off until the person has seen the list
LATE = 15 * 60                # a job this long past its time without a start counts as missed
SEND_WITHIN = 14              # an invite drafted longer ago than this is no longer waiting to be sent
_lock = threading.RLock()
_began = time.time()
_looked: dict[str, float] = {}          # jobs that look every few minutes: when they last looked without an error
server: ccmcp.CcServer | None = None


# ----------------------------------------------------------------------------- what happened

def _file() -> Path:
    return config.DATA_DIR / "hub.json"


def _state() -> dict:
    data = store._read(_file(), {})
    return {"history": data.get("history", {}), "last": data.get("last", {}), "ok": data.get("ok", {})}


def note(job: str, text: str, ok: bool = True):
    """Add a line to a job's history. Used by the jobs here and by the work that follows each recording."""
    with _lock:
        data = _state()
        rows = data["history"].setdefault(job, [])
        rows.insert(0, {"at": time.time(), "ok": ok, "text": text[:200]})
        del rows[30:]
        if ok:
            data["ok"][job] = rows[0]["at"]
        config.ensure_dirs()
        store._write(_file(), data)


def looked(job: str, error: str = ""):
    """A job that looks every few minutes did so. Its history gets a line only when something changes."""
    rows = _state()["history"].get(job)
    failed = rows[0]["text"] if rows and not rows[0]["ok"] else ""
    if error and error != failed:
        note(job, error, ok=False)
    elif not error:
        _looked[job] = time.time()
        if failed:
            note(job, "Works again")


def _iso(at: float) -> str:
    return datetime.fromtimestamp(at).astimezone().isoformat(timespec="seconds")


def _last(job: str):
    rows = _state()["history"].get(job)
    if not rows:
        return None
    at = _iso(rows[0]["at"])
    return {"job": job, "state": "ok" if rows[0]["ok"] else "failed", "message": rows[0]["text"],
            "started": at, "finished": at}


# ----------------------------------------------------------------------------- the jobs

def _pick(args, progress):
    from . import main
    folder = phone_inbox.folder()
    if folder is None or not folder.is_dir():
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
    return f"{size(backup.make()['bytes'])}, checked"


def _test(args, progress):
    """Really restore the newest backup, in a folder of its own."""
    if not backup.items():
        raise ccmcp.ToolError("There is no backup yet. Run Back up first.")
    n = backup.test()
    return f"Every file opened, {n} recording{'' if n == 1 else 's'}"


def _carry(args, progress):
    rows = store.carry_on()
    for sid in rows:
        pipeline.enqueue("process", sid)
    return f"{len(rows)} carried on" if rows else "Nothing was cut off"


def carry_on_after_start():
    """Called once when the app starts."""
    on = config.load()["auto_carry"]
    rows = store.recover_interrupted(on)
    for sid in rows:
        pipeline.enqueue("process", sid)
    if on:
        looked("carry")
        if rows:
            note("carry", f"{len(rows)} carried on after a restart")


def _retry(args, progress):
    if not _free_ai():
        raise ccmcp.ToolError("This AI is off or bills you, so open the recording and press Carry on there.")
    if not _missed_ai(RETRIES + 99):
        return "Nothing was skipped"
    n = retry_ai(RETRIES + 99)
    if not n:
        raise ccmcp.ToolError("The AI doesn't answer yet.")
    return f"{n} carried on"


def _leftovers(args, progress):
    if not config.load()["clean_leftovers_ok"]:
        raise ccmcp.ToolError("Review this clean-up in Pocket Scribe first. It deletes files.")
    n, freed = leftovers.clean()
    return f"Deleted {n}, {size(freed)} freed" if n else "Nothing is that old yet"


def _log(args, progress):
    freed = trim_log()
    return f"{size(freed)} freed" if freed else "Still small"


def to_send() -> list[dict]:
    """Invites that were drafted and not taken out of Pocket Scribe yet, newest first."""
    since = time.time() - SEND_WITHIN * 86400
    return [m for m in store.list_all() if m["status"] == "ready" and not m.get("invite_taken")
            and (m.get("invite") or {}).get("updated", 0) > since and (store.sdir(m["id"]) / "invite.json").exists()]


def invite_taken(sid: str):
    """Sending is the person's own step, in their own calendar. Pocket Scribe knows only that they took the invite."""
    if not store.get(sid).get("invite_taken"):
        store.update(sid, invite_taken=time.time())
    note("send", store.get(sid)["title"])


def _send(args, progress):
    rows = to_send()
    if not rows:
        return "No invite is waiting"
    if not webbrowser.open(f"http://127.0.0.1:{os.environ.get('KTSCRIBE_PORT', '8766')}/#invite={rows[0]['id']}"):
        raise ccmcp.ToolError("No browser could be opened here. Open Pocket Scribe yourself.")
    return "Opened for you to send"


def _restore(args, progress):
    if pipeline.current()["sid"]:
        raise ccmcp.ToolError("A recording is being processed. Try again when it's done.")
    name = args.get("backup") or next((b["name"] for b in backup.items()), "")
    done = backup.restore(name)
    return f"{done['recordings']} recordings back to how they were"


def _start(args, progress):
    if not startup.is_on():
        raise ccmcp.ToolError("It is switched off. Switch it on first.")
    startup.set_on(True)
    return "Checked, it starts when you sign in"


def _trash(args, progress):
    n = store.purge_trash(TRASH_DAYS)
    return f"Deleted {n}" if n else "Nothing older than 30 days"


def _videos(args, progress):
    """Mark videos older than the approved age, and delete the ones marked a week ago."""
    s = config.load()
    if not s["clean_videos_ok"]:
        raise ccmcp.ToolError("Review this clean-up in Pocket Scribe first. It deletes files.")
    now, limit = time.time(), time.time() - int(s["clean_videos_days"]) * 86400
    marked = gone = freed = 0
    for m in store.list_all():
        if m["status"] != "ready" or store.busy(m) or m.get("keep_video") or m.get("loved") or not store.own_media(m):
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
    if pipeline.current()["sid"] or webcam.active():
        raise ccmcp.ToolError("A recording is being made or processed. Pocket Scribe updates when it's done.")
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
    "pick": ("Pick up phone recordings", "Looks in the Drive folder, starts new ones and tells the phone what became of the others", _pick, False),
    "doc": ("Write the KT document", "From the transcript and the screenshots", _each("doc", "runbook"), False),
    "invite": ("Draft the follow-up invite", "From the to-do list and open questions", _each("invite", "invite"), False),
    "drive": ("Copy results to Google Drive", "Document, invite and the zip for Claude", _each("drive", "drive"), False),
    "backup": ("Back up", f"Copies the text and settings, and checks the copy. Keeps {backup.KEEP}", _backup, False),
    "test": ("Test the backup", "Restores the newest one into an empty folder and opens every file", _test, False),
    "update": ("Update Pocket Scribe", "Backs up first, and goes back if the check fails", _update, True),
    "trash": ("Empty the trash", f"Deletes what has been in the trash for {TRASH_DAYS} days", _trash, False),
    "videos": ("Clean up old videos", f"The video goes {HOLD_DAYS} days after it is marked. Documents, transcripts and "
               "screenshots stay", _videos, False),
    "leftovers": ("Clean up leftovers", f"Sound copies, old downloads and broken-off phone copies, after {leftovers.DAYS} days",
                  _leftovers, False),
    "log": ("Keep the log small", "Cuts it back to its last part when it passes 2 MB", _log, False),
    "carry": ("Finish what was cut off", "A recording that was being worked on when Pocket Scribe closed", _carry, False),
    "retry": ("Do what the AI missed", "When a local AI or AI Bridge was off and is back", _retry, False),
    "start": ("Start with Windows", "Starts Pocket Scribe, hidden, when you sign in, so your web address answers", _start,
              False),
    "send": ("Send the follow-up invite", "Opens the invite. You read it and send it from your own calendar", _send, False),
    "restore": ("Restore a backup", "Puts the text and settings of one night back", _restore, True),
    "restart": ("Restart", "Stops and starts Pocket Scribe", _restart, False),
    "reset": ("Reset settings", "Backs up first. Recordings, keys and the AI choice stay", _reset, True),
}
DAILY = ("backup", "test", "update", "trash", "videos", "leftovers", "log")
BY_HAND = ("send", "restore", "restart", "reset")


# ----------------------------------------------------------------------------- schedule

def daily() -> tuple:
    return tuple(job for job in DAILY if job in shown())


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
    if job in REVIEW and row["enabled"] and not config.load()[REVIEW[job]]:
        raise ccmcp.ToolError("Review this clean-up in Pocket Scribe first. It deletes files.")
    config.save({"schedule": rows})


def _slot(row: dict, now: float, step: int) -> float:
    """The job's newest time up to now (step -1), or its next one (step 1)."""
    t, (h, m) = time.localtime(now), map(int, row["time"].split(":"))
    for d in range(0, 40):
        at = time.mktime((t.tm_year, t.tm_mon, t.tm_mday + d * step, h, m, 0, 0, 0, -1))
        day = time.localtime(at)
        if (at > now) != (step > 0) or row.get("day") not in (None, day.tm_wday) or row.get("monthly") and day.tm_mday != 1:
            continue
        return at
    raise ValueError(f"No time found for {row}")


def _due(row: dict, last: str, now: time.struct_time) -> bool:
    """True once after each of the job's times, also when the PC was asleep or off then."""
    return bool(row["enabled"]) and last < time.strftime("%Y-%m-%d", time.localtime(_slot(row, time.mktime(now), -1)))


def _mark(job: str, day: str):
    with _lock:
        data = _state()
        data["last"][job] = day
        store._write(_file(), data)


def tick(now: time.struct_time | None = None) -> list[str]:
    now, started = now or time.localtime(), []
    rows = config.load()["schedule"]
    for job in daily():
        last = _state()["last"].get(job, "")
        if not last and job != "test":         # new here: start with today's time, don't catch up on the days before
            last = time.strftime("%Y-%m-%d", time.localtime(time.mktime(now) - 86400))
            _mark(job, last)
        if not _due(rows[job], last, now):
            continue
        if job == "update" and (pipeline.current()["sid"] or webcam.active()):
            continue                           # wait until the recording is done
        if job == "test" and not backup.items():
            continue                           # wait for the first backup
        _mark(job, time.strftime("%Y-%m-%d", now))
        try:
            server.cc_job_run(job, confirm=True, who="schedule")
            started.append(job)
        except ccmcp.ToolError:
            pass
    return started


RETRIES = 3
_tried = {"ai": 0.0}


def _free_ai() -> bool:
    return llm.provider(config.load()) in ("ollama", "openai", "bridge")


def _missed_ai(tries: int) -> list[dict]:
    return [m for m in store.list_all() if m.get("ai_away") and m.get("ai_tries", 0) < tries and not store.busy(m)]


def retry_ai(tries: int = RETRIES) -> int:
    """The AI was switched off when a recording needed it. When it answers again, carry on where it stopped.

    Only for a model on the person's own computers or AI Bridge. A company's API costs money, so there the person decides.
    """
    s, kinds = config.load(), {"runbook": "runbook", "invite": "invite"}
    if not _free_ai():
        return 0
    rows = _missed_ai(tries)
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


def trim_log(limit=2_000_000, keep=200_000) -> int:
    """Keep the end of server.log when it gets big. The program may be writing to it, so its place in the file moves too."""
    log = config.DATA_DIR / "server.log"
    if not log.is_file() or (before := log.stat().st_size) <= limit:
        return 0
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
    return before - log.stat().st_size


def _clock():
    while True:
        try:
            tick()
            if time.time() - _tried["ai"] > 120 and config.load()["auto_retry"]:
                _tried["ai"] = time.time()
                n = retry_ai()
                looked("retry")
                if n:
                    note("retry", f"{n} carried on")
        except Exception as e:
            print(f"hub: {e}", file=sys.stderr)
        time.sleep(20)


def uses_phone() -> bool:
    return bool(config.load()["phone_recordings_folder"]) or any(m.get("phone_recording_id") for m in store.list_all())


def health(job: str) -> dict:
    """Did it run? When it last worked, when it runs next, and whether it should have run and didn't."""
    s, data, now = config.load(), _state(), time.time()
    history = data["history"].get(job, [])
    ok = max(data["ok"].get(job, 0), _looked.get(job, 0), *(r["at"] for r in history if r["ok"]), 0)
    out = {"ok": ok or None, "next": None, "missed": False}
    if job in DAILY and (row := s["schedule"][job])["enabled"]:
        slot, last = _slot(row, now, -1), data["last"].get(job, "")
        out["next"] = _slot(row, now, 1)
        out["missed"] = bool(last) and now - slot > LATE and last < time.strftime("%Y-%m-%d", time.localtime(slot))
        out["due"] = slot
    if job in ("pick", "retry") and s[SWITCH[job]] and (job == "retry" or uses_phone()):
        every = max(15, int(s["phone_poll_seconds"])) if job == "pick" else 120
        since = max(_looked.get(job, 0), _began, history[0]["at"] if history else 0)
        out.update(next=_looked.get(job, now) + every, missed=now - since > every + LATE)
    return out


def _cc_health(job: str) -> dict:
    h, rows = health(job), _state()["history"].get(job, [])
    waiting = to_send() if job == "send" else []
    return {"by_hand": job in BY_HAND, "needs_ok": job in REVIEW and not config.load()[REVIEW[job]],
            "due": _iso(min(m["invite"]["updated"] for m in waiting)) if waiting else None,
            "last_ok": _iso(h["ok"]) if h["ok"] else None, "next_run": _iso(h["next"]) if h["next"] else None,
            "missed": h["missed"], "recent": [{"at": _iso(r["at"]), "ok": r["ok"], "text": r["text"]} for r in rows[:10]]}


def next_run() -> dict | None:
    found = [{"job": job, "name": JOBS[job][0], "at": at} for job in daily() if (at := health(job)["next"])]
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


def shown() -> dict:
    """The jobs this computer has: starting with Windows exists only there, and a container is updated from outside."""
    return {job: row for job, row in JOBS.items()
            if (job != "start" or startup.supported()) and not (job == "update" and config.SERVER)}


def view() -> dict:
    s, history = config.load(), _state()["history"]
    jobs = {}
    for job, (name, about, _, _) in shown().items():
        latest = server._latest(job)
        row = {"id": job, "name": name, "about": about, "history": history.get(job, []),
               "running": bool(latest and latest["state"] == "running")}
        if job in SWITCH:
            row["on"] = bool(s[SWITCH[job]])
        if job == "start":
            row["on"] = startup.is_on()
        if job in DAILY:
            row.update(on=s["schedule"][job]["enabled"], time=s["schedule"][job]["time"], day=s["schedule"][job].get("day"))
        row.update(health(job))
        if job in REVIEW:
            row["reviewed"] = bool(s[REVIEW[job]])
        jobs[job] = row
    return {"jobs": jobs, "next": next_run(), "space": space(), "trash": store.trashed(), "backups": backup.items(),
            "videos": {"days": s["clean_videos_days"], "on": s["schedule"]["videos"]["enabled"]},
            "to_send": [{"id": m["id"], "title": m["title"]} for m in to_send()],
            "phone": {"checked": _looked.get("pick", 0), "every": s["phone_poll_seconds"]}, "version": __version__}


def review(job: str, days: int | None = None) -> dict:
    """What a clean-up would take if it ran now. It looks and deletes nothing."""
    if job == "leftovers":
        return {"days": leftovers.DAYS, "groups": leftovers.review()}
    days = max(30, min(365, int(days or config.load()["clean_videos_days"])))
    limit = time.time() - days * 86400
    rows = [m for m in store.list_all() if m["status"] == "ready" and not store.busy(m) and not m.get("keep_video")
            and not m.get("loved") and store.own_media(m) and m["created"] < limit]
    return {"days": days, "groups": [{
        "id": "videos", "name": "Videos", "about": "The document, transcript and screenshots stay", "count": len(rows),
        "bytes": sum(Path(m["video_path"]).stat().st_size for m in rows), "examples": [m["title"] for m in rows[:5]]}]}


def switch(job: str, on: bool, days: int | None = None):
    """The person's own switch on the page. Turning on a clean-up here, after its list, is their one-time OK for it."""
    if job == "videos":
        days = max(30, min(365, int(days or config.load()["clean_videos_days"])))
        config.save({"clean_videos_ok": on, "clean_videos_days": days})
        set_schedule("videos", on)
        if not on:
            for m in store.list_all():
                if m.get("video_goes"):
                    store.update(m["id"], video_goes=None)
    elif job == "leftovers":
        config.save({"clean_leftovers_ok": on})
        set_schedule(job, on)
    elif job == "start" and startup.supported():
        startup.set_on(on)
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
        if job in ("pick", "retry") and text.startswith("Nothing"):
            looked(job)
        elif job != "send":                # that one counts when the person takes the invite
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
        {"key": "auto_carry", "label": "Finish what was cut off", "type": "switch"},
        {"key": "auto_retry", "label": "Do what the AI missed", "type": "switch"},
        *([{"key": "start_with_windows", "label": "Start with Windows", "type": "switch"}]
          if startup.supported() else []),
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
    return {f["key"]: startup.is_on() if f["key"] == "start_with_windows" else s[f["key"]]
            for g in SETTINGS for f in g["fields"]}


def _write(changes: dict) -> None:
    changes = dict(changes)
    on = changes.pop("start_with_windows", None)
    if on is not None and startup.supported():
        startup.set_on(bool(on))
    config.save(config.on_provider_change(changes))


def build() -> ccmcp.CcServer:
    global server
    server = ccmcp.CcServer(llm.APP_ID, "Pocket Scribe Desktop", __version__,
                            history_path=config.DATA_DIR / "runs.sqlite")
    for job, (name, about, fn, ok) in shown().items():
        daily = {}
        if job in DAILY and job not in ("update", "test"):
            daily = {"read_schedule": lambda j=job: _get_schedule(j),
                     "write_schedule": lambda c, j=job: set_schedule(j, c["enabled"], c["time"])}
        when = {"pick": "While Pocket Scribe runs", "update": "Every Sunday, 03:00", "test": "On the 1st of each month, 02:30",
                "carry": "When Pocket Scribe starts", "start": "When you sign in to Windows", "retry": "Every 2 minutes", "send": "When you do it"}.get(job)
        server.add_job(job, name, _wrap(job, fn), about=about, flags=["confirm"] if ok else
                       ["restart"] if job == "restart" else [],
                       args=[{"key": "backup", "label": "Backup file", "type": "text", "help": "Empty is the newest"}]
                       if job == "restore" else [],
                       schedule=when or ("After each recording" if job in EACH else None),
                       last_run=lambda j=job: _last(j), health=lambda j=job: _cc_health(j), **daily)
    server.add_settings(SETTINGS, _read, _write)
    server.add_logs({"app": config.DATA_DIR / "server.log"})
    server.set_status(_status)
    return server


def start():
    threading.Thread(target=_clock, daemon=True, name="hub-clock").start()


def restart():
    """Start a fresh copy that waits for this one to let go of the port, then leave. A container is started again by whatever runs it."""
    if config.SERVER:
        os._exit(0)
    flags = 0x08000000 | 0x00000200 if os.name == "nt" else 0       # no window, own process group
    config.ensure_dirs()
    with open(config.DATA_DIR / "server.log", "ab") as log:
        subprocess.Popen([sys.executable, str(config.ROOT / "run.py"), "--no-browser", "--wait"], cwd=config.ROOT,
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=flags, close_fds=True,
                         start_new_session=os.name != "nt")
    os._exit(0)
