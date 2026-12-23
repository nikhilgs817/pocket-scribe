import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import config, main, media, store, webcam


def _sample_webm(path: Path, seconds: int = 2) -> bool:
    """A short WebM (VP8 + Opus) written like the browser's: live, so the header has no length.
    False if this ffmpeg can't make one."""
    r = subprocess.run([media.ffmpeg_exe(), "-hide_banner", "-y",
                        "-f", "lavfi", "-i", f"testsrc=size=160x120:rate=10:duration={seconds}",
                        "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
                        "-c:v", "libvpx", "-c:a", "libopus", "-shortest", "-live", "1", "-f", "webm", str(path)], capture_output=True)
    return r.returncode == 0 and path.is_file()


class WebcamTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        data = self.root / "data"
        for name, value in {"DATA_DIR": data, "SESSIONS_DIR": data / "sessions",
                            "SETTINGS_FILE": data / "settings.json"}.items():
            patcher = patch.object(config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        config.ensure_dirs()
        enqueue = patch.object(main.pipeline, "enqueue")
        self.enqueue = enqueue.start()
        self.addCleanup(enqueue.stop)
        self.client = TestClient(main.app, base_url="http://127.0.0.1")  # no `with`: startup (worker, phone watcher) stays off

    def start(self, **body):
        r = self.client.post("/api/webcam/start", json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def send(self, rid, seq, data):
        return self.client.post(f"/api/webcam/{rid}/chunk", params={"seq": seq}, content=data,
                                headers={"Content-Type": "application/octet-stream"})

    def test_pieces_are_kept_in_order_and_retries_are_ignored(self):
        rid = self.start(title="Cert renewal KT", options={"language": "en", "bogus": 1})
        self.assertEqual(self.send(rid, 0, b"aaa").json(), {"next_seq": 1, "bytes": 3})
        self.assertEqual(self.send(rid, 0, b"aaa").json(), {"next_seq": 1, "bytes": 3})  # retry
        gap = self.send(rid, 2, b"ccc")
        self.assertEqual(gap.status_code, 409)
        self.assertIn("Missing piece 1", gap.json()["detail"])
        self.send(rid, 1, b"bbb")
        raw = config.DATA_DIR / "webcam" / rid / "recording.webm"
        self.assertEqual(raw.read_bytes(), b"aaabbb")
        info = json.loads((raw.parent / "info.json").read_text())
        self.assertEqual(info["options"], {"language": "en"})

    def test_bad_ids_are_refused(self):
        for rid in ("..", "abc", "../sessions"):
            self.assertIn(self.send(rid, 0, b"x").status_code, (404, 405))
        self.assertEqual(self.client.post("/api/webcam/" + "0" * 32 + "/finish").status_code, 404)

    def test_nothing_recorded_is_refused(self):
        rid = self.start()
        r = self.client.post(f"/api/webcam/{rid}/finish")
        self.assertEqual(r.status_code, 400)
        self.enqueue.assert_not_called()

    def test_finish_makes_a_queued_session_with_a_seekable_webm(self):
        sample = self.root / "sample.webm"
        if not _sample_webm(sample):
            self.skipTest("this ffmpeg can't encode VP8/Opus")
        self.assertEqual(media.probe(str(sample))["duration"], 0)  # like MediaRecorder output
        rid = self.start(title="", kind="video")
        blob = sample.read_bytes()
        for i in range(0, len(blob), 4096):
            self.assertEqual(self.send(rid, i // 4096, blob[i:i + 4096]).status_code, 200)
        r = self.client.post(f"/api/webcam/{rid}/finish")
        self.assertEqual(r.status_code, 200, r.text)
        meta = r.json()
        self.assertEqual(r.json()["status"], "waiting")   # the person checks it, then presses Process
        self.enqueue.assert_not_called()
        self.assertEqual(meta["source"], "webcam")
        self.assertTrue(meta["title_auto"])
        self.assertTrue(meta["title"].startswith("Recording"))
        src = Path(meta["video_path"])
        self.assertEqual(src.name, "source.webm")
        self.assertEqual(src.parent.resolve(), store.sdir(meta["id"]).resolve())
        info = media.probe(str(src))
        self.assertGreater(info["duration"], 1.0)
        self.assertTrue(info["has_video"] and info["has_audio"])
        self.assertFalse((config.DATA_DIR / "webcam" / rid).exists())
        self.assertEqual(self.send(rid, 99, b"x").status_code, 404)

    def test_finish_keeps_the_file_when_ffmpeg_cannot_fix_it(self):
        rid = self.start(title="Standup", kind="audio")
        self.send(rid, 0, b"not really webm")
        meta = self.client.post(f"/api/webcam/{rid}/finish").json()
        self.assertEqual(meta["title"], "Standup")
        self.assertFalse(meta["title_auto"])
        self.assertEqual(meta["webcam_kind"], "audio")
        self.assertEqual(Path(meta["video_path"]).read_bytes(), b"not really webm")

    def test_discard_and_leftovers(self):
        live, old, empty = self.start(), self.start(title="Crashed"), self.start()
        self.send(live, 0, b"x")
        self.send(old, 0, b"yy")
        later = time.time() + webcam.STALE_SECONDS + 5
        for rid in (old, empty):
            p = config.DATA_DIR / "webcam" / rid / "info.json"
            info = json.loads(p.read_text())
            info["updated"] = time.time() - webcam.STALE_SECONDS - 5
            p.write_text(json.dumps(info))
        rows = self.client.get("/api/webcam/leftovers").json()
        self.assertEqual([r["id"] for r in rows], [old])
        self.assertEqual(rows[0]["bytes"], 2)
        self.assertFalse((config.DATA_DIR / "webcam" / empty).exists())  # never recorded: cleared
        self.assertEqual(len(webcam.leftovers(now=later)), 2)
        self.assertEqual(self.client.delete(f"/api/webcam/{old}").json(), {"ok": True})
        self.assertEqual(self.client.delete(f"/api/webcam/{old}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
