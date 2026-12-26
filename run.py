"""Start Pocket Scribe Desktop and open it in the browser."""
import os
import socket
import sys
import threading
import time
import webbrowser

import uvicorn

HOST = os.environ.get("KTSCRIBE_HOST", "127.0.0.1")
PORT = int(os.environ.get("KTSCRIBE_PORT", "8766"))


def wait_for_port():
    """After a restart: the old copy needs a moment to let go of the port."""
    for _ in range(60):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", PORT)) != 0:
                return
        time.sleep(0.5)


if __name__ == "__main__":
    if "--demo" in sys.argv:            # made-up recordings in a folder of their own
        os.environ["KTSCRIBE_DEMO"] = "1"
    if "--at-signin" in sys.argv:      # started by Windows with nobody watching: what it says goes to the log
        os.environ["KTSCRIBE_AT_SIGNIN"] = "1"
        data = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
        os.makedirs(data, exist_ok=True)
        sys.stdout = sys.stderr = open(os.path.join(data, "server.log"), "a", encoding="utf-8", buffering=1)
    if "--wait" in sys.argv:
        wait_for_port()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    if "--no-browser" not in sys.argv:
        threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(f"http://{HOST}:{PORT}")),
                         daemon=True).start()
    print(f"\n  Pocket Scribe Desktop running at http://{HOST}:{PORT}  (close this window to stop)\n")
    uvicorn.run("app.main:app", host=HOST, port=PORT, log_level="warning")
