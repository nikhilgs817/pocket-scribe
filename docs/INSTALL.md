# Install Pocket Scribe

Pocket Scribe has two parts. **Pocket Scribe Desktop** runs on your PC and works alone. The **phone app** is optional: it records on an old Android phone and sends the recording through your Google Drive.

- [What you need](#what-you-need)
- [1. Install Pocket Scribe Desktop](#1-install-pocket-scribe-desktop)
- [2. Try it with a file](#2-try-it-with-a-file)
- [3. Choose an AI, or none](#3-choose-an-ai-or-none)
- [4. Google Drive on the PC](#4-google-drive-on-the-pc)
- [5. Pocket Scribe on the phone](#5-pocket-scribe-on-the-phone)
- [6. Check it end to end](#6-check-it-end-to-end)
- [Update, move or remove](#update-move-or-remove)

> For a home server or Kubernetes, see [Run it on a server](SERVER.md).

## What you need

| | Minimum | Notes |
|---|---|---|
| PC | Windows 10 or 11, 64-bit, 16 GB memory | A local AI model needs more, see step 3 |
| Disk | About 6 GB free | The program, the speech model (1.6 GB) and your recordings |
| Internet | For setup | Afterwards only for Drive, updates and an AI with an API key |
| Phone | Android 8 or later | Only if you want to record with a phone |

Python is installed for you if it's missing.

## 1. Install Pocket Scribe Desktop

1. Download **pocket-scribe-desktop-….zip** from the [latest release](https://github.com/nikhilgs817/pocket-scribe/releases/latest).
2. Extract it to a folder you'll keep, for example `C:\Users\you\Pocket Scribe`. The app runs from there.
3. Double-click **`Setup Pocket Scribe Desktop.bat`** and wait for **Done!** This takes 5 to 10 minutes the first time. It installs Python for your user if needed, puts the packages in a folder of its own (`.venv`), and adds icons to the Desktop and the Start menu.
4. Open **Pocket Scribe Desktop** from the Desktop. Your browser opens `http://127.0.0.1:8766`.

![The first start](images/first-start.webp)

If Windows SmartScreen warns about the launcher the first time, choose **More info › Run anyway**. It is built on your own PC and isn't signed. Setup is safe to run again.

## 2. Try it with a file

Drop a recording anywhere in the window and press **Process it**. The first one also downloads the speech model, once.

![A recording ready to be processed](images/waiting.webp)

You now have a transcript and screenshots. That part never needs an AI.

## 3. Choose an AI, or none

The summary, KT document, invite and Ask need an AI. Open **Settings › AI** and pick one.

![Who writes the documents](images/settings-ai-none.webp)

### A model on my PC

Nothing leaves your computers. The simplest is Ollama:

1. Install [Ollama](https://ollama.com/download) and start it.
2. Get a model that fits your graphics card or shared memory, for example:

   | Memory | For documents | For quick answers and pictures |
   |---|---|---|
   | 96 GB or more | `gpt-oss:120b` | `qwen3.6:27b` |
   | 24 to 48 GB | `gpt-oss:20b` | `qwen3.6:27b` or `gemma3:12b` |
   | 12 to 16 GB | `gemma3:12b` | `gemma3:12b` |

   ```powershell
   ollama pull gemma3:12b
   ```
3. In **Settings › AI** choose **A model on my PC**. The models are picked for you. Press **Test** beside each.

![A model on my PC](images/settings-ai-local.webp)

For LM Studio, vLLM or another program with an OpenAI-style address, choose **LM Studio or vLLM** and give its address, for example `http://127.0.0.1:1234/v1`. It may be another computer on your network.

### My own API key

Choose **Anthropic**, **OpenAI** or **Gemini**, paste the key and press **Save**. Transcripts and screenshots then go to that company, and it bills your account. The key is kept in the computer's credential store and never shown again.

![My own API key](images/settings-ai-key.webp)

### AI Bridge

If you already run AI Bridge through Command Center, choose **AI Bridge**. In Command Center, open Pocket Scribe and connect it to AI Bridge once. AI Bridge takes text only, so screenshots get no descriptions.

![AI Bridge](images/settings-ai-bridge.webp)

## 4. Google Drive on the PC

Only for recordings from the phone.

1. Install [Google Drive for desktop](https://support.google.com/drive/answer/13401938) and sign in with the account you'll use on the phone.
2. Check that File Explorer shows **My Drive**, usually as drive `G:`.
3. After the phone's first upload the folder **My Drive › Pocket Scribe** appears, and Pocket Scribe finds it by itself. If not, paste its path in **Settings › Phone and Drive** and press **Save**.

![Phone and Drive](images/settings-phone.webp)

## 5. Pocket Scribe on the phone

### Build the app

Open the `pocket-scribe` folder in Android Studio (JDK 17, Android SDK 35) and run **Build › Build APK(s)**, or from PowerShell:

```powershell
cd "$env:USERPROFILE\Pocket Scribe\pocket-scribe"
.\gradlew.bat assembleDebug
```

The APK is `app\build\outputs\apk\debug\app-debug.apk`. Copy it to the phone and open it to install. Android asks you to allow installs from that source once.

### One-time Google setup

Google needs to know your build of the app before it lets it upload to Drive. You do this once, in your own Google Cloud project. No Play Store listing is needed.

1. Open the [Google Cloud console](https://console.cloud.google.com/) and create a project, or pick one you have.
2. **APIs & Services › Library**: enable the **Google Drive API**.
3. **Google Auth Platform**: set it up as **External**, add the scope `https://www.googleapis.com/auth/drive.file`, and add your Google account under **Test users**.
4. **Clients › Create client › Android**:
   - Package name: `com.example.voicecam`
   - SHA-1: from the phone app, **Settings › Help › Google connection help › Copy app details**, or run `apksigner verify --print-certs app-debug.apk`.
5. Save. The client can take a few minutes to start working.

> The SHA-1 belongs to the key that signed the APK. A debug build from another PC has a different SHA-1, so add a client for each.

### Connect and record

1. Open **Pocket Scribe** on the phone. Under the red button, tap **Connect Google Drive**, pick your account and approve.
2. If you want to send with mobile data too, turn off **Send on Wi-Fi only** in Settings.
3. On an old phone, open **Settings › Recording tips › Phone battery settings** and allow unrestricted battery use, so it keeps recording with the screen off.

![Not connected yet](images/phone-not-connected.webp)

## 6. Check it end to end

1. Record 30 seconds on the phone, stop, and name it.
2. In **Recordings** on the phone it shows that it has reached Drive.
3. Within a minute or two it appears on the PC and starts by itself. If **From your phone** in the sidebar is off, it waits for you instead.
4. When it's done, the document, invite and zip are also in **My Drive › Pocket Scribe › Outputs**.

If something doesn't arrive, see [Troubleshooting](USER-GUIDE.md#troubleshooting).

## Update, move or remove

| Task | How |
|---|---|
| Update | It happens by itself on Sunday night, or press **Run now** at **Update Pocket Scribe** in the Automation Hub. Your recordings and settings stay |
| Update from 2.0.0, which has no update job | **Settings › Quit Pocket Scribe**, extract the new zip over the folder, then run **`Setup Pocket Scribe Desktop.bat`** again. Your recordings stay |
| Move | **Settings › Look › Stop**, move the whole folder, run setup again |
| Another port | Set `KTSCRIBE_PORT=8800` before starting `start.bat` |
| See what went wrong | `start.bat` shows the messages, and they are kept in `data\server.log` |
| Remove | **Settings › Look › Stop**, then delete the icons and the folder. This deletes your recordings too |

Prefer to have Claude do the PC part? There is a [prompt for Claude Cowork](extra/cowork-install-prompt.md).
