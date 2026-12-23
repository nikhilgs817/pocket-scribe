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
    assert hub.tick(at("02:02")) == []
    assert hub.tick(at("23:00")) == ["trash"]
    sunday = {"enabled": True, "time": "03:00", "day": 6}
    assert not hub._due(sunday, "", at("04:00"))
    assert hub._due(sunday, "", time.strptime("2027-03-14 04:00", "%Y-%m-%d %H:%M"))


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


def test_backup_is_test_restored_once_a_month(app):
    recording()
    assert "Test restore worked, 1 recordings" in hub._backup({}, None)
    assert "Test restore" not in hub._backup({}, None)


def test_log_keeps_its_end(app):
    log = config.DATA_DIR / "server.log"
    log.write_bytes(b"old line\n" * 300_000 + b"last line\n")
    hub.trim_log()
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
