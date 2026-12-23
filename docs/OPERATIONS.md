# Automation and backups

Everything Pocket Scribe does by itself is on one screen, the **Automation Hub**. The app keeps the only schedule. If you use Command Center, it shows and runs the same jobs, so nothing runs twice.

![The Automation Hub](images/hub-light.webp)

The line at the top is today, from midnight to midnight: what has run, and what comes next.

## The jobs

| Job | When | What it does |
|---|---|---|
| **Pick up phone recordings** | Every minute (30 s, 1 or 5 min) | Looks in the Google Drive folder and starts new recordings |
| **Write the KT document** | After each recording | **Run now** writes up to five that are missing |
| **Draft the follow-up invite** | After each recording | The same, for the invite |
| **Copy results to Google Drive** | After each recording | Puts the document, invite and zip in **Pocket Scribe › Outputs** |
| **Back up** | Every night, 2:00 AM | See below |
| **Update Pocket Scribe** | Sundays, 3:00 AM | Backs up, downloads the newest release, checks its SHA-256, swaps the files and starts again. If the new version doesn't answer, the old one comes back |

Click **History** to see the last results and to change the time. A job missed while the PC was asleep runs once when it wakes up.

![A job's history and time](images/hub-history.webp)

Without a line of their own:

- **Trash.** What has been in the trash for 30 days is deleted every evening. **Put back** works until then. **Hold to empty** deletes it now.
- **After a restart**, a recording that was being worked on carries on. If it is cut off twice, it waits for you.
- **When the AI was off** and a recording stopped for that reason, Pocket Scribe looks every two minutes and carries on when the AI answers. It does this for a model on your own computers and for AI Bridge, at most three times for each recording. With an API key it waits for you, because that costs money.
- **The log** (`data\server.log`) is cut back to its last part when it passes 2 MB.

## Old videos

Videos take nearly all the space. **Clean up old videos?** is off until you turn it on. Then a video older than the age you chose is marked, stays seven more days, and goes. The document, transcript and screenshots stay for good. Turn the rule off and the marked videos stay. Only copies inside Pocket Scribe are deleted, never a file you added by its path or one in your Google Drive.

## Backup and restore

Every night the texts and settings of all recordings go into one zip in `data\backups`. The zip is read back after writing, and the newest 14 are kept. Once a month the copy is really restored into an empty folder, and every file is opened; the history says "Test restore worked". Videos, screenshots and API keys are not in the backup.

To go back: **Automation Hub › Restore a backup › Choose**, and pick a night. Today's state is backed up first. Newer recordings stay as they are.

The backups are on the same disk. To survive a broken disk, let your usual backup program copy `data\backups`.

**Reset settings** puts the settings back to normal after a backup. Recordings, keys and your AI choice stay.

## Settings for the environment

| Variable | What it does |
|---|---|
| `KTSCRIBE_PORT` | Another port than 8766 |
| `KTSCRIBE_DATA` | Another folder for the data |
| `KTSCRIBE_HOSTS` | Extra addresses the page may be opened under, separated by commas, if you put it behind your own sign-in |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `LOCAL_AI_API_KEY` | Keys, on a computer without a credential store |
