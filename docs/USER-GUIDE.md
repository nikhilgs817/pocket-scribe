# Pocket Scribe user guide

New here? Start with the [install guide](INSTALL.md). To look around with made-up recordings, run `python run.py --demo`.

- [An example](#an-example)
- [Add a recording](#add-a-recording)
- [On the phone](#on-the-phone)
- [While it works](#while-it-works)
- [Read, listen and correct](#read-listen-and-correct)
- [Ask](#ask)
- [Take it with you](#take-it-with-you)
- [Find something](#find-something)
- [Settings](#settings)
- [Troubleshooting](#troubleshooting)

What the app does by itself, and backups, are in [Automation and backups](OPERATIONS.md).

## An example

Arjun from the server team shares his screen and shows how he renews the TLS certificates. You want to do it yourself next time.

1. You record the call, on an old phone or on the PC.
2. When it ends, Pocket Scribe writes down what was said and keeps a picture each time the screen changed.
3. You get a KT document with the steps, and an invite for the open questions.
4. You correct one server name and send the document to your team.

## Add a recording

Press **Add a recording**.

![Add a recording](images/add.webp)

- **A file.** Drop it anywhere in the window, choose it, or paste its path. With a path the file is used where it is and not copied.
- **Record on this PC.** *This screen* takes the call with its sound and your microphone, and gives the sharpest screenshots. When the browser asks which screen, also turn on **Also share system audio** to hear the others. *Webcam* is for a talk in the room, *Sound only* makes the smallest file.
- **From your phone.** They arrive by themselves. **Check now** looks straight away.

![Recording sound on the PC](images/record-on-pc.gif)

A recording on the PC is saved every two seconds. If the window closes, it is offered again under **Unfinished recording**. Tell the others that you're recording.

A new recording waits for **Process it**, so you can set the language, how many screenshots to keep, and names to listen for. Recordings from the phone start by themselves, as long as the switch **From your phone** in the sidebar is on.

![A recording that waits for you](images/waiting.webp)

## On the phone

The phone has one job: record, and send it to the PC.

| Ready | Recording | Naming it | Sent |
|---|---|---|---|
| ![Ready](images/phone-ready-light.webp) | ![Recording](images/phone-recording.webp) | ![Naming](images/phone-name.webp) | ![Sent](images/phone-sent.webp) |

1. Choose **Sound**, or **Sound and video** if the camera can see the shared screen.
2. Press the red button. The waves show that the phone hears you. Then press the power button to turn the screen off; it keeps recording.
3. Press the button again to stop. You can also stop from the notification.
4. Say what it was about, and press **Save and send to the PC**. With **Name it later** it is sent with the date as its name, and you can rename it on the PC.

It is saved every two minutes, so a crash loses little. The phone keeps its copy until Drive has confirmed it.

**Recordings** shows what became of each one. Tap it to play or share it.

| ![The list of recordings](images/phone-recordings-light.webp) | ![One of them opened](images/phone-recordings-open.webp) | ![Settings](images/phone-settings-light.webp) |
|---|---|---|

| It says | It means |
|---|---|
| **Tap to name it and send it** | It has no name yet |
| **Waiting to be sent** | It goes when there is Wi-Fi, or any network if you allow that in Settings |
| **In Google Drive** | The PC hasn't picked it up yet |
| **The PC is working on it**, **Document ready** | What the PC is doing with it. The phone looks when you open this list |
| **Stopped on the PC** | Open it there to see why |

**Settings** is behind the button at the top of Recordings: Google Drive, sending on Wi-Fi only, keeping copies on the phone, light or dark, and help with the connection.

It follows the phone, or the choice you make in Settings:

| ![Ready, dark](images/phone-ready-dark.webp) | ![Recording, dark](images/phone-recording-dark.webp) | ![Recordings, dark](images/phone-recordings-dark.webp) |
|---|---|---|

## While it works

The wave fills and the steps under it move on: **Audio, Transcript, Screenshots, Summary, KT document, Invite**. The transcript appears line by line. You can close the window; the work goes on. **Stop** stops it, and what is done stays.

![Processing](images/make-a-document.gif)

If something goes wrong, the page says at which step and why. **Carry on** starts at that step, so nothing is done twice.

![A recording that stopped](images/stopped.webp)

## Read, listen and correct

The recordings are in the sidebar: what needs you is on top, then what is being worked on, then what is ready. **Fold to waves** makes the sidebar narrow. Click the wave to listen from there. A time such as **02:30** in any text jumps to that moment.

### KT document

![KT document](images/document-light.webp)

Click a section to change it. It saves as you type. **Write again** asks what should be different, for example *"Focus on the rollback"*. The version before is kept, and **Previous version** brings it back.

### Summary

![Summary](images/summary.webp)

What was said in a few lines, the key points, to-dos and open questions.

### Transcript

![Transcript](images/transcript.webp)

Click a line to correct it, and press Enter. To correct a word everywhere, search for it, type the right one, and press **Replace**. With **Follow** on, the text moves along with the sound.

### Screenshots

![Screenshots](images/screenshots.webp)

One each time the shared screen changed. Click a picture to see it large, describe it, put it in the document, or delete it. **Leave out** keeps it from the document and the zip. **Find more** looks again with a finer eye. **Keep this picture** under the video adds the moment you're looking at.

### Invite

![Invite](images/invite.webp)

A follow-up drafted from the open questions. Change anything, then **Add to calendar** saves an `.ics` file that opens in your calendar. Pocket Scribe never sends anything to people.

### For Claude

![For Claude](images/claude.webp)

Say what Claude should build from the call. **Save everything as a zip** gives you the brief, transcript, document and screenshots. Attach the zip in Claude and paste the brief.

## Ask

![Listening, reading along and asking](images/listen-and-ask.gif)

Press **Ask** and type a question. Answers come only from this recording, and each one links to the moment so you can check it.

## Take it with you

![Export](images/export.webp)

**Export** saves the KT document as Word, PDF or Markdown, the transcript as Word, plain text or subtitles, the invite as a calendar file, and everything as a zip. **Copy the document** keeps the layout when you paste it in Word or an email. **Copy all to Google Drive** puts them in **Pocket Scribe › Outputs**. Markdown, plain text, subtitles and the calendar file are under **Other formats**.

Press the **heart** beside Ask to make a recording a favourite. It stays at the top of the list, and clean-up leaves its video alone.

Rename a recording by clicking its title. **Move to trash** is in the menu with the three dots. You can undo it, and it stays in the trash for 30 days.

## Find something

Press the magnifying glass and type. It looks in titles, everything that was said, and what was on the screenshots, in all recordings. Click a result to open that moment.

![Search](images/search.webp)

## Settings

Everything saves as you change it.

| Part | What is there |
|---|---|
| **AI** | Who writes the documents, and which model does what. See the [install guide](INSTALL.md#3-choose-an-ai-or-none) |
| **What it makes** | What to make after each recording, how many screenshots to keep, the length of the invite, and the sections of the KT document |
| **Speech** | Faster or more accurate, the language, and names to listen for. With a graphics card you can use whisper.cpp |
| **Phone and Drive** | The Drive folder, starting by itself, copying back, and how often to look |
| **Look** | Light, dark or the same as the PC, animations, and **Stop** |

![What it makes](images/settings-made.webp)
![Speech](images/settings-speech.webp)
![Look](images/settings-look.webp)

It also works in a small window or on a tablet:

<img src="images/small-window.webp" width="300" alt="Pocket Scribe in a narrow window">

## Troubleshooting

| What you see | What to do |
|---|---|
| **AI not answering** at the top | The AI you chose doesn't answer. Start Ollama or your model server, or choose another in **Settings › AI**. Recordings that stopped for this carry on by themselves when a local AI is back |
| "Can't find its Google Drive folder" | Start Google Drive for desktop and sign in. Or paste the folder in **Settings › Phone and Drive** |
| A phone recording doesn't appear | Look at **Recordings** on the phone. If it hasn't reached Drive, connect Drive or allow mobile data. On the PC, check that Google Drive has finished syncing |
| The phone can't connect to Drive | The Drive API must be on, your account a test user, and the Android client must have package `com.example.voicecam` and the SHA-1 from **Settings › Help** on the phone |
| The phone stops recording with the screen off | Allow unrestricted battery use, in the phone app's **Settings › Recording tips** |
| Names are spelled wrong | Add them in **Settings › Speech**, and use **Replace** in this recording |
| Too few or too many screenshots | **Find more** in Screenshots, or change **Screenshots to keep** in **Settings › What it makes** |
| Nobody else can be heard when you record the screen | Turn on **Also share system audio** when the browser asks. Not every browser has it; Chrome and Edge do |
| The video doesn't play | Some file types don't play in a browser. The transcript and documents still work |
| The app doesn't open | Run `start.bat` to see the message, or look in `data\server.log` |

**Where things are.** On the PC everything is in the folder `data` beside the app. In Google Drive, recordings are in **Pocket Scribe** and results in **Pocket Scribe › Outputs**.
