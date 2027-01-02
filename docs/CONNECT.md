# Connect Pocket Scribe

Nothing here is needed to use it. Pocket Scribe works alone.

| You want | Go to |
|---|---|
| Recordings from a phone | [Google Drive on the PC](INSTALL.md#4-google-drive-on-the-pc) and [the phone app](INSTALL.md#5-pocket-scribe-on-the-phone) |
| Summaries and documents | [Choose an AI, or none](INSTALL.md#3-choose-an-ai-or-none) |
| To run it from Command Center | [Below](#command-center) |
| Claude or another AI tool to use it | [Below](#ai-tools) |
| To open it from elsewhere | [Your own web address](OPERATIONS.md#your-own-web-address), or [a server](SERVER.md) |

## Command Center

[Command Center](https://github.com/nikhilgs817/command-center) installs, updates, starts, stops and opens Pocket Scribe on Windows, and shows the same jobs as the Automation Hub.

1. In Command Center, open **Pocket Scribe Desktop** and install it, or let it find the one you have.
2. Nothing else. The two agree on a token through Windows Credential Manager.

Pocket Scribe keeps the only schedule. When you change a switch or a time in one, the other shows it, and a job never runs twice. Restoring a backup, resetting and the clean-ups ask you first, in Command Center too.

## AI Bridge

If you run AI Bridge, open Pocket Scribe in Command Center and choose **Connect to AI Bridge** once. Then pick **AI Bridge** in **Settings › AI**. It takes text only, so screenshots get no descriptions.

![AI Bridge](images/settings-ai-bridge.webp)

## AI tools

An AI tool reaches Pocket Scribe through Command Center, so there is one place to allow or refuse it. Connect the tool to Command Center, and it can see the jobs and run them. What deletes or replaces something still needs your yes in the window; an AI can't give it.

To hand one recording to Claude, use **For Claude** on the recording. It makes a zip with a brief, the transcript, the document and the screenshots.

![For Claude](images/claude.webp)

## Something doesn't connect

| What you see | What to do |
|---|---|
| Command Center says it doesn't answer | Start Pocket Scribe. Check that both use the same port, 8766 unless you changed it |
| Command Center can't read the jobs | Restart Pocket Scribe, so it reads the token again |
| "Pocket Scribe isn't connected to AI Bridge yet" | Choose **Connect to AI Bridge** in Command Center |
| A phone recording doesn't arrive | See [Troubleshooting](USER-GUIDE.md#troubleshooting) |
