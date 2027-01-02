# For coding agents

Pocket Scribe turns a recording of a call into a transcript, screenshots, a KT document and an invite. Python (FastAPI) with a plain HTML, CSS and JavaScript page. The Android app is in `pocket-scribe/` (Kotlin).

## Run and test

```bash
pip install -r requirements.txt pytest
python run.py --demo                 # made-up recordings, in a folder of their own
python -m pytest -q tests            # all tests, about a minute
helm lint deploy/chart
python scripts/take_pictures.py      # retakes the pictures in the docs, needs Playwright
```

The phone app: `cd pocket-scribe && ./gradlew assembleDebug testDebugUnitTest lintDebug`.

## Where things are

See [ARCHITECTURE.md](docs/ARCHITECTURE.md). `app/ccmcp.py`, `app/ccsignin.py`, `static/base.css` and `deploy/chart/charts/app-base` are shared with other apps: copy them in unchanged, don't edit them here.

## Rules

- Never commit a real recording, name, address, path or key. Tests, pictures and examples use made-up ones.
- On a PC it listens on `127.0.0.1` only. On a server everything except `/healthz` and `/readyz` is behind sign-in.
- Keys go through `app/secret_store.py`, never into a file or a log.
- Anything that runs by itself is a job in `app/hub.py`, with a switch, a time, Run now and a history. A job that deletes files stays off until the person has reviewed it.
- It must work with no AI. Never make a call to a paid AI without the person choosing that AI.
- A change of the look or of how something works is shown to the owner as a working preview first. Follow [DESIGN.md](DESIGN.md).
- Change the docs in the same pull request as the code, and add a line to [CHANGELOG.md](CHANGELOG.md). The version is in `app/__init__.py`, `deploy/chart/Chart.yaml` and `compose.yaml`; a test checks that they agree.
