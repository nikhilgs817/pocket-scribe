# What's new

## 2.5.0 · Desktop and server

- **On a server.** A container image for amd64 and arm64, a Compose file and a Helm chart. The page sits behind Google sign-in, another OpenID Connect provider or a gateway, with a list of who may come in. Until that is set up whole, nobody gets in. See [Run it on a server](docs/SERVER.md).
- **Fixed: no transcript after a new installation.** A package that Pocket Scribe brings changed at the end of 2026, and every recording stopped at "Transcript". The fitting version is now fixed, and a test watches it. A copy that already worked is not affected.
- **Guides.** New: [server](docs/SERVER.md), [connect](docs/CONNECT.md), [how it is built](docs/ARCHITECTURE.md), [security](SECURITY.md) and [for coding agents](AGENTS.md).
- **Licence.** Pocket Scribe is now under the [MIT licence](LICENSE).
- On a PC nothing changes.

## 2.4.0 · Desktop

- **Start with Windows.** A switch in the Automation Hub starts Pocket Scribe, hidden, when you sign in. Command Center shows the same switch. Windows only, and off until you turn it on.

## 2.3.0 · Desktop

- **Your own web address.** Open Pocket Scribe from elsewhere behind Cloudflare Access, for example with Google sign-in. It checks the signed-in person itself, and doesn't start if that isn't set up. Off unless you set it. See [Your own web address](docs/OPERATIONS.md#your-own-web-address).

## 2.2.0 · Desktop

- **New colours.** A light and a dark canvas with white or near-black cards, and one red for where you are and what to press.
- **Better feel.** A screenshot grows from where you pressed it, a tick pulses when something worked, pages spring back at their end, and the rest dims while a clean-up asks for a yes. All of it is off with "reduce motion".
- **Favourites.** The heart keeps a recording at the top of the list, and clean-up leaves its video alone.
- **A shorter Export menu.** The usual choices first, the rest under **Other formats**.
- **Every job in one list.** The Automation Hub now also shows the work that had no line: doing what the AI missed, finishing what was cut off, the monthly backup test, the trash, the clean-ups and the log.
- **Did it run?** Each job says when it last worked, and says so when it failed or didn't run. Command Center gets the same.
- **Started by you.** The follow-up invite that waits for you to send it, restoring, restarting and resetting, each with the last time you did it.
- **Clean up leftovers.** Sound copies, old downloads and broken-off phone copies, after 7 days. It is off until you press **Review**, see what it would delete, and turn it on. Old videos work the same way now.
- **A missed Sunday** no longer means waiting a week: the update runs when the PC is on again. It never restarts during a recording.

## 2.1.0 · Desktop

- **New screens.** Recordings are in the sidebar, the sound wave is the timeline, and progress shows only while something is being made. Light and dark, any window size.
- **Automation Hub.** One screen for everything the app does by itself, each with a switch, a time, Run now and a history: phone recordings, documents, invites, copies to Drive, backup, update, trash and old videos.
- **Backup and restore.** Every night, with a real test restore every month. Going back is one click.
- **It carries on.** After a restart, or when your local AI was off and is back.
- **Record on the PC.** The screen with its sound, the webcam, or sound only.
- **Your choice of AI.** None, a model on your PC, your own Anthropic, OpenAI or Gemini key, or AI Bridge. Without an AI you still get the transcript, screenshots and search.
- **Search** in everything that was said and shown. **Trash** with undo. The KT document is edited section by section.
- **Keys** moved to the computer's credential store. Keys you saved before move by themselves.
- **Demo.** `python run.py --demo` opens the app with made-up recordings.
- **Port 8766** instead of 8765. Set `KTSCRIBE_PORT` to use another.
- **Command Center** can install, update, start, stop and open the app, runs the same jobs, and its own backup now copies only `data\backups` instead of all videos.

## 0.7.0 · Phone

- **One round red button**, and waves that move with what the phone hears.
- **Naming in place** instead of a pop-up. "Name it later" sends it with the date as its name.
- **What became of it.** Recordings say "The PC is working on it" and "Document ready". This needs Desktop 2.1.
- The look of the PC app, in light and dark.

## 2026-11-26 · Desktop 2.0 and phone 0.6.0

### Pocket Scribe Desktop

- **One page, new look.** A single page in the CarPlay Sync style: soft raised panels, a six-step rail on every session card, status badges, light and dark mode and gentle animations. **i** explains every feature; **Settings** has every control in one place.
- **vLLM and Claude.** Besides Ollama, connect any OpenAI-compatible server such as vLLM, or Claude in the cloud. Keys are encrypted with Windows and never shown again. Models are picked for you when you switch.
- **Meeting invite.** A follow-up invite drafted from the open questions and action items, with an agenda and prep. Copy it, or download .ics or .txt.
- **Claude bundle.** One zip with a brief, the transcript, the KT document, the summary and the screenshots, plus a goal you type, ready to give Claude.
- **Hands-free from the phone.** New phone recordings start processing as soon as Google Drive syncs them, and the finished KT document, invite and bundle are copied back to **Pocket Scribe › Outputs** in Drive.
- **KT document** replaces "runbook" everywhere, with **Write again** and **Previous version**.
- **Screenshots** have Fewer / Normal / More, **Find again** and **Describe all**.
- **Options** for the next recording: title, language, screenshot amount and words to know.
- Fixed: calendar invites now escape semicolons correctly.

### Pocket Scribe for Android

- Light and dark theme matching the desktop app, following the phone or set in **Settings › Appearance**.
- A status badge (**READY**, **● REC**, **WORKING**, **YOUR TURN**, **SYNCING**, **CHECK**), an **i** sheet on how it works, and a **Recordings** button on the main screen.
- Settings grouped into cards: Google Drive, Recordings, Appearance, Recording tips and Help.
- Recordings show **ON PHONE**, **SYNCING** or **ON DRIVE**.
- The Drive upload protocol is unchanged, so existing installs keep working.

## Earlier

- Renamed KT Scribe to **Pocket Scribe Desktop** and VoiceCam to **Pocket Scribe**. The earlier VoiceCam Drive folder still works.
