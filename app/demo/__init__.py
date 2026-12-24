"""Demo mode (python run.py --demo): made-up recordings in a folder of their own, and answers prepared in advance.

Nothing here is real, nothing is sent anywhere, and no AI or microphone is needed.
"""
import json
import os
import random
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
STEPS = (("audio", .04, 1.5), ("transcript", .66, 7), ("frames", .12, 2), ("captions", .10, 2), ("summary", .08, 2.5))


def _data() -> list[dict]:
    return json.loads((HERE / "demo.json").read_text(encoding="utf-8"))


def _find(meta: dict) -> dict:
    rows = {d["id"]: d for d in _data()}
    return rows.get(meta.get("demo"), rows["pat"])


def _movie(d: dict, dest: Path):
    """The pictures, each shown until the next one, with a quiet made-up sound track."""
    from .. import media
    cues = sorted(d["frames"], key=lambda f: f["t"])
    args = ["-hide_banner", "-loglevel", "error", "-y"]
    if d["audio"]:
        args += ["-f", "lavfi", "-i", f"anullsrc=r=16000:cl=mono:d={d['length']}", "-c:a", "aac", "-b:a", "8k", str(dest)]
    else:
        plan = dest.with_suffix(".txt")
        rows = []
        for i, f in enumerate(cues):
            end = cues[i + 1]["t"] if i + 1 < len(cues) else d["length"]
            rows += [f"file '{(HERE / (f['picture'] + '.jpg')).as_posix()}'", f"duration {end - (f['t'] if i else 0)}"]
        plan.write_text("\n".join(rows + [rows[-2]]), encoding="utf-8")
        args += ["-f", "concat", "-safe", "0", "-i", str(plan), "-f", "lavfi", "-i", f"anullsrc=r=16000:cl=mono:d={d['length']}",
                 "-vf", "fps=1/2,scale=1280:720,format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-g", "2",
                 "-c:a", "aac", "-b:a", "8k", "-t", str(d["length"]), "-movflags", "+faststart", str(dest)]
    subprocess.run([media.ffmpeg_exe(), *args], check=True, creationflags=media._NO_WINDOW)
    dest.with_suffix(".txt").unlink(missing_ok=True)


def _peaks(d: dict) -> list[int]:
    rnd, level, out = random.Random(d["id"]), .5, []
    for i in range(150):
        level = min(1, max(.2, level + (rnd.random() - .5) * .5))
        out.append(round((.18 + .82 * level * (.45 + .55 * rnd.random())) * (25 if i % 23 == 22 else 100)))
    return out


def _fill(sid: str, d: dict, *parts: str):
    from .. import outputs, store
    if "transcript" in parts:
        store.write_json(sid, "transcript.json", {"partial": False, "language": "en", "segments": d["segments"]})
    if "frames" in parts:
        for f in d["frames"]:
            shutil.copy(HERE / (f["picture"] + ".jpg"), store.frames_dir(sid) / (f["id"] + ".jpg"))
        store.write_json(sid, "frames.json", [{k: v for k, v in f.items() if k != "picture"} for f in d["frames"]])
    if "summary" in parts:
        store.write_json(sid, "summary.json", d["summary"])
    if "document" in parts:
        store.write_text(sid, "runbook.md", d["document"])
        store.update(sid, runbook={"state": "done", "updated": time.time()})
    if "invite" in parts and d["invite"]:
        store.write_json(sid, "invite.json", {**d["invite"], "day": outputs.next_day()})
        store.update(sid, invite={"state": "done", "updated": time.time()})


def seed():
    """Fill an empty demo folder: one recording for every state the page can show."""
    from .. import backup, config, hub, store
    if store.list_all():
        return
    config.save({"llm_provider": "ollama", "writer_model": "demo", "assistant_model": "demo", "vision_model": "demo"})
    (config.DATA_DIR / "drive").mkdir(parents=True, exist_ok=True)
    config.save({"phone_recordings_folder": str(config.DATA_DIR / "drive")})
    def movie(d):
        m = store.create(d["title"], "", {}, copied=True,
                         phone_recording_id="demo-" + d["id"] if d["from"] == "phone" else None)
        sid, video = m["id"], store.sdir(m["id"]) / ("source.m4a" if d["audio"] else "source.mp4")
        _movie(d, video)
        return d, sid, video

    with ThreadPoolExecutor(4) as pool:
        made = list(pool.map(movie, _data()))
    for d, sid, video in made:
        store.update(sid, created=time.time() - d["days"] * 86400, video_path=str(video), duration=d["length"],
                     has_video=not d["audio"], demo=d["id"], title_auto=False, bundle_goal=d["goal"], peaks=_peaks(d))
        if d["id"] == "fw":
            store.update(sid, status="waiting", why="Starting by itself was off when it arrived")
        elif d["id"] == "bak":
            _fill(sid, d, "transcript", "frames")
            store.update(sid, status="error", error="The AI on this PC stopped answering", progress=.92, stages={
                **{k: "done" for k, *_ in STEPS}, "summary": "error"})
        else:
            _fill(sid, d, "transcript", "frames", "summary", "document", "invite")
            store.update(sid, status="ready", progress=1.0, stages={k: "done" for k, *_ in STEPS}, seen=d["id"] != "pat")
    for d, sid, _ in made[:3]:                     # something for the clean-up of leftovers to show
        (store.sdir(sid) / "exports").mkdir()
        for name, mb in (("audio.wav", 12 + d["length"] // 100), (f"exports/{d['id']}_runbook.docx", 2)):
            with open(store.sdir(sid) / name, "wb") as f:
                f.truncate(mb * 1_000_000)
            os.utime(store.sdir(sid) / name, (time.time() - 9 * 86400,) * 2)
    backup.make()
    for job, hours, text in (("pick", 26, "Backup restore drill arrived"), ("doc", 33, "Jenkins build agent rebuild, 2 sections"),
                             ("backup", 30, "45.1 MB, checked"), ("backup", 6, "46.0 MB, checked"),
                             ("pick", 4, "TLS certificate renewal KT arrived"), ("doc", 3.9, "TLS certificate renewal KT, 6 sections"),
                             ("invite", 3.8, "TLS certificate renewal KT"), ("drive", 3.8, "TLS certificate renewal KT"),
                             ("test", 150, "Every file opened, 9 recordings"), ("log", 30, "Still small"), ("log", 6, "Still small"),
                             ("trash", 34, "Nothing older than 30 days"), ("send", 28, "Jenkins build agent rebuild"),
                             ("carry", 80, "1 carried on after a restart"), ("restart", 80, "Restarting")):
        hub.note(job, text)
        with hub._lock:
            data = hub._state()
            data["history"][job][0]["at"] = data["ok"][job] = time.time() - hours * 3600
            data["last"] = dict.fromkeys(hub.DAILY, time.strftime("%Y-%m-%d"))      # they already ran
            store._write(hub._file(), data)


def process(sid: str, cancelled):
    """What pipeline.process does, played from the prepared results."""
    from .. import config, store
    d, base, s = _find(store.get(sid)), 0.0, config.load()
    store.update(sid, status="running", error=None)
    for stage, weight, seconds in STEPS:
        if store.get(sid)["stages"][stage] == "done":
            base += weight
            continue
        store.update(sid, stage=stage, stages={stage: "running"}, message=store.STAGE_LABELS[stage])
        for i in range(n := int(seconds * 4)):
            if cancelled():
                raise InterruptedError()
            if stage == "transcript":
                rows = d["segments"][:max(1, len(d["segments"]) * (i + 1) // n)]
                store.write_json(sid, "transcript.json", {"partial": True, "segments": rows})
            store.update(sid, progress=round(base + weight * i / n, 4))
            time.sleep(.25)
        _fill(sid, d, stage)
        base += weight
        store.update(sid, stages={stage: "done"}, progress=base)
    if s["auto_kt_doc"]:
        store.update(sid, status="ready", outputs="queued", runbook={"state": "running", "chars": 0})
        for i in range(12):
            if cancelled():
                break
            store.update(sid, runbook={"chars": i * 700})
            time.sleep(.25)
        _fill(sid, d, "document", "invite")
    store.update(sid, status="ready", stage=None, progress=1.0, message="Ready", seen=False, outputs=None)


def chat(messages: list[dict]):
    """Prepared answers, sent word by word like a real one."""
    question = messages[-1]["content"].strip()
    text = next((a for d in _data() for q, a in d["answers"] if q == question and d["title"] in messages[0]["content"]), "") or \
        "This is the demo, so only the suggested questions have answers. With an AI chosen in Settings, it answers from the recording."
    time.sleep(.6)
    for word in text.split(" "):
        yield "content", word + " "
        time.sleep(.02)
