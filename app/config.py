"""App settings: stored as JSON in the data folder, editable from the UI."""
import copy
import json
import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = os.environ.get("KTSCRIBE_DEMO") == "1"
SERVER = os.environ.get("KTSCRIBE_SERVER", "").strip().lower() in ("1", "true", "yes", "on")    # in a container, see docs/SERVER.md
DATA_DIR = Path(os.environ.get("KTSCRIBE_DATA", ROOT / "data" / "demo" if DEMO else ROOT / "data"))
SESSIONS_DIR = DATA_DIR / "sessions"
SETTINGS_FILE = DATA_DIR / "settings.json"

DEFAULT_RUNBOOK_TEMPLATE = """# {title} — Runbook

## 1. Overview
Purpose of the application, who uses it, business criticality, scope of this runbook.

## 2. Architecture & Hosting
Components, AWS services/accounts/regions, environments (dev/test/prod), network, data stores, integrations. Use a table where helpful.

## 3. Access & Prerequisites
Accounts, roles, VPN, tools, repositories, credentials location (never the secrets themselves).

## 4. Configuration
Where configuration lives, key parameters, how to change them safely.

## 5. Build, Deploy & Release
Numbered step-by-step procedure, including validation and rollback.

## 6. Monitoring & Alerting
Dashboards, metrics, logs, alarms, thresholds, who gets paged.

## 7. Troubleshooting
Table: Symptom | Likely cause | Fix.

## 8. Routine Operations
Scheduled jobs, maintenance, certificate/password rotation, backups, housekeeping.

## 9. Contacts, Links & Open Questions
People/teams mentioned, URLs, and anything that was unclear or not covered in the KT.
"""

DEFAULT_INVITE_INSTRUCTIONS = (
    "Draft a follow-up meeting invite for the people in this session: a clear subject, "
    "one-line purpose, a short agenda built from the open questions and action items, "
    "and what attendees should prepare.")

DEFAULT_CLAUDE_BRIEF = """# Brief for Claude

I recorded a working session and turned it into the files in this folder:

- `transcript.md`: everything that was said, with [mm:ss] timestamps.
- `kt-document.md`: the knowledge-transfer document written from it.
- `summary.md`: summary, chapters, action items and open questions.
- `screenshots/`: the screens that were shown. `screenshots/index.md` lists each one with its time and what it shows.

## What I want you to build

{goal}

## How to work

1. Read `kt-document.md` and `summary.md` first, then check details in `transcript.md` and the screenshots.
2. Use only what the session shows. When something needed is missing (a hostname, a path, a credential location), list it as a question instead of guessing.
3. Start with a short plan, then build it step by step.
"""

DEFAULTS = {
    # AI: none | ollama | openai (vLLM, LM Studio or any OpenAI-compatible server) | anthropic | chatgpt (OpenAI's API)
    #     | gemini | bridge (AI Bridge). A new install starts with none and works at once.
    "llm_provider": "none",
    "ollama_url": "http://127.0.0.1:11434",
    "openai_url": "http://127.0.0.1:8000/v1",
    "bridge_url": "http://127.0.0.1:7070",
    # Model roles (auto-filled from installed Ollama models on first run)
    "writer_model": "",      # runbooks & documents  -> gpt-oss:120b
    "assistant_model": "",   # summary, chapters, Q&A -> Qwen3.6-35B-A3B
    "vision_model": "",      # screenshot descriptions -> Qwen3.6-35B-A3B (multimodal)
    "writer_reasoning": "medium",   # gpt-oss reasoning effort: low|medium|high
    "max_context": 65536,           # tokens; long sessions are chunked above this
    # Speech-to-text
    "asr_engine": "faster-whisper",  # faster-whisper | whisper.cpp
    "whisper_model": "large-v3-turbo",
    "whisper_compute": "int8",
    "whisper_threads": 0,            # 0 = auto
    "whisper_beam": 5,
    "whispercpp_exe": "",            # path to whisper-cli.exe (Vulkan build for AMD GPU)
    "whispercpp_model": "",          # path to ggml-large-v3-turbo.bin
    "language": "auto",
    "vocabulary": "AWS, EC2, S3, CloudWatch, CloudFormation, Terraform, IAM, VPC, RDS, Lambda, ECS, EKS, Jenkins, Ansible, GitLab, SonarQube, Nexus, WebSphere, Kubernetes, Splunk",
    # Screenshots
    "frame_sensitivity": "medium",   # low | medium | high
    "describe_frames": True,
    "max_frames": 150,
    "phone_recordings_folder": "",
    # Phone & Google Drive
    "auto_process_phone": True,      # process new phone recordings as soon as Drive syncs them
    "auto_process_since": "",        # only recordings started after this (set when switched on)
    "phone_poll_seconds": 60,
    "drive_outputs": True,           # copy finished outputs to <Drive folder>/Outputs/
    "auto_carry": True,              # after a restart, finish what was cut off
    "auto_retry": True,              # when a local AI is back, do the steps it missed
    # Automatic outputs after processing
    "auto_kt_doc": True,
    "auto_invite": True,
    "invite_instructions": DEFAULT_INVITE_INSTRUCTIONS,
    "invite_duration": 30,
    "claude_brief": DEFAULT_CLAUDE_BRIEF,
    "bundle_skip_webcam": True,
    # Appearance
    "theme": "system",               # system | light | dark
    "animations": True,
    "runbook_template": DEFAULT_RUNBOOK_TEMPLATE,
    # Automation Hub: the only copy of the daily schedules
    "schedule": {"backup": {"enabled": True, "time": "02:00"},
                 "test": {"enabled": True, "time": "02:30", "monthly": True},   # the first night of each month
                 "videos": {"enabled": False, "time": "01:00"},      # off until the person approves the rule
                 "leftovers": {"enabled": False, "time": "01:30"},   # the same
                 "log": {"enabled": True, "time": "04:00"},
                 "update": {"enabled": True, "time": "03:00", "day": 6},     # Sundays
                 "trash": {"enabled": True, "time": "18:00"}},
    "clean_videos_days": 90,
    "clean_videos_ok": False,        # the person turned the rule on themselves
    "clean_leftovers_ok": False,     # the same, after seeing what it would take
}

# what the page sends -> name in the system credential store
def patient(act):
    """Windows refuses to read or swap a file for the moment another thread has it open. Try again for up to a second."""
    for i in range(20):
        try:
            return act()
        except PermissionError:
            if i == 19:
                raise
            time.sleep(.05)


SECRET_FIELDS = {"anthropic_key": "anthropic", "openai_key": "local", "chatgpt_key": "openai", "gemini_key": "gemini"}
# "Reset settings" leaves these alone: how the AI is connected and where the phone's recordings are
KEEP_ON_RESET = ("llm_provider", "ollama_url", "openai_url", "bridge_url", "writer_model", "assistant_model",
                 "vision_model", "max_context", "phone_recordings_folder", "auto_process_since", "asr_engine", "whispercpp_exe",
                 "whispercpp_model")

_lock = threading.Lock()


def ensure_dirs():
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def load() -> dict:
    ensure_dirs()
    data = copy.deepcopy(DEFAULTS)
    if SETTINGS_FILE.exists():
        try:
            saved = json.loads(patient(lambda: SETTINGS_FILE.read_text(encoding="utf-8")))
        except Exception:
            return data
        # before 2.1 the choice was missing until it was changed, and meant Ollama
        data.update({"llm_provider": "ollama"} if "ollama_url" in saved and "schedule" not in saved else {})
        schedule = {k: {**v, **(saved.get("schedule") or {}).get(k, {})} for k, v in data["schedule"].items()}
        data.update(saved, schedule=schedule)
    return data


def public(data: dict) -> dict:
    """Settings as the page sees them: for a key, only whether one is set."""
    from . import secret_store
    out = {k: v for k, v in data.items() if not k.endswith("_key_enc")}
    for field, name in SECRET_FIELDS.items():
        out[field + "_set"] = bool(secret_store.get_key(name))
    return out


def on_provider_change(updates: dict) -> dict:
    """Model names differ between AIs, so a new choice clears them and the next check picks fresh ones."""
    if "llm_provider" in updates and updates["llm_provider"] != load()["llm_provider"]:
        return {**{k: "" for k in ("writer_model", "assistant_model", "vision_model")}, **updates}
    return updates


def migrate():
    """Once per start: move API keys that older versions kept in settings.json to the credential store."""
    from . import secret_store
    with _lock:
        if not SETTINGS_FILE.exists():
            return
        data = load()
        if secret_store.migrate(data):
            _write(data)


def reset() -> dict:
    with _lock:
        old = load()
        data = {**copy.deepcopy(DEFAULTS), **{k: old[k] for k in KEEP_ON_RESET if k in old}}
        data.update({k: v for k, v in old.items() if k.endswith("_key_enc")})
        _write(data)
        return data


def _write(data: dict):
    tmp = SETTINGS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    patient(lambda: tmp.replace(SETTINGS_FILE))


def save(updates: dict) -> dict:
    from . import secret_store
    with _lock:
        data = load()
        for field, name in SECRET_FIELDS.items():
            if isinstance(updates.get(field), str):
                secret_store.set_key(name, updates[field].strip())
        if updates.get("auto_process_phone") and not data.get("auto_process_phone"):
            data["auto_process_since"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        for k, v in updates.items():
            if k in DEFAULTS:
                data[k] = v
        _write(data)
        return data
