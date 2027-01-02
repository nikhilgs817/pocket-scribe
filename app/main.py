"""Pocket Scribe Desktop — local web app. Run with:  python run.py"""
import json
import os
import re
import shutil
import threading
import time
from datetime import date, time as dtime
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import __version__, access, ccmcp, ccsignin, config, demo, exporters, hub, llm, media, outputs, phone_inbox, pipeline, prompts, secret_store, store, webcam

STATIC = config.ROOT / "static"
VIDEO_EXT = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg", ".ts",
             ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma"}

app = FastAPI(title="Pocket Scribe Desktop")
hub.build().mount(app)
EXTRA = set(os.environ.get("KTSCRIBE_HOSTS", "").lower().split(",")) - {""}       # behind a sign-in of the person's own
LOCAL = {"127.0.0.1", "localhost", "[::1]"} | EXTRA
ACCESS = access.from_env()
DOOR = ccsignin.Door("KTSCRIBE", "Pocket Scribe")       # on a server every request passes it, and nobody is "on this computer"


@app.middleware("http")
async def _only_this_page(request: Request, call_next):
    """Another website open in the same browser can't read or change anything here, and from outside only listed people can."""
    if DOOR.server:
        return await call_next(request)
    host = request.headers.get("host", "")
    origin = request.headers.get("origin")
    name = re.sub(r":\d+$", "", host).lower()
    public = ACCESS is not None and name == ACCESS.host
    if not (public or name in LOCAL) or (origin and origin.split("://")[-1] != host):
        return JSONResponse({"detail": "Open Pocket Scribe at its own address."}, status_code=403)
    if public or (name not in EXTRA and access.from_outside(request.headers)):
        if not ACCESS or not await run_in_threadpool(ACCESS.who, request.headers.get(access.HEADER)):
            return JSONResponse({"detail": "This account can't open Pocket Scribe."}, status_code=403)
        if request.url.path.rstrip("/") == "/mcp":        # Command Center runs on this computer
            return JSONResponse({"detail": "Not here."}, status_code=404)
    return await call_next(request)


def _ready() -> bool:
    return os.access(config.SESSIONS_DIR, os.W_OK)


if DOOR.server:
    app.add_middleware(ccsignin.Guard, door=DOOR, ready=_ready)       # added last, so it is the outermost


@app.on_event("startup")
def _startup():
    config.ensure_dirs()
    if config.DEMO:
        demo.seed()
    config.migrate()
    hub.carry_on_after_start()
    if os.environ.pop("KTSCRIBE_AT_SIGNIN", ""):
        hub.note("start", "Started when you signed in")
    pipeline.start_worker()
    hub.start()
    threading.Thread(target=_phone_watcher, daemon=True, name="phone-watcher").start()


def _meta(sid):
    try:
        m = store.get(sid)
    except ValueError:
        m = None
    if not m:
        raise HTTPException(404, "Session not found")
    return m


@app.exception_handler(llm.LLMError)
def _llm_err(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=502)


# ----------------------------------------------------------------------------- system

@app.exception_handler(ccmcp.ToolError)
@app.exception_handler(secret_store.NoStore)
def _told(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.get("/api/version")
def version():
    return {"version": __version__}


_models = {"key": None, "at": 0.0, "models": [], "error": ""}


def _list_models(s: dict, fresh: bool) -> list:
    """Ask the AI for its models. A company's list is asked for every ten minutes at most, a local one every ten seconds."""
    key = (llm.provider(s), llm.base_url(s), llm.api_key(s))
    age = time.time() - _models["at"]
    if fresh or key != _models["key"] or age > (600 if llm.provider(s) in ("anthropic", *llm.CLOUD_URL) else 10):
        _models.update(key=key, at=time.time(), models=[], error="")
        try:
            _models["models"] = llm.list_models(s)
        except Exception as e:
            _models["error"] = str(e)
    if _models["error"]:
        raise llm.LLMError(_models["error"])
    return _models["models"]


@app.get("/api/health")
def health(fresh: bool = False):
    s = config.load()
    out = {"ffmpeg": False, "ollama": False, "models": [], "worker": pipeline.current(),
           "provider": llm.provider(s), "engine": llm.describe(s)}
    try:
        media.ffmpeg_exe()
        out["ffmpeg"] = True
    except Exception as e:
        out["ffmpeg_error"] = str(e)
    try:
        out["models"] = _list_models(s, fresh)
        out["ollama"] = True
        upd = llm.auto_assign(s, out["models"])
        if upd:
            config.save(upd)
    except Exception as e:
        out["ollama_error"] = str(e)
    out["settings"] = config.public(config.load())
    drive = phone_inbox.folder()
    out["drive_folder"] = str(drive or "")
    out["drive_ok"] = bool(drive and drive.is_dir())
    out["version"], out["demo"] = __version__, config.DEMO
    return out


@app.post("/api/quit")
def quit_app():
    """Stop the server (used by the Quit button when Pocket Scribe Desktop runs without a console window)."""
    if config.SERVER:
        raise HTTPException(409, "On a server, stop the container instead.")
    threading.Timer(0.5, lambda: os._exit(0)).start()
    return {"ok": True}


@app.get("/api/settings")
def get_settings():
    return config.public(config.load())


@app.put("/api/settings")
def put_settings(body: dict = Body(...)):
    body.pop("auto_process_since", None)
    for k in ("schedule", "clean_videos_ok", "clean_videos_days"):      # these belong to the Automation Hub
        body.pop(k, None)
    return config.public(config.save(config.on_provider_change(body)))


@app.get("/api/settings/models")
def settings_models():
    s = config.load()
    return {"provider": llm.provider(s), "models": llm.list_models(s)}


@app.get("/api/settings/default-template")
def default_template():
    return {"template": config.DEFAULT_RUNBOOK_TEMPLATE, "runbook_template": config.DEFAULT_RUNBOOK_TEMPLATE,
            "invite_instructions": config.DEFAULT_INVITE_INSTRUCTIONS, "claude_brief": config.DEFAULT_CLAUDE_BRIEF}


@app.post("/api/settings/test-model")
def test_model(body: dict = Body(...)):
    s = config.load()
    t0 = time.time()
    txt = llm.chat_text(s, body["model"], [{"role": "user", "content": "Reply with exactly: OK"}],
                        role="assistant", num_ctx=2048, max_tokens=200)
    return {"reply": txt.strip()[:200], "seconds": round(time.time() - t0, 1)}


# ----------------------------------------------------------------------------- sessions

def _options(raw) -> dict:
    o = raw if isinstance(raw, dict) else json.loads(raw or "{}")
    keep = ("language", "vocabulary", "frame_sensitivity", "describe_frames")
    return {k: o[k] for k in keep if k in o}



_phone_import_lock = threading.Lock()


@app.get("/api/phone-recordings")
def list_phone_recordings():
    directory = phone_inbox.folder()
    result = {"folder": str(directory) if directory else "", "folderAvailable": False, "recordings": []}
    if directory is None:
        return result
    try:
        recordings = phone_inbox.scan(directory)
    except OSError:
        return result
    removed = store.removed_phone_ids()
    sessions_by_recording = {s.get("phone_recording_id"): s for s in store.list_all()}
    result["folderAvailable"] = True
    for rec in sorted(recordings.values(), key=lambda row: row.started_at, reverse=True):
        session = sessions_by_recording.get(rec.id)
        if rec.id in removed and not session:
            continue
        result["recordings"].append({
            "id": rec.id, "title": rec.title, "mode": rec.mode, "startedAt": rec.started_at,
            "durationMs": rec.duration_ms,
            "state": session["status"] if session else "available" if rec.available() else "syncing",
            "sessionId": session["id"] if session else None,
        })
    return result


@app.put("/api/phone-recordings/folder")
def set_phone_folder(body: dict = Body(...)):
    value = body.get("folder")
    if not isinstance(value, str):
        raise HTTPException(400, "Enter the recording folder path.")
    value = value.strip().strip('"')
    if value:
        try:
            path = Path(value).expanduser()
            if not path.is_absolute() or not path.is_dir():
                raise ValueError()
            value = str(path.resolve(strict=True))
        except (OSError, ValueError, RuntimeError):
            raise HTTPException(400, "Folder not found. Use the full path from File Explorer.") from None
    config.save({"phone_recordings_folder": value})
    return {"folder": value}


def _import_phone(recording_id: str, directory: Path | None = None) -> dict:
    with _phone_import_lock:
        for session in store.list_all():
            if session.get("phone_recording_id") == recording_id:
                return session
        directory = directory or phone_inbox.folder()
        try:
            rec = phone_inbox.scan(directory).get(recording_id) if directory else None
        except OSError:
            rec = None
        if rec is None:
            raise HTTPException(404, "Recording unavailable. Check that Google Drive is connected.")
        try:
            staged = phone_inbox.stage(rec)
        except phone_inbox.RecordingNotReady as exc:
            raise HTTPException(409, str(exc)) from None
        except OSError:
            raise HTTPException(409, "Could not copy the recording. Check Drive sync and free disk space.") from None
        try:
            meta = store.create(rec.title, "", {}, copied=True, staged_source=(staged, rec.media.suffix),
                                phone_recording_id=rec.id)
        except OSError:
            raise HTTPException(500, "Could not save the recording in Pocket Scribe Desktop. Check free disk space.") from None
        finally:
            staged.unlink(missing_ok=True)
        pipeline.enqueue("process", meta["id"])
        return meta


@app.post("/api/phone-recordings/{recording_id}/process")
def process_phone_recording(recording_id: str, body: dict = Body(default={})):
    return _import_phone(recording_id)


def auto_import_once(force: bool = False) -> list[str]:
    """Start every phone recording that finished syncing since auto-processing was switched on.
    force: the person pressed Run now, so look even when the switch is off."""
    s = config.load()
    if not (force or s.get("auto_process_phone")):
        return []
    since = s.get("auto_process_since") or ""
    if not since:
        # first run: don't flood the queue with old recordings; start from now
        since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        config.save({"auto_process_since": since})
        return []
    directory = phone_inbox.folder()
    if directory is None or not directory.is_dir():
        if hub.uses_phone():
            hub.looked("pick", "The Google Drive folder wasn't found.")
        return []
    try:
        recordings = phone_inbox.scan(directory)
    except OSError:
        hub.looked("pick", "The Google Drive folder couldn't be read.")
        return []
    hub.looked("pick")
    known = {m.get("phone_recording_id") for m in store.list_all()} | store.removed_phone_ids()
    started = []
    for rec in recordings.values():
        if rec.id in known or not rec.available() or _iso(rec.started_at) < _iso(since):
            continue
        try:
            started.append(_import_phone(rec.id, directory)["id"])
            hub.note("pick", f"{rec.title} arrived")
        except HTTPException:
            continue
    return started


def _iso(value: str) -> float:
    try:
        from datetime import datetime
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


PC_SAYS = {"ready": "ready", "queued": "working", "running": "working", "error": "stopped"}


def tell_phone():
    """The phone shows what became of each recording it sent."""
    directory = phone_inbox.folder()
    states = {m["phone_recording_id"]: PC_SAYS.get(m["status"], "waiting") for m in store.list_all()
              if m.get("phone_recording_id")}
    if directory and directory.is_dir() and states:
        phone_inbox.tell(directory, states)


def _phone_watcher():
    while True:
        try:
            auto_import_once()
            tell_phone()
        except Exception:
            pass
        time.sleep(max(15, int(config.load().get("phone_poll_seconds") or 60)))



# ----------------------------------------------------------------------------- webcam recording

@app.exception_handler(webcam.RecordingError)
def _webcam_err(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.post("/api/webcam/start")
def webcam_start(body: dict = Body(default={})):
    """Open a recording made with this PC's webcam/mic. The page then sends it in pieces."""
    return webcam.start(str(body.get("title") or ""), _options(body.get("options")),
                        "audio" if body.get("kind") == "audio" else "video")


@app.post("/api/webcam/{rid}/chunk")
async def webcam_chunk(rid: str, request: Request, seq: int):
    size = request.headers.get("content-length")
    if size and size.isdigit() and int(size) > webcam.MAX_CHUNK:
        raise HTTPException(413, "That piece of the recording is too large")
    data = await request.body()
    info = webcam.append(rid, seq, data)
    return {"next_seq": info["next_seq"], "bytes": info["bytes"]}


@app.post("/api/webcam/{rid}/finish")
def webcam_finish(rid: str):
    return _wait(webcam.finish(rid)["id"], "Recorded just now", keep=True)


@app.delete("/api/webcam/{rid}")
def webcam_discard(rid: str):
    webcam.discard(rid)
    return {"ok": True}


@app.get("/api/webcam/leftovers")
def webcam_leftovers():
    return webcam.leftovers()


def _wait(sid: str, why: str = "Added just now", keep: bool = False) -> dict:
    """A recording added here waits for the person to check it and press Process.
    keep: made here, so there is no other copy. Never thrown away, whatever is wrong with it."""
    m = store.get(sid)
    try:
        info = media.probe(m["video_path"])
    except Exception as e:
        if keep:
            return store.update(sid, status="waiting", why=why)
        store.delete(sid)
        raise HTTPException(400, f"This file can't be read as a recording. {e}") from None
    if not info["has_audio"] and not keep:
        store.delete(sid)
        raise HTTPException(400, "This file has no sound, so there is nothing to write down.")
    return store.update(sid, status="waiting", why=why, duration=info["duration"], has_video=info["has_video"])


def _row(m: dict) -> dict:
    p = Path(m.get("video_path") or "")
    m["bytes"] = p.stat().st_size if p.is_file() else 0
    m["busy"], m["own_media"] = store.busy(m), store.own_media(m)
    m["step"], m["part"] = pipeline.step(m)
    m["origin"] = "phone" if m.get("phone_recording_id") else "pc"
    return m


@app.get("/api/sessions")
def sessions():
    return [_row(m) for m in store.list_all()]


@app.get("/api/search")
def search(q: str):
    """Recordings where the words were said, shown on a screenshot or used in the title. One hit each."""
    q = " ".join(q.lower().split())
    out = {}
    for m in store.list_all() if q else []:
        if q in m["title"].lower():
            out[m["id"]] = {}
            continue
        said = [(s["start"], s["text"]) for s in store.read_json(m["id"], "transcript.json", {}).get("segments", [])]
        shown = [(f["t"], f.get("caption") or "") for f in store.read_json(m["id"], "frames.json", []) if not f.get("hidden")]
        hit = next(((t, text) for t, text in said + shown if q in text.lower()), None)
        if hit:
            out[m["id"]] = {"t": hit[0], "text": hit[1]}
    return out


# ----------------------------------------------------------------------------- trash and Automation Hub

@app.post("/api/trash/{sid}/restore")
def untrash(sid: str):
    try:
        return store.untrash(sid)
    except (KeyError, ValueError):
        raise HTTPException(404, "It isn't in the trash any more.") from None


@app.delete("/api/trash")
def empty_trash():
    n = store.purge_trash()
    hub._space["at"] = 0
    hub.note("trash", f"Deleted {n} by hand")
    return {"deleted": n}


@app.get("/api/hub")
def hub_view():
    return hub.view()


@app.put("/api/hub/{job}")
def hub_change(job: str, body: dict = Body(...)):
    if job not in hub.SWITCH and job not in hub.DAILY and not (job == "start" and job in hub.shown()):
        raise HTTPException(404)
    if body.get("time") is not None:
        hub.set_schedule(job, at=str(body["time"]))
    if "on" in body:
        hub.switch(job, body["on"] is True, body.get("days"))
    return hub.view()


@app.get("/api/hub/{job}/review")
def hub_review(job: str, days: int | None = None):
    """What a clean-up would take, before the person says yes to it."""
    if job not in hub.REVIEW:
        raise HTTPException(404, "No such job")
    return hub.review(job, days)


@app.post("/api/hub/{job}/run")
def hub_run(job: str, body: dict = Body(default={})):
    """The person pressed the button on the page, which is their OK."""
    return hub.server.cc_job_run(job, body.get("args"), confirm=True, who="page")


@app.get("/api/hub/runs/{run}")
def hub_run_state(run: str):
    hub._space["at"] = 0
    return hub.server.cc_job_status(run)


@app.post("/api/sessions/import")
def import_path(body: dict = Body(...)):
    path = (body.get("path") or "").strip().strip('"')
    p = Path(path)
    if not p.is_file():
        raise HTTPException(400, f"File not found: {path}")
    if p.suffix.lower() not in VIDEO_EXT:
        raise HTTPException(400, f"Unsupported file type: {p.suffix}")
    title = (body.get("title") or "").strip()
    meta = store.create(title or p.stem, str(p.resolve()), _options(body.get("options")), copied=False)
    store.update(meta["id"], title_auto=not title)
    return _wait(meta["id"])


@app.post("/api/sessions/upload")
async def upload(request: Request, filename: str, title: str = "", options: str = "{}"):
    ext = Path(filename).suffix.lower()
    if ext not in VIDEO_EXT:
        raise HTTPException(400, f"Unsupported file type: {ext}")
    meta = store.create(title.strip() or Path(filename).stem, "", _options(options), copied=True)
    sid = meta["id"]
    dest = store.sdir(sid) / f"source{ext}"
    try:
        with open(dest, "wb") as f:
            async for chunk in request.stream():
                f.write(chunk)
    except Exception:
        store.delete(sid)
        raise HTTPException(400, "Upload interrupted")
    store.update(sid, video_path=str(dest), title_auto=not title.strip())
    return _wait(sid)


@app.get("/api/sessions/{sid}")
def session(sid: str):
    m = _row(_meta(sid))
    wav = store.sdir(sid) / "audio.wav"
    if not m.get("peaks") and wav.is_file() and not m["busy"]:       # recorded before the page drew real waves
        m["peaks"] = store.update(sid, peaks=media.peaks(wav))["peaks"]
    m["worker"] = pipeline.current()
    return m


@app.patch("/api/sessions/{sid}")
def patch_session(sid: str, body: dict = Body(...)):
    _meta(sid)
    if "title" in body:
        store.update(sid, title=body["title"].strip()[:200] or "Untitled", title_auto=False)
    if "bundle_goal" in body:
        store.update(sid, bundle_goal=str(body["bundle_goal"])[:4000])
    if body.get("seen") is True:
        store.update(sid, seen=True)
    if body.get("keep_video") is True:
        store.update(sid, keep_video=True, video_goes=None)
    if "loved" in body:                              # a favourite stays on top, and clean-up leaves its video alone
        store.update(sid, loved=body["loved"] is True, **({"video_goes": None} if body["loved"] is True else {}))
    if body.get("invite_taken") is True:            # copied from the page, to be sent by the person
        hub.invite_taken(sid)
    return _meta(sid)


@app.delete("/api/sessions/{sid}")
def delete_session(sid: str):
    _meta(sid)
    pipeline.cancel(sid)
    for _ in range(40):                 # the worker lets go of the files at its next step
        if pipeline.current()["sid"] != sid:
            try:
                store.trash(sid)
                return {"ok": True}
            except OSError:             # Windows: a player may still hold the video
                pass
        time.sleep(0.25)
    raise HTTPException(409, "It's still in use. Try again in a moment.")


@app.post("/api/sessions/{sid}/reveal")
def reveal(sid: str):
    p = Path(_meta(sid).get("video_path") or "")
    folder = p if p.is_file() else store.sdir(sid)
    if os.name == "nt":
        import subprocess
        subprocess.Popen(["explorer", "/select,", str(folder)])
    return {"path": str(folder), "opened": os.name == "nt"}


@app.post("/api/sessions/{sid}/cancel")
def cancel(sid: str):
    m = _meta(sid)
    pipeline.cancel(sid)
    if m["status"] == "queued":         # not started yet, so the worker has nothing to stop
        store.update(sid, status="cancelled", message="Cancelled")
    elif m.get("outputs") and pipeline.current()["sid"] != sid:
        store.update(sid, outputs=None)
    return {"ok": True}


@app.post("/api/sessions/{sid}/resume")
def resume(sid: str, body: dict = Body(default={})):
    m = _meta(sid)
    redo = body.get("redo")  # e.g. "summary", "captions", "frames", "transcript"
    if redo in ("audio", "frames") or (redo == "transcript" and not (store.sdir(sid) / "audio.wav").exists()):
        if not Path(m.get("video_path") or "").is_file():
            raise HTTPException(409, "The video was cleaned up, so this can't be done again.")
        redo = "audio" if redo == "transcript" else redo
    if redo in store.STAGES:
        idx = store.STAGES.index(redo)
        store.update(sid, stages={s: "pending" for s in store.STAGES[idx:]})
        if redo == "frames":
            shutil.rmtree(store.frames_dir(sid), ignore_errors=True)
            store.frames_dir(sid).mkdir(exist_ok=True)
            store.write_json(sid, "frames.json", [])
        if redo == "captions":
            fr = store.read_json(sid, "frames.json", [])
            for f in fr:
                if not f.get("manual"):
                    f["caption"], f["kind"] = "", "screen"
            store.write_json(sid, "frames.json", fr)
    if body.get("options"):
        opts = dict(m.get("options") or {})
        opts.update(_options(body["options"]))
        store.update(sid, options=opts)
    if redo == "audio":                    # start over: the title stays, the texts are written again
        blank = {"state": "none", "error": None}
        store.update(sid, title_auto=False, runbook=blank, invite=blank, drive=blank)
        store.write_text(sid, "runbook.prev.md", store.read_text(sid, "runbook.md"))
    store.update(sid, status="queued", message="Queued", error=None, cut=0)
    pipeline.enqueue("process", sid)
    return store.get(sid)


@app.get("/api/sessions/{sid}/video")
def video(sid: str):
    m = _meta(sid)
    p = Path(m.get("video_path") or "")
    if not p.is_file():
        raise HTTPException(404, "Video file not found (was it moved or deleted?)")
    return FileResponse(p)


# ----------------------------------------------------------------------------- transcript

@app.get("/api/sessions/{sid}/transcript")
def transcript(sid: str):
    _meta(sid)
    return store.read_json(sid, "transcript.json", {"partial": True, "segments": []})


@app.put("/api/sessions/{sid}/transcript/segment")
def edit_segment(sid: str, body: dict = Body(...)):
    _meta(sid)
    t = store.read_json(sid, "transcript.json", {"segments": []})
    for s in t["segments"]:
        if s["id"] == body["id"]:
            s["text"] = body["text"].strip()
    store.write_json(sid, "transcript.json", t)
    return {"ok": True}


@app.post("/api/sessions/{sid}/transcript/replace")
def replace_all(sid: str, body: dict = Body(...)):
    _meta(sid)
    find, repl = body.get("find", ""), body.get("replace", "")
    if not find:
        raise HTTPException(400, "Nothing to find")
    flags = 0 if body.get("case") else re.IGNORECASE
    pat = re.compile((r"\b%s\b" if body.get("whole") else "%s") % re.escape(find), flags)
    t = store.read_json(sid, "transcript.json", {"segments": []})
    n = 0
    for s in t["segments"]:
        s["text"], k = pat.subn(repl, s["text"])
        n += k
    store.write_json(sid, "transcript.json", t)
    return {"count": n}


@app.get("/api/sessions/{sid}/summary")
def summary(sid: str):
    _meta(sid)
    return store.read_json(sid, "summary.json", {})


# ----------------------------------------------------------------------------- screenshots

@app.get("/api/sessions/{sid}/frames")
def frames(sid: str):
    _meta(sid)
    return store.read_json(sid, "frames.json", [])


@app.get("/api/sessions/{sid}/frames/{fid}.jpg")
def frame_img(sid: str, fid: str):
    if not re.fullmatch(r"F\d{4,5}", fid):
        raise HTTPException(404)
    p = store.frames_dir(sid) / f"{fid}.jpg"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, headers={"Cache-Control": "max-age=86400"})


@app.patch("/api/sessions/{sid}/frames/{fid}")
def patch_frame(sid: str, fid: str, body: dict = Body(...)):
    _meta(sid)
    fr = store.read_json(sid, "frames.json", [])
    for f in fr:
        if f["id"] == fid:
            for k in ("caption", "hidden", "kind"):
                if k in body:
                    f[k] = body[k]
    store.write_json(sid, "frames.json", fr)
    return {"ok": True}


@app.delete("/api/sessions/{sid}/frames/{fid}")
def delete_frame(sid: str, fid: str):
    _meta(sid)
    fr = [f for f in store.read_json(sid, "frames.json", []) if f["id"] != fid]
    store.write_json(sid, "frames.json", fr)
    (store.frames_dir(sid) / f"{fid}.jpg").unlink(missing_ok=True)
    return {"ok": True}


@app.post("/api/sessions/{sid}/frames/capture")
def capture(sid: str, body: dict = Body(...)):
    m = _meta(sid)
    t = float(body.get("t", 0))
    fr = store.read_json(sid, "frames.json", [])
    nums = [int(f["id"][1:]) for f in fr] + [0]
    fid = f"F{max(nums) + 1:04d}"
    media.grab_frame(m["video_path"], t, store.frames_dir(sid) / f"{fid}.jpg")
    item = {"id": fid, "t": round(t, 2), "caption": body.get("caption", ""), "kind": "screen",
            "hidden": False, "manual": True}
    fr.append(item)
    fr.sort(key=lambda f: f["t"])
    store.write_json(sid, "frames.json", fr)
    return item


@app.post("/api/sessions/{sid}/frames/{fid}/describe")
def describe_frame(sid: str, fid: str):
    _meta(sid)
    s = config.load()
    if not s.get("vision_model"):
        raise HTTPException(400, "No vision model selected in Settings")
    fr = store.read_json(sid, "frames.json", [])
    f = next((x for x in fr if x["id"] == fid), None)
    if not f:
        raise HTTPException(404)
    segs = store.read_json(sid, "transcript.json", {}).get("segments", [])
    img = pipeline._jpeg_b64(store.frames_dir(sid) / f"{fid}.jpg")
    cap = llm.chat_text(s, s["vision_model"], [{"role": "user", "images": [img],
                        "content": prompts.CAPTION_PROMPT.format(time=prompts.ts(f["t"]),
                        context=pipeline._context_around(segs, f["t"]))}],
                        role="vision", num_ctx=8192, max_tokens=160, temperature=0.1).strip()
    f["caption"], f["kind"] = ("Webcam / people view", "webcam") if cap.upper().startswith("WEBCAM") \
        else (cap.split("\n")[0][:400], "screen")
    store.write_json(sid, "frames.json", fr)
    return f


# ----------------------------------------------------------------------------- runbook

@app.get("/api/sessions/{sid}/runbook")
def get_runbook(sid: str):
    m = _meta(sid)
    return {"text": store.read_text(sid, "runbook.md"), "status": m.get("runbook"),
            "has_previous": (store.sdir(sid) / "runbook.prev.md").exists()}


@app.put("/api/sessions/{sid}/runbook")
def put_runbook(sid: str, body: dict = Body(...)):
    m = _meta(sid)
    if m.get("runbook", {}).get("state") == "running":
        raise HTTPException(409, "Runbook is being generated")
    store.write_text(sid, "runbook.md", body.get("text", ""))
    store.update(sid, runbook={"updated": time.time(), "state": "done" if body.get("text") else "none"})
    return {"ok": True}


@app.post("/api/sessions/{sid}/runbook/generate")
def gen_runbook(sid: str, body: dict = Body(default={})):
    m = _meta(sid)
    if not store.read_json(sid, "transcript.json", {}).get("segments"):
        raise HTTPException(400, "Transcript isn't ready yet")
    if m.get("runbook", {}).get("state") in ("running", "queued"):
        raise HTTPException(409, "Already generating")
    store.update(sid, runbook={"state": "queued", "error": None, "phase": "Queued"})
    pipeline.enqueue("runbook", sid, instructions=body.get("instructions", ""))
    return {"ok": True}


@app.post("/api/sessions/{sid}/runbook/cancel")
def cancel_runbook(sid: str):
    _meta(sid)
    pipeline.cancel(sid)
    return {"ok": True}


@app.post("/api/sessions/{sid}/runbook/restore")
def restore_runbook(sid: str):
    _meta(sid)
    prev = store.read_text(sid, "runbook.prev.md")
    if not prev:
        raise HTTPException(404, "No previous version")
    cur = store.read_text(sid, "runbook.md")
    store.write_text(sid, "runbook.md", prev)
    store.write_text(sid, "runbook.prev.md", cur)
    return {"text": prev}


# ----------------------------------------------------------------------------- invite, Claude bundle, Drive

@app.get("/api/sessions/{sid}/invite")
def get_invite(sid: str):
    m = _meta(sid)
    return {"invite": store.read_json(sid, "invite.json", None), "status": m.get("invite") or {"state": "none"}}


@app.put("/api/sessions/{sid}/invite")
def put_invite(sid: str, body: dict = Body(...)):
    _meta(sid)
    inv = store.read_json(sid, "invite.json", {}) or {}
    for k in ("subject", "body"):
        if k in body:
            inv[k] = str(body[k])
    try:
        if "day" in body:
            inv["day"] = date.fromisoformat(body["day"]).isoformat()
        if "time" in body:
            inv["time"] = dtime.fromisoformat(body["time"]).strftime("%H:%M")
        if "duration_minutes" in body:
            inv["duration_minutes"] = max(5, min(480, int(body["duration_minutes"])))
    except (TypeError, ValueError):
        raise HTTPException(400, "Check the day, the time and the minutes.") from None
    store.write_json(sid, "invite.json", inv)
    return inv


@app.post("/api/sessions/{sid}/invite/generate")
def gen_invite(sid: str):
    m = _meta(sid)
    if not store.read_json(sid, "transcript.json", {}).get("segments"):
        raise HTTPException(400, "Transcript isn't ready yet")
    if (m.get("invite") or {}).get("state") in ("running", "queued"):
        raise HTTPException(409, "Already drafting")
    store.update(sid, invite={"state": "queued", "error": None})
    pipeline.enqueue("invite", sid)
    return {"ok": True}


@app.get("/api/sessions/{sid}/bundle")
def bundle_preview(sid: str):
    m = _meta(sid)
    files = outputs.bundle_files(sid, config.load())
    return {"goal": m.get("bundle_goal", ""), "brief": files["BRIEF.md"].decode(),
            "files": [{"name": k, "bytes": len(v)} for k, v in files.items()]}


@app.post("/api/sessions/{sid}/drive")
def to_drive(sid: str):
    _meta(sid)
    if outputs.drive_outputs_dir() is None:
        raise HTTPException(400, "Google Drive folder not found. Set it in Settings > Phone and Drive.")
    store.update(sid, drive={"state": "queued", "error": None})
    pipeline.enqueue("drive", sid)
    return {"ok": True}


@app.post("/api/sessions/{sid}/drive/open")
def open_drive_folder(sid: str):
    m = _meta(sid)
    path = (m.get("drive") or {}).get("path") or ""
    if not path or not Path(path).is_dir():
        raise HTTPException(404, "The Drive copy isn't there yet.")
    if hasattr(os, "startfile"):
        os.startfile(path)  # type: ignore[attr-defined]
    return {"path": path}


# ----------------------------------------------------------------------------- exports

def _safe_name(s):
    return re.sub(r"[^\w\- ]+", "", s).strip().replace(" ", "_")[:80] or "session"


@app.get("/api/sessions/{sid}/export/{what}.{fmt}")
def export(sid: str, what: str, fmt: str):
    m = _meta(sid)
    title = m.get("title") or "KT session"
    segs = store.read_json(sid, "transcript.json", {}).get("segments", [])
    summ = store.read_json(sid, "summary.json", {})
    name = f"{_safe_name(title)}_{what}.{fmt}"
    tmp = store.sdir(sid) / "exports"
    tmp.mkdir(exist_ok=True)

    if what == "transcript":
        if fmt == "txt":
            body = f"{title}\n\n" + exporters.transcript_txt(segs)
        elif fmt == "srt":
            body = exporters.transcript_srt(segs)
        elif fmt in ("md", "docx", "pdf"):
            body = exporters.transcript_md(title, segs, summ)
        else:
            raise HTTPException(400)
    elif what == "runbook":
        body = store.read_text(sid, "runbook.md")
        if not body.strip():
            raise HTTPException(400, "Runbook is empty")
    elif what == "summary":
        body = f"# {title}\n\n" + exporters.summary_md(summ)
    elif what == "invite":
        inv = store.read_json(sid, "invite.json", None)
        if not inv:
            raise HTTPException(400, "No meeting invite yet")
        hub.invite_taken(sid)
        if fmt == "ics":
            return Response(outputs.invite_ics(inv, sid), media_type="text/calendar; charset=utf-8",
                            headers={"Content-Disposition": f'attachment; filename="{name}"'})
        body = outputs.invite_text(inv)
    elif what == "bundle" and fmt == "zip":
        data = outputs.bundle_zip(sid, config.load())
        return Response(data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{_safe_name(title)}_claude_bundle.zip"'})
    else:
        raise HTTPException(404)

    if fmt in ("txt", "srt", "md"):
        if fmt == "md" and what == "runbook":
            body = re.sub(r"\(frame:(F\d+)\)", r"(frames/\1.jpg)", body)
        return Response(body, media_type="text/plain; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})
    out = tmp / name
    if fmt == "docx":
        exporters.to_docx(body, store.frames_dir(sid), out, title)
        mt = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif fmt == "pdf":
        exporters.to_pdf(body, store.frames_dir(sid), out, title)
        mt = "application/pdf"
    else:
        raise HTTPException(400)
    return FileResponse(out, media_type=mt, filename=name)


# ----------------------------------------------------------------------------- chat

def _chat_context(sid, s):
    segs = store.read_json(sid, "transcript.json", {}).get("segments", [])
    text = prompts.transcript_text(segs)
    max_ctx = int(s.get("max_context", 65536))
    if llm.est_tokens(text) > max_ctx - 10000:
        notes = store.read_text(sid, "notes.md")
        if not notes:
            notes = pipeline._condense(s, text, s["assistant_model"], "assistant")
            store.write_text(sid, "notes.md", notes)
        text = "(Condensed notes of a long session)\n" + notes
    return text


@app.get("/api/sessions/{sid}/chat")
def get_chat(sid: str):
    _meta(sid)
    return store.read_json(sid, "chat.json", [])


@app.delete("/api/sessions/{sid}/chat")
def clear_chat(sid: str):
    _meta(sid)
    store.write_json(sid, "chat.json", [])
    return {"ok": True}


@app.post("/api/sessions/{sid}/chat")
def chat(sid: str, body: dict = Body(...)):
    m = _meta(sid)
    s = config.load()
    q = (body.get("question") or "").strip()
    if not q:
        raise HTTPException(400, "Empty question")
    history = store.read_json(sid, "chat.json", [])
    summ = store.read_json(sid, "summary.json", {})
    frames_ = store.read_json(sid, "frames.json", [])
    model = s.get("assistant_model")

    def gen():
        try:
            transcript_text = _chat_context(sid, s)
            system = prompts.CHAT_SYSTEM.format(
                title=m.get("title", ""), summary=summ.get("summary", "(none)"),
                frames=prompts.frames_text(frames_) or "(none)", transcript=transcript_text)
            msgs = [{"role": "system", "content": system}]
            msgs += [{"role": h["role"], "content": h["content"]} for h in history[-12:]]
            msgs.append({"role": "user", "content": q})
            prompt_tokens = sum(llm.est_tokens(x["content"]) for x in msgs)
            answer = []
            for kind, chunk in llm.chat(s, model, msgs, role="assistant",
                                        num_ctx=llm.ctx_for(prompt_tokens, 3000, int(s.get("max_context", 65536))),
                                        max_tokens=3000, temperature=0.2):
                if kind == "content":
                    answer.append(chunk)
                yield json.dumps({"t": kind, "d": chunk}) + "\n"
            full = "".join(answer).strip()
            hist = store.read_json(sid, "chat.json", [])
            hist += [{"role": "user", "content": q, "ts": time.time()},
                     {"role": "assistant", "content": full, "ts": time.time(), "model": model}]
            store.write_json(sid, "chat.json", hist)
            yield json.dumps({"t": "done"}) + "\n"
        except Exception as e:
            yield json.dumps({"t": "error", "d": str(e)}) + "\n"

    return StreamingResponse(gen(), media_type="application/x-ndjson")


# ----------------------------------------------------------------------------- UI

app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})
