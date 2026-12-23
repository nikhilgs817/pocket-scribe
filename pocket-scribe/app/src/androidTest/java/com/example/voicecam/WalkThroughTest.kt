package com.example.voicecam

import android.content.Context
import android.content.Intent
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.rule.GrantPermissionRule
import androidx.test.uiautomator.By
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.Until
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.time.Instant
import java.time.temporal.ChronoUnit
import java.util.UUID

/** Records for real on an emulator, names it, saves it, and takes the pictures for the guide with made-up recordings. */
@RunWith(AndroidJUnit4::class)
class WalkThroughTest {
    @get:Rule val permissions: GrantPermissionRule = GrantPermissionRule.grant(
        android.Manifest.permission.RECORD_AUDIO, android.Manifest.permission.CAMERA, android.Manifest.permission.POST_NOTIFICATIONS)
    private val context: Context = InstrumentationRegistry.getInstrumentation().targetContext
    private val device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation())
    private val prefs = context.getSharedPreferences("settings", 0)
    private val store = SegmentStore(context)

    @Before fun fresh() {
        store.root.listFiles()?.forEach { it.deleteRecursively() }
        prefs.edit().clear().putBoolean("videoMode", false).putString("theme", "light").commit()
    }
    private fun shot(name: String) {
        Thread.sleep(900); device.executeShellCommand("mkdir -p /data/local/tmp/pictures")
        device.executeShellCommand("screencap -p /data/local/tmp/pictures/$name.png")
    }
    private fun open(activity: Class<*>) {
        context.startActivity(Intent(context, activity).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
        assertTrue("$activity opened", device.wait(Until.hasObject(By.pkg(context.packageName).depth(0)), 15_000))
        Thread.sleep(700)
    }
    private fun see(text: String, wait: Long = 15_000) = device.wait(Until.findObject(By.textContains(text)), wait)
        ?: throw AssertionError("Not on the screen: $text")
    private fun press(description: String) = (device.wait(Until.findObject(By.desc(description)), 15_000)
        ?: throw AssertionError("No button: $description")).click()
    private fun connected() { prefs.edit().putString("account", "you@example.com").putString("backupState", "ok").commit() }

    private fun recordOnce(prefix: String, name: String?) {
        press("Start recording"); see("You can turn the screen off.")
        Thread.sleep(2500)
        assertTrue(RecordingService.active)
        shot("$prefix-recording")
        press("Stop recording"); see("What was this about?")
        shot("$prefix-name")
        if (name != null) {
            device.findObject(By.clazz("android.widget.EditText")).text = name
            device.pressBack(); Thread.sleep(500)
        }
        see(if (name != null) "Save and send to the PC" else "Name it later").click()
    }

    @Test fun recordNameAndSave() {
        open(MainActivity::class.java)
        see("Connect Google Drive to send"); see("Recordings")
        shot("not-connected")
        recordOnce("sound", "Handover with Arjun")
        see("Saved on this phone"); see("Connect Google Drive")
        shot("saved")
        val session = store.read(store.sessions().single())
        assertEquals("Handover with Arjun", session.getString("name"))
        val item = store.read(File(store.sessions().single().parentFile, session.getString("finalJournal")))
        assertTrue(item.getBoolean("finalCopy")); assertTrue(item.getLong("durationMs") > 1500)
        // once Drive has it
        connected()
        store.write(File(store.sessions().single().parentFile, session.getString("finalJournal")), item.put("state", "uploaded"))
        see("Sent to your PC"); connected(); shot("sent")
        see("Record another").click(); see("Sound and video"); connected(); shot("ready")
    }

    @Test fun nameItLater() {
        open(MainActivity::class.java)
        recordOnce("later", null)
        see("Saved on this phone")
        assertTrue(store.read(store.sessions().single()).getString("name").startsWith("Recording "))
    }

    @Test fun aRecordingWithoutANameIsAskedForAgain() {
        open(MainActivity::class.java)
        press("Start recording"); see("You can turn the screen off."); Thread.sleep(2000)
        press("Stop recording"); see("What was this about?")
        open(RecordingsActivity::class.java)
        see("Tap to name it and send it").click()
        see("What was this about?")
    }

    @Test fun camera() {
        prefs.edit().putBoolean("videoMode", true).commit()
        open(MainActivity::class.java); Thread.sleep(2500); shot("camera")
        press("Start recording"); see("You can turn the screen off."); Thread.sleep(4000); shot("camera-recording")
        press("Stop recording"); see("What was this about?")
    }

    private fun made(title: String, hours: Long, minutes: Long, video: Boolean, state: String, pc: String) {
        val id = UUID.randomUUID().toString(); val at = Instant.now().minus(hours, ChronoUnit.HOURS)
        store.beginSession(id, video)
        val file = store.sessionFile(id); val name = "a.${if (video) "mp4" else "m4a"}"
        File(file.parentFile, name).writeBytes(ByteArray(10))
        val journal = File(file.parentFile, "a.queue.json")
        store.write(journal, JSONObject().put("sessionId", id).put("sequence", 2).put("mode", if (video) "audio_video" else "audio_only")
            .put("mediaFile", name).put("startedAt", at.toString()).put("durationMs", minutes * 60_000).put("recordingName", title)
            .put("finalCopy", true).put("state", state).put("pc", pc))
        store.write(file, store.read(file).put("state", "saved").put("name", title).put("finalJournal", journal.name))
        file.setLastModified(at.toEpochMilli())
    }
    @Test fun listAndSettings() {
        made("Firewall change review", 1, 45, true, "uploaded", "working")
        made("TLS certificate renewal KT", 5, 6, true, "uploaded", "ready")
        made("Jenkins build agent rebuild", 27, 25, true, "uploaded", "ready")
        made("Storage quote call", 50, 19, false, "ready", "")
        for (theme in listOf("light", "dark")) {
            prefs.edit().putString("theme", theme).commit()
            open(RecordingsActivity::class.java)
            see("Document ready"); see("The PC is working on it"); see("Waiting to be sent")
            shot("recordings-$theme")
            see("TLS certificate renewal KT").click(); see("Share a copy"); if (theme == "light") shot("recordings-open")
            connected()
            open(SettingsActivity::class.java); see("Send on Wi-Fi only"); shot("settings-$theme")
            open(MainActivity::class.java); see("Sound and video"); connected(); shot("ready-$theme")
        }
        prefs.edit().putString("theme", "dark").commit()
        press("Start recording"); see("You can turn the screen off."); Thread.sleep(2000); shot("recording-dark")
        press("Stop recording"); see("What was this about?")
    }
}
