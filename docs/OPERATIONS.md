# Automation and backups

Everything Pocket Scribe does by itself is on one screen, the **Automation Hub**. The app keeps the only schedule. If you use Command Center, it shows and runs the same jobs, so nothing runs twice.

![The Automation Hub](images/hub-light.webp)

The line at the top is today, from midnight to midnight: what has run, and what comes next.

## The jobs

On [a server](SERVER.md#what-is-different-on-a-server) the list is shorter: no update and no Start with Windows.

**What it does by itself**

| Job | When | What it does |
|---|---|---|
| **Pick up phone recordings** | Every minute (30 s, 1 or 5 min) | Looks in the Google Drive folder, starts new recordings, and tells the phone what became of the others |
| **Do what the AI missed** | Every 2 minutes | When the AI was off and is back, the recordings that stopped for it carry on, at most three times each. Only for a model on your own computers and AI Bridge. With an API key it waits for you, because that costs money |
| **Back up** | Every night, 2:00 AM | See below |
| **Test the backup** | First night of the month, 2:30 AM | Restores the newest backup into an empty folder and opens every file |
| **Update Pocket Scribe** | Sundays, 3:00 AM | Backs up, downloads the newest release, checks its SHA-256, swaps the files and starts again. If the new version doesn't answer, the old one comes back. It waits while a recording is made or processed |
| **Empty the trash** | Every evening, 6:00 PM | Deletes what has been in the trash for 30 days |
| **Clean up old videos** | Every night, 1:00 AM, off at first | See below |
| **Clean up leftovers** | Every night, 1:30 AM, off at first | See below |
| **Keep the log small** | Every night, 4:00 AM | Cuts `data\server.log` back to its last part when it passes 2 MB |
| **Write the KT document** | After each recording | **Run now** writes up to five that are missing |
| **Draft the follow-up invite** | After each recording | The same, for the invite |
| **Copy results to Google Drive** | After each recording | Puts the document, invite and zip in **Pocket Scribe › Outputs** |
| **Finish what was cut off** | When Pocket Scribe starts | A recording that was being worked on carries on. If it is cut off twice, it waits for you, and **Run now** tries again |

**Started by you**

| Job | What it does |
|---|---|
| **Follow-up invite** | Shows how many drafted invites from the last 14 days still wait for you. **Open** takes you to the newest. You send it from your own calendar. It counts as done when you copy or download it |
| **Restore a backup** | See below |
| **Restart** | Stops and starts Pocket Scribe. Recordings carry on after it |
| **Reset settings** | Puts the settings back to normal after a backup. Recordings, keys and your AI choice stay |

## Did it run?

Each job says when it last worked. If it failed, or its time passed and it didn't start, the line turns red, says why, and still shows the last time it worked. The title of the page counts these jobs. Press **Run now** to try again.

Click **History** to see the last results and to change the time. A job missed while the PC was off runs once when it is on again, whichever day that is.

![A job's history and time](images/hub-history.webp)

## Clean-ups

Two jobs delete files, so both stay off until you have seen what they would take. Press **Review**, read the list, then **Turn it on**. Looking deletes nothing. After that they run by themselves, and you can turn them off at any time.

![What a clean-up would delete](images/hub-review.webp)

- **Old videos** take nearly all the space. A video older than the age you choose is marked, stays seven more days, and goes. The document, transcript and screenshots stay for good. Turn the job off and the marked videos stay. Only copies inside Pocket Scribe are deleted, never a file you added by its path or one in your Google Drive.
- **Leftovers** are files that can be made again, once they are 7 days old: the copy of the sound the transcript was made from (only while the video is there), Word and PDF files you already downloaded, and copies from the phone that broke off.

**Trash.** **Put back** works for 30 days. **Hold to empty** deletes it now.

## Backup and restore

Every night the texts and settings of all recordings go into one zip in `data\backups`. The zip is read back after writing, and the newest 14 are kept. Once a month **Test the backup** really restores it. Videos, screenshots and API keys are not in the backup.

To go back: **Automation Hub › Restore a backup › Choose**, and pick a night. Today's state is backed up first. Newer recordings stay as they are.

The backups are on the same disk. To survive a broken disk, let your usual backup program copy `data\backups`.

## Start with Windows

On Windows, turn on **Automation Hub › Start with Windows** to have Pocket Scribe start, without a window, when you sign in. It adds one entry for your Windows user only, and switching it off removes it. Use it if you open Pocket Scribe [under your own web address](#your-own-web-address).

## Settings for the environment

| Variable | What it does |
|---|---|
| `KTSCRIBE_PORT` | Another port than 8766 |
| `KTSCRIBE_DATA` | Another folder for the data |
| `KTSCRIBE_HOSTS` | Extra addresses the page may be opened under, separated by commas, if you put it behind your own sign-in |
| `KTSCRIBE_PUBLIC_HOST` and three more | Your own web address, see below |
| `KTSCRIBE_SERVER` and the sign-in settings | Only for a server, see [Run it on a server](SERVER.md#settings) |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `LOCAL_AI_API_KEY` | Keys, on a computer without a credential store |

## Your own web address

Pocket Scribe listens on this computer only. To open it from elsewhere, put a [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/) with [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/) in front, for example with Google sign-in. Pocket Scribe then checks the signed-in person itself as well.

1. In Cloudflare, make the **Access application** for the address first, and allow only your own account.
2. Set these four variables, for example with `setx` on Windows, and start Pocket Scribe again:

| Variable | Example |
|---|---|
| `KTSCRIBE_PUBLIC_HOST` | `scribe.example.com` |
| `KTSCRIBE_CF_TEAM` | `example.cloudflareaccess.com` |
| `KTSCRIBE_CF_AUD` | The **Application Audience (AUD) Tag** of the Access application |
| `KTSCRIBE_ALLOWED_EMAILS` | `you@example.com`, more separated by commas |

3. Last, add the address to the tunnel, with `http://127.0.0.1:8766` as the service.

If one of the four is missing, Pocket Scribe doesn't start, and `data\server.log` says which. A person who isn't listed gets a refusal, even if Cloudflare let them in. Command Center's connection (`/mcp`) never works from outside. On this computer nothing changes.
