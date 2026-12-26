import hashlib
import io
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import backup, ccmcp, config, hub, llm, main, pipeline, secret_store, store, updater


@pytest.fixture
def app(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "SESSIONS_DIR", data / "sessions")
    monkeypatch.setattr(config, "SETTINGS_FILE", data / "settings.json")
    config.ensure_dirs()
    hub.build()
    hub._space["at"] = 0
    hub._looked.clear()
    queued = []
    monkeypatch.setattr(pipeline, "enqueue", lambda kind, sid, **kw: queued.append((kind, sid)))
    client = TestClient(main.app, base_url="http://127.0.0.1")
    client.queued = queued
    return client


def recording(title="Cert renewal", said="We renew the certs with certbot.", age_days=0, **extra):
    m = store.create(title, "", {}, copied=True)
    video = store.sdir(m["id"]) / "source.mp4"
    video.write_bytes(b"v" * 1000)
    store.write_json(m["id"], "transcript.json", {"segments": [{"id": 0, "start": 7, "end": 9, "text": said}]})
    return store.update(m["id"], **{"status": "ready", "video_path": str(video), "created": time.time() - age_days * 86400, **extra})


def run(app, job, **body):
    r = app.post(f"/api/hub/{job}/run", json=body)
    assert r.status_code == 200, r.text
    for _ in range(100):
        state = app.get(f"/api/hub/runs/{r.json()['run']}").json()
        if state["state"] != "running":
            return state
        time.sleep(.02)
    raise AssertionError("still running")


def test_delete_goes_to_the_trash_and_back(app):
    sid = recording()["id"]
    assert app.delete(f"/api/sessions/{sid}").status_code == 200
    assert app.get("/api/sessions").json() == []
    assert [m["id"] for m in app.get("/api/hub").json()["trash"]] == [sid]
    app.post(f"/api/trash/{sid}/restore")
    back = app.get(f"/api/sessions/{sid}").json()
    assert Path(back["video_path"]).is_file() and "trashed" not in back


def test_trash_job_keeps_what_is_younger_than_30_days(app):
    old, new = recording("Old"), recording("New")
    store.trash(old["id"]), store.trash(new["id"])
    p = store.trash_dir() / old["id"] / "meta.json"
    p.write_text(json.dumps({**json.loads(p.read_text()), "trashed": time.time() - 31 * 86400}))
    assert run(app, "trash")["result"] == "Deleted 1"
    assert [m["title"] for m in store.trashed()] == ["New"]


def test_a_deleted_phone_recording_is_not_fetched_again(app):
    m = recording(phone_recording_id="abc")
    store.trash(m["id"])
    assert store.removed_phone_ids() == {"abc"}
    app.delete("/api/trash")
    assert store.trashed() == [] and store.removed_phone_ids() == {"abc"}


def test_search_finds_words_titles_and_screenshots(app):
    a, b = recording(), recording("Storage quote", "Six weeks after the order.")
    store.write_json(b["id"], "frames.json", [{"id": "F0001", "t": 3, "caption": "Price table"}])
    assert app.get("/api/search", params={"q": "CERTBOT"}).json() == {
        a["id"]: {"t": 7, "text": "We renew the certs with certbot."}}
    assert app.get("/api/search", params={"q": "storage"}).json() == {b["id"]: {}}
    assert app.get("/api/search", params={"q": "price table"}).json()[b["id"]]["t"] == 3


def test_videos_need_the_persons_ok_then_wait_a_week(app):
    old, new, kept = recording("Old", age_days=100), recording("New"), recording("Kept", age_days=100, keep_video=True)
    mine = store.create("Mine", str(Path(old["video_path"]).parent.parent.parent / "mine.mp4"), {}, copied=False)
    Path(mine["video_path"]).write_bytes(b"x")
    store.update(mine["id"], status="ready", created=0)
    with pytest.raises(ccmcp.ToolError):
        hub.set_schedule("videos", True)
    assert run(app, "videos")["state"] == "failed"
    assert app.put("/api/hub/videos", json={"on": True, "days": 90}).json()["videos"] == {"days": 90, "on": True}
    assert "1 will go" in run(app, "videos")["result"]
    assert Path(old["video_path"]).is_file()
    assert run(app, "videos")["result"] == "Nothing is that old yet"
    store.update(old["id"], video_goes=time.time() - 1)
    assert "Deleted 1" in run(app, "videos")["result"]
    assert not Path(old["video_path"]).exists() and store.read_json(old["id"], "transcript.json", {})
    for m in (new, kept, mine):
        assert Path(m["video_path"]).is_file()


def test_a_favourite_keeps_its_video(app):
    m = recording(age_days=100)
    app.put("/api/hub/videos", json={"on": True, "days": 90})
    run(app, "videos")
    assert store.get(m["id"])["video_goes"]
    assert app.patch(f"/api/sessions/{m['id']}", json={"loved": True}).json()["loved"] is True
    assert store.get(m["id"])["video_goes"] is None
    assert run(app, "videos")["result"] == "Nothing is that old yet"
    assert app.get("/api/hub/videos/review?days=90").json()["groups"][0]["count"] == 0
    assert app.patch(f"/api/sessions/{m['id']}", json={"loved": False}).json()["loved"] is False


def test_turning_the_video_rule_off_keeps_marked_videos(app):
    m = recording(age_days=100)
    app.put("/api/hub/videos", json={"on": True, "days": 90})
    run(app, "videos")
    app.put("/api/hub/videos", json={"on": False})
    assert store.get(m["id"])["video_goes"] is None


def test_backup_and_restore(app):
    m, trashed = recording(), recording("Binned")
    secret_store.set_key("anthropic", "sk-ant-secret")
    store.write_text(m["id"], "runbook.md", "# Good\n")
    assert "checked" in run(app, "backup")["result"]
    [b] = backup.items()
    with zipfile.ZipFile(backup.folder() / b["name"]) as z:
        assert not [n for n in z.namelist() if n.endswith(".mp4")]
        assert b"sk-ant-secret" not in b"".join(z.read(n) for n in z.namelist())
    store.write_text(m["id"], "runbook.md", "# Broken\n")
    store.trash(trashed["id"])
    later = recording("Later")
    assert run(app, "restore", args={"backup": b["name"]})["state"] == "ok"
    assert store.read_text(m["id"], "runbook.md") == "# Good\n"
    assert store.get(later["id"]) and not store.get(trashed["id"])
    assert len(backup.items()) == 2              # today's was copied first
    assert run(app, "restore", args={"backup": "../../x.zip"})["state"] == "failed"


def test_a_file_in_use_is_tried_again(monkeypatch):
    monkeypatch.setattr(config.time, "sleep", lambda s: None)
    tries = iter([PermissionError(), PermissionError(), None])

    def act():
        if e := next(tries):
            raise e
        return "done"
    assert config.patient(act) == "done"


def test_reset_keeps_the_ai_and_backs_up(app):
    config.save({"llm_provider": "gemini", "auto_invite": False})
    run(app, "reset")
    assert config.load()["llm_provider"] == "gemini" and config.load()["auto_invite"] is True
    assert len(backup.items()) == 1


def test_clock_runs_each_job_once_a_day(app, monkeypatch):
    config.save({"schedule": {**config.load()["schedule"], "update": {"enabled": False, "time": "03:00", "day": 6}}})
    at = lambda hm: time.strptime("2027-03-10 " + hm, "%Y-%m-%d %H:%M")
    assert hub.tick(at("01:30")) == []
    assert hub.tick(at("02:01")) == ["backup"]
    monkeypatch.setattr(backup, "items", lambda: [])        # no copy to test yet
    assert hub.tick(at("02:02")) == []
    assert hub.tick(at("23:00")) == ["trash", "log"]


def test_a_missed_time_is_caught_up_once_whatever_day_it_is():
    on = lambda day: time.strptime(f"2027-03-{day} 09:00", "%Y-%m-%d %H:%M")
    sunday = {"enabled": True, "time": "03:00", "day": 6}
    assert not hub._due(sunday, "2027-03-09", on(10))
    assert hub._due(sunday, "2027-03-09", on(14)) and hub._due(sunday, "2027-03-09", on(16))
    assert not hub._due(sunday, "2027-03-16", on(17))
    first = {"enabled": True, "time": "02:30", "monthly": True}
    assert hub._due(first, "2027-02-01", on(10)) and not hub._due(first, "2027-03-01", on(31))
    assert not hub._due({**first, "enabled": False}, "", on(10))


def test_last_good_run_next_run_and_missed(app):
    hub.note("backup", "9 KB, checked")
    good = hub._state()["ok"]["backup"]
    hub.note("backup", "Disk full", ok=False)
    hub._mark("backup", time.strftime("%Y-%m-%d", time.localtime(time.time() - 3 * 86400)))
    job = {j["id"]: j for j in hub.server.cc_jobs()["jobs"]}["backup"]
    assert job["last_ok"] == hub._iso(good) and [r["ok"] for r in job["recent"]] == [False, True]
    assert job["missed"] is True and datetime.fromisoformat(job["next_run"]).timestamp() > time.time()
    hub.set_schedule("backup", False)
    job = {j["id"]: j for j in hub.server.cc_jobs()["jobs"]}["backup"]
    assert job["missed"] is False and job["next_run"] is None


def test_a_job_that_looks_all_the_time_says_when_it_stops_working(app, monkeypatch):
    config.save({"auto_process_since": "2027-01-01T00:00:00Z", "phone_recordings_folder": str(config.DATA_DIR / "away")})
    for _ in range(3):
        main.auto_import_once()
    assert [r["text"] for r in hub.view()["jobs"]["pick"]["history"]] == ["The Google Drive folder wasn't found."]
    (config.DATA_DIR / "away").mkdir()
    main.auto_import_once()
    v = hub.view()["jobs"]["pick"]
    assert v["history"][0]["text"] == "Works again" and v["ok"] and not v["missed"]
    monkeypatch.setattr(hub, "_began", 0)
    monkeypatch.setitem(hub._looked, "pick", time.time() - 7200)
    store._write(hub._file(), {})
    assert hub.health("pick")["missed"] is True


def test_leftovers_need_a_look_first_and_only_take_what_can_be_made_again(app, monkeypatch):
    monkeypatch.setattr(main.media, "peaks", lambda p: [1, 2])
    old, new, gone, busy = recording("Old"), recording("New"), recording("No video"), recording("Busy", status="running")
    Path(gone["video_path"]).unlink()
    files = {m["title"]: store.sdir(m["id"]) / "audio.wav" for m in (old, new, gone, busy)}
    (store.sdir(old["id"]) / "exports").mkdir()
    files["export"] = store.sdir(old["id"]) / "exports" / "Old.docx"
    files["partial"] = config.DATA_DIR / "phone-x.partial"
    for name, p in files.items():
        p.write_bytes(b"s" * 100)
        if name != "New":
            os.utime(p, (0, 0))
    seen = app.get("/api/hub/leftovers/review").json()["groups"]
    assert [g["count"] for g in seen] == [1, 1, 1] and seen[0]["examples"] == ["Old"]
    assert run(app, "leftovers")["state"] == "failed" and all(p.exists() for p in files.values())
    with pytest.raises(ccmcp.ToolError):
        hub.set_schedule("leftovers", True)
    assert app.put("/api/hub/leftovers", json={"on": True}).json()["jobs"]["leftovers"]["reviewed"] is True
    assert "Deleted 3" in run(app, "leftovers")["result"]
    assert {n for n, p in files.items() if p.exists()} == {"New", "No video", "Busy"}
    assert store.get(old["id"])["peaks"] == [1, 2] and Path(old["video_path"]).is_file()


def test_command_center_knows_what_waits_for_the_person(app):
    jobs = lambda: {j["id"]: j for j in hub.server.cc_jobs()["jobs"]}
    assert {k for k, j in jobs().items() if j["by_hand"]} == set(hub.BY_HAND)
    assert {k for k, j in jobs().items() if j["needs_ok"]} == {"videos", "leftovers"}
    app.put("/api/hub/leftovers", json={"on": True})
    assert jobs()["leftovers"]["needs_ok"] is False and jobs()["send"]["due"] is None
    drafted = time.time() - 3600
    m = recording(invite={"state": "done", "updated": drafted})
    store.write_json(m["id"], "invite.json", {"subject": "Follow-up"})
    assert jobs()["send"]["due"] == hub._iso(drafted)


def test_video_review_shows_what_the_age_would_take(app):
    recording("Old", age_days=100), recording("New")
    assert app.get("/api/hub/videos/review?days=90").json()["groups"][0]["examples"] == ["Old"]
    assert app.get("/api/hub/videos/review?days=120").json()["groups"][0]["count"] == 0
    assert app.get("/api/hub/backup/review").status_code == 404


def test_the_invite_waits_until_the_person_takes_it(app, monkeypatch):
    opened = []
    monkeypatch.setattr(hub.webbrowser, "open", lambda url: opened.append(url) or True)
    m = recording(invite={"state": "done", "updated": time.time()})
    store.write_json(m["id"], "invite.json", {"subject": "Follow-up", "body": "Hi", "day": "2027-03-10", "time": "10:00",
                                              "duration_minutes": 30, "attendees": []})
    assert [x["id"] for x in hub.view()["to_send"]] == [m["id"]]
    assert run(app, "send")["result"] == "Opened for you to send" and opened[0].endswith("#invite=" + m["id"])
    assert hub.health("send")["ok"] is None                 # opening it isn't sending it
    assert app.get(f"/api/sessions/{m['id']}/export/invite.ics").status_code == 200
    assert hub.view()["to_send"] == [] and hub.health("send")["ok"]


def test_cut_off_recordings_can_be_carried_on_by_hand(app):
    config.save({"auto_carry": False})
    m, other = recording(status="running"), recording("Broken", status="error", message="Failed")
    hub.carry_on_after_start()
    assert app.queued == [] and store.get(m["id"])["message"] == "Interrupted"
    assert run(app, "carry")["result"] == "1 carried on"
    assert app.queued == [("process", m["id"])] and store.get(other["id"])["status"] == "error"


def test_no_update_while_a_recording_is_being_made(app):
    (config.DATA_DIR / "webcam" / "a").mkdir(parents=True)
    (config.DATA_DIR / "webcam" / "a" / "info.json").write_text("{}")
    assert run(app, "update")["state"] == "failed"


def test_change_a_time_and_a_switch(app):
    v = app.put("/api/hub/backup", json={"time": "04:15"}).json()
    assert v["jobs"]["backup"]["time"] == "04:15"
    assert app.put("/api/hub/backup", json={"time": "4pm"}).status_code == 409
    assert app.put("/api/hub/doc", json={"on": False}).json()["jobs"]["doc"]["on"] is False
    assert config.load()["auto_kt_doc"] is False
    assert app.put("/api/hub/reset", json={"on": True}).status_code == 404


def test_missing_documents_are_caught_up(app):
    config.save({"llm_provider": "ollama"})
    a, b = recording("A"), recording("B")
    store.write_text(b["id"], "runbook.md", "# done")
    assert run(app, "doc")["result"] == "Started 1"
    assert app.queued == [("runbook", a["id"])]


def test_command_center_sees_the_jobs(app):
    jobs = {j["id"]: j for j in hub.server.cc_jobs()["jobs"]}
    assert set(jobs) == set(hub.JOBS)
    assert jobs["backup"]["daily"]["time"] == "02:00" and jobs["backup"]["schedule_editable"]
    with pytest.raises(ccmcp.ToolError):
        hub.server.cc_job_run("reset")
    r = app.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code in (401, 403, 503)


def test_other_websites_are_refused(app):
    assert app.get("/api/sessions", headers={"origin": "https://evil.example"}).status_code == 403
    assert app.get("/api/sessions", headers={"host": "evil.example:8766"}).status_code == 403
    assert app.get("/api/sessions", headers={"origin": "http://127.0.0.1"}).status_code == 200


def test_interrupted_work_goes_on_but_not_forever(app):
    m = recording()
    for _ in range(2):
        store.update(m["id"], status="running")
        assert store.recover_interrupted() == [m["id"]]
    store.update(m["id"], status="running")
    assert store.recover_interrupted() == [] and store.get(m["id"])["status"] == "error"


def test_no_ai_makes_the_transcript_and_stops_there(app, monkeypatch):
    m = recording()
    store.update(m["id"], stages={s: "done" for s in ("audio", "transcript", "frames")}, status="queued")
    pipeline.process(m["id"])
    done = store.get(m["id"])
    assert done["status"] == "ready" and done["stages"]["summary"] == "skipped" and not done.get("warnings")
    pipeline.outputs(m["id"])
    assert store.read_text(m["id"], "runbook.md") == "" and not store.busy(store.get(m["id"]))


def test_ai_failure_stops_at_the_summary(app, monkeypatch):
    config.save({"llm_provider": "ollama", "assistant_model": "x", "describe_frames": False})
    monkeypatch.setattr(llm, "chat_text", lambda *a, **k: (_ for _ in ()).throw(llm.LLMError("no answer")))
    m = recording()
    store.update(m["id"], stages={s: "done" for s in ("audio", "transcript", "frames")}, status="queued")
    pipeline.process(m["id"])
    done = store.get(m["id"])
    assert (done["status"], done["error"], done["stages"]["summary"]) == ("error", "no answer", "error")


@pytest.mark.parametrize("provider,again", [("ollama", True), ("anthropic", False)])
def test_carries_on_when_the_ai_is_back(app, monkeypatch, provider, again):
    config.save({"llm_provider": provider})
    m = recording(status="error", ai_away=True)
    ready = recording("Second", status="ready", ai_away=True, runbook={"state": "error"})
    away = lambda s: (_ for _ in ()).throw(llm.Unreachable("off"))
    monkeypatch.setattr(llm, "list_models", away)
    assert hub.retry_ai() == 0 and app.queued == []
    monkeypatch.setattr(llm, "list_models", lambda s: [])
    hub.retry_ai()
    assert sorted(app.queued) == (sorted([("process", m["id"]), ("runbook", ready["id"])]) if again else [])
    app.queued.clear()
    assert hub.retry_ai() == 0          # nothing is waiting any more
    for _ in range(5):                  # an AI that keeps falling over isn't tried for ever
        store.update(m["id"], status="error", ai_away=True)
        hub.retry_ai()
    assert len(app.queued) == (hub.RETRIES - 1 if again else 0)


def test_an_unreachable_ai_is_told_apart(app, monkeypatch):
    monkeypatch.setattr(pipeline.media, "probe", lambda p: (_ for _ in ()).throw(llm.Unreachable("off")))
    m = recording(status="queued")
    pipeline.process(m["id"])
    assert store.get(m["id"])["ai_away"] is True


def test_backup_is_really_restored(app):
    recording()
    assert run(app, "test")["state"] == "failed"            # nothing to test yet
    run(app, "backup")
    assert run(app, "test")["result"] == "Every file opened, 1 recording"


def test_log_keeps_its_end(app):
    log = config.DATA_DIR / "server.log"
    log.write_bytes(b"old line\n" * 300_000 + b"last line\n")
    assert hub.trim_log() > 2_000_000 and hub.trim_log() == 0
    assert log.stat().st_size < 200_001 and log.read_bytes().startswith(b"old") and log.read_bytes().endswith(b"last line\n")


def test_old_keys_move_to_the_credential_store(app, keys):
    import base64
    config.SETTINGS_FILE.write_text(json.dumps({"ollama_url": "http://x", "anthropic_key_enc":
                                                "b64:" + base64.b64encode(b"sk-old").decode()}))
    assert config.load()["llm_provider"] == "ollama"       # what an older install was using
    config.migrate()
    assert secret_store.get_key("anthropic") == "sk-old"
    assert "key_enc" not in config.SETTINGS_FILE.read_text()
    assert config.load()["llm_provider"] == "ollama"


def test_model_choice_for_company_keys(app):
    names = [{"name": n, "capabilities": []} for n in
             ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6-luna", "gpt-5-mini", "gpt-6.2-sol-2026-08-01")]
    assert llm.auto_assign({"llm_provider": "chatgpt"}, names) == {
        "writer_model": "gpt-6.2-sol", "assistant_model": "gpt-6-luna", "vision_model": "gpt-6-luna"}
    names = [{"name": n, "capabilities": []} for n in ("gemini-3.8-flash", "gemini-3-pro-preview", "gemini-2.5-pro")]
    assert llm.auto_assign({"llm_provider": "gemini"}, names)["assistant_model"] == "gemini-3.8-flash"
    with pytest.raises(llm.LLMError, match="API key"):
        llm.list_models({"llm_provider": "chatgpt"})
    with pytest.raises(llm.LLMError, match="Command Center"):
        llm.list_models({"llm_provider": "bridge"})


# ----------------------------------------------------------------------------- the updater, for real

FAKE_APP = '''import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import __version__
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(json.dumps({"version": __version__}).encode())
    def log_message(self, *a): pass
open("data/pid", "w").write(str(os.getpid()))
HTTPServer(("127.0.0.1", int(os.environ["KTSCRIBE_PORT"])), H).serve_forever()
'''


def _tree(root: Path, version: str, broken=False):
    (root / "app").mkdir(parents=True)
    (root / "app" / "__init__.py").write_text(f'__version__ = "{version}"\n' + ("raise SystemExit(1)\n" if broken else ""))
    (root / "run.py").write_text(FAKE_APP)
    (root / "requirements.txt").write_text("")


@pytest.mark.parametrize("broken", [False, True])
def test_update_swaps_the_files_and_goes_back_when_it_fails(tmp_path, monkeypatch, broken):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        monkeypatch.setenv("KTSCRIBE_PORT", str(s.getsockname()[1]))
    root, work = tmp_path / "root", tmp_path / "root" / "data" / "update"
    _tree(root, "1.0.0")
    _tree(work / "new", "2.0.0", broken)
    (root / "data" / "keep.txt").write_text("mine")
    answers = updater._answers
    monkeypatch.setattr(updater, "_answers", lambda t: answers(min(t, 4)))
    try:
        assert updater.swap(root, work, "2.0.0") is not broken
        assert updater._answers(4) == ("1.0.0" if broken else "2.0.0")
        assert (root / "data" / "keep.txt").read_text() == "mine"
    finally:
        os.kill(int((root / "data" / "pid").read_text()), 9)


def test_update_check_and_checksum(app, monkeypatch, tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("top/run.py", ""), z.writestr("top/app/__init__.py", "")
    good = hashlib.sha256(buf.getvalue()).hexdigest()
    files = {"rel": json.dumps({"tag_name": "v99.0.0", "assets": [
        {"name": n, "browser_download_url": n} for n in ("pocket-scribe-desktop-99.0.0.zip", "SHA256SUMS.txt")]}).encode(),
        "pocket-scribe-desktop-99.0.0.zip": buf.getvalue(), "SHA256SUMS.txt": b"0" * 64 + b"  pocket-scribe-desktop-99.0.0.zip\n"}
    monkeypatch.setattr(updater, "RELEASES", "rel")
    monkeypatch.setattr(updater, "_get", lambda url, limit=0: files[url])
    monkeypatch.setattr(config, "ROOT", tmp_path)
    found = updater.check()
    assert found["version"] == "99.0.0"
    with pytest.raises(RuntimeError, match="checksum"):
        updater.install(found)
    updater.unpack(buf.getvalue(), tmp_path / "u")
    assert (tmp_path / "u" / "run.py").is_file() and good
    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("../evil.py", "")
    with pytest.raises(RuntimeError, match="unsafe"):
        updater.unpack(bad.getvalue(), tmp_path / "v")


def test_start_with_windows_is_a_job_with_a_switch(app, windows_startup):
    def row():
        return app.get("/api/hub").json()["jobs"]["start"]
    assert row()["on"] is False
    assert run(app, "start")["state"] == "failed"
    assert app.put("/api/hub/start", json={"on": True}).status_code == 200
    assert row()["on"] is True
    assert windows_startup.value.startswith("conhost.exe --headless ") and windows_startup.value.endswith("--at-signin")
    assert run(app, "start")["state"] == "ok"
    assert app.put("/api/hub/start", json={"on": False}).status_code == 200
    assert windows_startup.value is None


def test_start_with_windows_is_absent_elsewhere(app, monkeypatch):
    monkeypatch.setattr(hub.startup, "supported", lambda: False)
    assert "start" not in app.get("/api/hub").json()["jobs"]
    assert app.put("/api/hub/start", json={"on": True}).status_code == 404
