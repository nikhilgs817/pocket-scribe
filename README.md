<p align="center"><img src="static/icon.svg" width="84" alt="Pocket Scribe icon"></p>

<h1 align="center">Pocket Scribe</h1>

<p align="center">
  Record a handover call. Get the transcript, the screenshots that matter, a step-by-step KT document and a follow-up invite.<br>
  Everything can stay on your own PC.
</p>

<p align="center"><img src="docs/images/make-a-document.gif" width="860" alt="A recording being processed: the wave fills, the transcript appears line by line, and the finished KT document opens"></p>

<p align="center">
  <a href="https://github.com/nikhilgs817/pocket-scribe/releases/latest"><b>Download</b></a> ·
  <a href="docs/INSTALL.md"><b>Install</b></a> ·
  <a href="docs/USER-GUIDE.md"><b>User guide</b></a> ·
  <a href="docs/OPERATIONS.md"><b>Automation and backups</b></a> ·
  <a href="docs/SERVER.md"><b>On a server</b></a> ·
  <a href="CHANGELOG.md"><b>What's new</b></a>
</p>

## Quick start

1. Download the zip from the [latest release](https://github.com/nikhilgs817/pocket-scribe/releases/latest) and extract it to a folder you'll keep.
2. Double-click **`Setup Pocket Scribe Desktop.bat`**. It brings Python and everything else it needs, and puts an icon on your Desktop.
3. Open **Pocket Scribe Desktop** and drop a recording on the page.

You get the transcript and the screenshots straight away, without any AI. For the documents, choose an AI in **Settings › AI**.

Want to look around first? `python run.py --demo` opens it with made-up recordings, in a folder of their own.

## What you get from one recording

| | |
|---|---|
| ![The KT document with a table and a screenshot](docs/images/document-light.webp) **KT document.** The steps, with the screenshots in place and a link to the moment each thing was said. Click a section to change it. | ![The transcript](docs/images/transcript.webp) **Transcript.** Made on your PC with Whisper. Correct a line, or a misheard name everywhere at once. |
| ![Screenshots](docs/images/screenshots.webp) **Screenshots.** One each time the shared screen changes. Pictures with only faces are left out. | ![Asking a question](docs/images/ask.webp) **Ask.** Answers come only from the recording, and link to the moment. |
| ![The invite](docs/images/invite.webp) **Follow-up invite.** From the open questions and to-dos, for your calendar. | ![For Claude](docs/images/claude.webp) **For Claude.** One zip with a brief and everything above, to build the automation you just watched. |

It works the same in the dark:

![Dark theme](docs/images/document-dark.webp)

## Three ways to record

- **On an old Android phone** leaning against the monitor, with the screen off. It sends the recording through your own Google Drive, and the PC starts by itself.
  <p><img src="docs/images/phone-ready-light.webp" width="190" alt="The phone app: one red button"> <img src="docs/images/phone-recording.webp" width="190" alt="Recording"> <img src="docs/images/phone-name.webp" width="190" alt="Naming the recording"> <img src="docs/images/phone-recordings-light.webp" width="190" alt="The recordings, two of them with a document ready"></p>
- **On the PC**: the screen with the sound of the call, the webcam, or sound only.
- **Any file you have**: MP4, MKV, MOV, WEBM, MP3, M4A or WAV.

## Choose your AI, or none

| Choice | What leaves your PC |
|---|---|
| **No AI** | Nothing. You get the transcript, screenshots and search |
| **A model on your PC**: Ollama, LM Studio or vLLM | Nothing |
| **Your own API key**: Anthropic, OpenAI or Gemini | The transcript and screenshots go to that company, and it bills you |
| **AI Bridge** | Depends on what you allow in AI Bridge |

## How it works

```mermaid
flowchart LR
  subgraph rec [Record]
    P[Android phone]
    S[Screen, webcam or microphone]
    F[A file]
  end
  P -->|your Google Drive| A
  S --> A
  F --> A
  subgraph pc [Pocket Scribe Desktop, on your PC]
    A[Sound] --> T[Transcript<br>Whisper] --> C[Screenshots] --> M[Summary] --> D[KT document] --> I[Invite]
    H[Automation Hub<br>backup, update, clean-up]
  end
  AI[The AI you chose] -.-> M & D & I
  D & I -->|if you want| G[Google Drive<br>Outputs]
  CC[Command Center, optional] -.-> H
  style P fill:#e8ebf2,stroke:#49566e,color:#22283a
  style S fill:#e8ebf2,stroke:#49566e,color:#22283a
  style F fill:#e8ebf2,stroke:#49566e,color:#22283a
  style A fill:#49566e,stroke:#49566e,color:#fff
  style T fill:#49566e,stroke:#49566e,color:#fff
  style C fill:#49566e,stroke:#49566e,color:#fff
  style M fill:#d23f35,stroke:#d23f35,color:#fff
  style D fill:#d23f35,stroke:#d23f35,color:#fff
  style I fill:#d23f35,stroke:#d23f35,color:#fff
  style AI fill:#fbe3e0,stroke:#d23f35,color:#22283a
  style H fill:#f6e3cc,stroke:#e67e22,color:#22283a
  style G fill:#dcefe4,stroke:#3c8c61,color:#22283a
  style CC fill:#f6e3cc,stroke:#e67e22,color:#22283a
```

The dark steps need no AI. The red ones use the AI you chose.

## It looks after itself

![The Automation Hub: running a backup, looking at its history, and switching a job off and on](docs/images/automation-hub.gif)

The **Automation Hub** picks up phone recordings, makes a backup every night and tests one every month, updates the app, and empties the trash. Each job has a switch, a time, **Run now** and a history. See [Automation and backups](docs/OPERATIONS.md).

## Privacy

- The app listens only on `127.0.0.1`, so nobody else on your network can open it. On a server, everything is behind sign-in.
- Recordings and documents stay in the app's `data` folder, and in your own Google Drive if you use the phone.
- API keys are kept in the computer's credential store, never in a file, and never shown again.
- The phone can only see the Drive files it made itself (`drive.file`).

## On a server

The same app runs on a home server or a Kubernetes cluster, for `amd64` and `arm64`, behind Google sign-in and a list of people. There is a container image, a [Compose file](compose.yaml) and a [Helm chart](deploy/chart). See [Run it on a server](docs/SERVER.md).

## Exceptions to the standard

What Pocket Scribe doesn't do yet, or does differently from its sister apps:

- **Mac.** There is no installer for it. Run it from source: `pip install -r requirements.txt && python run.py`.
- **Setup on Windows** is a file you double-click, and it shows a black window while it works. It isn't signed.
- **The Android app isn't a download.** You [build it yourself](docs/INSTALL.md#5-pocket-scribe-on-the-phone), because Google ties its Drive sign-in to your own key.
- **On a server** there are no recordings straight from the phone, no Command Center and no AI Bridge. [Why](docs/SERVER.md#what-is-different-on-a-server).

## For developers

| Path | What it is |
|---|---|
| `app/`, `run.py` | The server (Python, FastAPI) |
| `static/` | The page: plain HTML, CSS and JavaScript, no build step. [Design](DESIGN.md) |
| `pocket-scribe/` | The Android app (Kotlin) |
| `tests/` | `python -m pytest -q tests` |
| `scripts/take_pictures.py` | Retakes every picture in the docs from the demo recordings |
| `deploy/chart/`, `Dockerfile`, `compose.yaml` | For a server |

More: [how it is built](docs/ARCHITECTURE.md) · [connecting other programs](docs/CONNECT.md) · [security](SECURITY.md) · [for coding agents](AGENTS.md)

## Licence

[MIT](LICENSE). Pocket Scribe stands on other people's work, each under its own licence: [Whisper](https://github.com/openai/whisper) through [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT), [FastAPI](https://github.com/fastapi/fastapi) (MIT), [FFmpeg](https://ffmpeg.org/legal.html) (LGPL and GPL; it is run as a separate program), and the fonts Red Hat Display and Red Hat Text ([OFL](static/FONTS-LICENSE.txt)).
