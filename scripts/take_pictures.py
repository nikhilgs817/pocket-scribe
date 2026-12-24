"""Retake every picture and GIF in docs/images from the made-up demo recordings.

    pip install playwright pillow && playwright install chromium
    python scripts/take_pictures.py            (needs ffmpeg for the GIFs, which requirements.txt brings)

It starts its own copy of the app in demo mode on port 8791, so your own recordings are never opened.
Set CHROMIUM to use a browser that is already installed.
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"
PORT = 8791
URL = f"http://127.0.0.1:{PORT}/"
sys.path.insert(0, str(ROOT))


def ffmpeg():
    from app import media
    return shutil.which("ffmpeg") or media.ffmpeg_exe()


def save(page, name):
    page.wait_for_timeout(700)
    Image.open(io.BytesIO(page.screenshot())).convert("RGB").save(OUT / f"{name}.webp", quality=84, method=6)
    print(name)


def row(page, title):
    """Open a recording from the sidebar by the start of its title."""
    page.click("#r-" + page.evaluate("t => PS.S.L.find(s => s.title.startsWith(t)).id", title))
    page.wait_for_timeout(500)


def film(page, name, act, seconds, fps=8, speed=1, until=""):
    """A GIF of `act`, a list of (second, function) steps. With `until` it ends two seconds after that turns true."""
    act, shots, start = list(act), [], time.time()
    with tempfile.TemporaryDirectory() as tmp:
        while (now := time.time() - start) < seconds:
            while act and act[0][0] <= now:
                act.pop(0)[1]()
            file = Path(tmp) / f"{len(shots):04}.jpg"
            page.screenshot(path=file, type="jpeg", quality=92)
            shots.append((file, time.time() - start))
            if until and not act and page.evaluate(until):
                seconds, until = min(seconds, time.time() - start + 2), ""
            time.sleep(max(0, len(shots) / fps - (time.time() - start)))
        lines = []
        for i, (file, at) in enumerate(shots):
            following = shots[i + 1][1] if i + 1 < len(shots) else at + 1.5
            lines.append(f"file '{file.as_posix()}'\nduration {(following - at) / speed:.3f}")
        (Path(tmp) / "list.txt").write_text("\n".join(lines), "utf-8")
        subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt", "-vf",
                        f"fps={fps},scale=1000:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=200:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle",
                        str(OUT / f"{name}.gif")], check=True)
    print(name + ".gif")


def stills(new, theme):
    page = new(theme, 1440)
    row(page, "TLS")
    save(page, f"document-{theme}")
    page.click("#n-hub")
    save(page, f"hub-{theme}")
    if theme == "dark":
        return
    page.click("#n-rec")
    for tab, name in (("sum", "summary"), ("txt", "transcript"), ("shots", "screenshots"), ("inv", "invite"), ("cla", "claude")):
        page.click("#t-" + tab)
        save(page, name)
    page.click("#t-doc")
    page.click("#exp")
    save(page, "export")
    page.keyboard.press("Escape")
    page.click("#askb")
    page.click(".sug1 >> nth=0")
    page.wait_for_function("PS.S.asking === null")
    save(page, "ask")
    page.click("#askx")
    page.click("#fnd")
    page.keyboard.type("8443", delay=30)
    save(page, "search")
    page.click("#fnd")
    row(page, "Firewall")
    save(page, "waiting")
    row(page, "Backup")
    save(page, "stopped")
    page.click("#addb")
    save(page, "add")
    page.click("#n-hub")
    page.click("#h-backup")
    page.evaluate("document.getElementById('h-backup').closest('.job').scrollIntoView({block: 'center'})")
    save(page, "hub-history")
    page.click("#look-leftovers")
    page.wait_for_selector("#rul")
    page.evaluate("document.getElementById('look-leftovers').closest('.job').scrollIntoView({block: 'center'})")
    save(page, "hub-review")
    page.click("#n-set")
    for choice in ("none", "local", "key", "bridge"):
        page.click("#ai-" + choice)
        save(page, "settings-ai-" + choice)
    for part in ("made", "speech", "phone", "look"):
        page.click("#se-" + part)
        if part == "phone":            # the demo's own folder has a random name
            page.evaluate(r"document.getElementById('fol').value = 'G:\\My Drive\\Pocket Scribe'")
        save(page, "settings-" + part)
    small = new("light", 390)
    small.evaluate("PS.S.list = false; PS.draw()")
    save(small, "small-window")
    empty = new("light", 1440, lambda page: page.route("**/api/sessions", lambda r: r.fulfill(json=[])))
    save(empty, "first-start")


def gifs(new):
    page = new("light", 1200)
    row(page, "TLS")
    page.click("#askb")
    if page.locator("#askc").count():
        page.click("#askc")
    page.click("#askx")
    film(page, "listen-and-ask", [
        (0.6, lambda: page.click("#play")), (2.6, lambda: page.click("#t-txt")), (4.4, lambda: page.click("#play")),
        (4.8, lambda: page.click("#askb")), (5.6, lambda: page.click(".sug1 >> nth=0"))], 10)
    page = new("light", 1300)
    page.click("#addb")
    film(page, "record-on-pc", [(0.6, lambda: page.click("#s-mic")), (1.6, lambda: page.click("#recgo")), (6, lambda: page.click("#recs"))], 9)
    page = new("light", 1200)
    page.click("#n-hub")
    film(page, "automation-hub", [
        (0.8, lambda: page.click("#run-backup")), (3, lambda: page.click("#h-backup")), (5, lambda: page.click("#h-backup")),
        (5.6, lambda: page.click("#sw-j-invite")), (6.8, lambda: page.click("#sw-j-invite"))], 8.5)
    page = new("light", 1200)
    row(page, "Firewall")
    page.wait_for_timeout(800)
    film(page, "make-a-document", [(1, lambda: page.click("#pro"))], 60, 6, speed=1.6,
         until="PS.S.L.find(s => s.title.startsWith('Firewall')).st === 'ready'")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as data:
        env = {**os.environ, "KTSCRIBE_PORT": str(PORT), "KTSCRIBE_DEMO": "1", "KTSCRIBE_DATA": data}
        app = subprocess.Popen([sys.executable, str(ROOT / "run.py"), "--no-browser"], env=env, cwd=ROOT)
        try:
            for _ in range(120):
                try:
                    urllib.request.build_opener(urllib.request.ProxyHandler({})).open(URL + "api/version", timeout=2)
                    break
                except OSError:
                    time.sleep(0.5)
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"), args=[
                    "--no-proxy-server", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])

                def new(theme, width, before=None):
                    context = browser.new_context(viewport={"width": width, "height": {1440: 900, 1300: 780, 1200: 750}.get(width, 844)},
                                                  device_scale_factor=1 if width in (1200, 1300) else 2, permissions=["microphone", "camera"])
                    context.add_init_script(f"localStorage.setItem('ps-theme', '\"{theme}\"')")
                    page = context.new_page()
                    page.set_default_timeout(8000)
                    if before:
                        before(page)
                    page.goto(URL)
                    page.wait_for_function("window.PS?.S.L")
                    page.wait_for_timeout(1200)
                    return page
                what = sys.argv[1:] or ["stills", "gifs"]
                if "stills" in what:
                    stills(new, "light")
                    stills(new, "dark")
                if "gifs" in what:
                    gifs(new)
                browser.close()
        finally:
            app.terminate()
            app.wait()


if __name__ == "__main__":
    main()
