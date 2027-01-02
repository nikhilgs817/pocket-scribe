# How Pocket Scribe is built

One Python program serves the page, does the work and keeps the schedule. There is no database and no second service: every recording is a folder.

## The parts

```mermaid
flowchart TB
  U([You, in a browser]) --> G{On a server?}
  G -->|no: 127.0.0.1 only| W
  G -->|yes: sign-in and<br/>list of people| W
  subgraph app [One program]
    W[Page and API<br/>main.py] --> Q[Queue and worker<br/>pipeline.py]
    W --> H[Automation Hub<br/>hub.py]
    M[Tools' address /mcp<br/>ccmcp.py] --> H
    Q --> E[Speech and screenshots<br/>asr.py, media.py]
    Q --> L[Documents<br/>llm.py, prompts.py]
  end
  CC([Command Center,<br/>same computer]) -->|token| M
  Q --> D[(Data folder)]
  H --> D
  L -.->|only if you chose one| AI[AI: local model,<br/>your key or AI Bridge]
  GD[(Google Drive<br/>folder on the PC)] --> H
  classDef who fill:#e8ecf2,stroke:#56637a,color:#2a3549
  classDef part fill:#d9e6f7,stroke:#3b6fb5,color:#2a3549
  classDef data fill:#d8efdf,stroke:#2e8b57,color:#2a3549
  classDef ai fill:#fbe3e0,stroke:#d23f35,color:#2a3549
  classDef door fill:#fbe3cd,stroke:#ea7a1e,color:#2a3549
  class U,CC who
  class W,Q,H,E part
  class M,G door
  class D,GD data
  class L,AI ai
```

| File | What it does |
|---|---|
| `app/main.py` | The page and its API |
| `app/pipeline.py` | One recording at a time: audio, transcript, screenshots, summary, document, invite. Each step is saved, so it carries on where it stopped |
| `app/asr.py`, `app/media.py` | Speech to text with Whisper, and a picture each time the screen changes, with FFmpeg |
| `app/llm.py`, `app/prompts.py` | The AI you chose, and what it is asked |
| `app/store.py` | Reads and writes the recordings' folders |
| `app/hub.py` | The only schedule, with every job, its switch and its history |
| `app/backup.py`, `app/leftovers.py`, `app/updater.py` | The work behind those jobs |
| `app/phone_inbox.py`, `app/outputs.py` | In and out of the Google Drive folder |
| `app/ccmcp.py` | The connection for Command Center |
| `app/access.py`, `app/ccsignin.py` | Who may come in from elsewhere: on a PC behind Cloudflare Access, and on a server |
| `static/` | The page: plain HTML, CSS and JavaScript, no build step |

## What happens to a recording

```mermaid
sequenceDiagram
  participant P as Page or phone
  participant A as App
  participant W as Worker
  participant AI as The AI you chose
  P->>A: The recording
  A->>A: Checks that it has sound, makes its folder
  P->>A: Process it
  A->>W: Queued
  W->>W: Audio, transcript, screenshots
  W-->>P: Lines appear as they are heard
  opt An AI is chosen
    W->>AI: Transcript and screenshots
    AI-->>W: Summary, document, invite
  end
  W-->>P: Ready
```

## The data folder

On a PC it is `data` beside the app, on a server `/data/app` on the volume.

| Path | What |
|---|---|
| `sessions/<id>/` | One recording: its details, video, sound, transcript, screenshots and texts |
| `backups/` | The nightly zips |
| `models/` | The speech model, downloaded once |
| `settings.json` | Your choices. Never a key |
| `server.log` | What the program said |

## Choices, and why

- **Files, not a database.** A recording can be opened, copied and backed up without the app. The price is that only one copy of the app may use a data folder, so on Kubernetes one copy runs and the old one stops before the new one starts.
- **One recording at a time.** Speech to text uses the whole processor; two at once would both be slower.
- **The schedule is inside the app.** It works the same alone, with Command Center, and on a server, and nothing runs twice.
- **No build step for the page.** What is in `static/` is what the browser gets.
