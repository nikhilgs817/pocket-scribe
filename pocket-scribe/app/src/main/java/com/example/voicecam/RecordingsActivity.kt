package com.example.voicecam

import android.content.Intent
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.core.content.FileProvider
import com.google.android.gms.auth.api.identity.Identity
import com.google.android.gms.tasks.Tasks
import org.json.JSONObject
import java.io.File
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/** Every recording on this phone, and what has happened to it since. Tap one to play or share it. */
class RecordingsActivity : ComponentActivity() {
    private val background = Executors.newSingleThreadExecutor()
    private var open = ""
    override fun attachBaseContext(newBase: android.content.Context) { super.attachBaseContext(SimpleUi.themed(newBase)) }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState); open = savedInstanceState?.getString("open").orEmpty()
    }
    override fun onSaveInstanceState(outState: Bundle) { outState.putString("open", open); super.onSaveInstanceState(outState) }
    override fun onResume() { super.onResume(); showFiles(); askThePc() }
    override fun onDestroy() { background.shutdownNow(); super.onDestroy() }

    private fun showFiles() {
        fun d(value: Int) = SimpleUi.dp(this, value)
        val root = SimpleUi.screen(this)
        root.addView(SimpleUi.header(this, "Recordings", back = true).apply {
            addView(SimpleUi.iconButton(this@RecordingsActivity, R.drawable.ic_settings, "Settings") {
                startActivity(Intent(this@RecordingsActivity, SettingsActivity::class.java))
            }, LinearLayout.LayoutParams(d(46), d(46)))
        })
        val store = SegmentStore(this)
        var found = false
        fun row(id: String, title: String, status: String, color: Int, tap: () -> Unit): LinearLayout {
            found = true
            val box = SimpleUi.card(this).apply {
                isClickable = true; isFocusable = true; setOnClickListener { tap() }
                foreground = android.graphics.drawable.RippleDrawable(
                    android.content.res.ColorStateList.valueOf(if (SimpleUi.dark) 0x20FFFFFF else 0x14000000), null,
                    SimpleUi.rounded(this@RecordingsActivity, android.graphics.Color.WHITE, 22))
            }
            box.addView(SimpleUi.text(this, title, 17f, true))
            box.addView(SimpleUi.text(this, status, 14f).apply { setTextColor(color) })
            box.tag = id
            root.addView(box, LinearLayout.LayoutParams(-1, -2).apply { topMargin = d(10) })
            return box
        }
        for (sessionFile in store.sessions()) runCatching {
            val session = store.read(sessionFile)
            val id = session.getString("sessionId")
            when (session.optString("state")) {
                "awaiting_name", "save_failed" -> {
                    row(id, session.optString("name").ifBlank { "Recording without a name" }, "Tap to name it and send it", SimpleUi.RED_TEXT) {
                        startActivity(Intent(this, MainActivity::class.java).putExtra("nameSession", id)
                            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP))
                    }
                    return@runCatching
                }
                "finalizing" -> { row(id, session.optString("name"), "Saving", SimpleUi.WARN) {}; return@runCatching }
            }
            val journal = File(sessionFile.parentFile, session.optString("finalJournal").ifBlank { return@runCatching })
            if (!journal.exists()) return@runCatching
            val item = store.read(journal)
            val media = store.media(journal, item)
            val (status, color) = when {
                item.optString("state") == "ready" -> "Waiting to be sent" to SimpleUi.WARN
                item.optString("state") != "uploaded" -> "Only on this phone" to SimpleUi.RED_TEXT
                else -> when (item.optString("pc")) {
                    "ready" -> "Document ready" to SimpleUi.PASS
                    "working" -> "The PC is working on it" to SimpleUi.WARN
                    "stopped" -> "Stopped on the PC. Open it there" to SimpleUi.RED_TEXT
                    "waiting" -> "On the PC" to SimpleUi.MUTED
                    else -> "In Google Drive" to SimpleUi.MUTED
                }
            }
            val box = row(id, item.optString("recordingName", media.name), "$status, ${length(item.optLong("durationMs"))}", color) {
                open = if (open == id) "" else id; showFiles()
            }
            if (open == id) box.addView(details(item, media), LinearLayout.LayoutParams(-1, -2).apply { topMargin = d(8) })
        }
        if (!found) root.addView(SimpleUi.text(this, "Nothing recorded yet. Go back and press the red button.", 16f).apply {
            gravity = Gravity.CENTER; setPadding(d(20), d(64), d(20), 0)
        })
    }

    private fun details(item: JSONObject, media: File): View = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        fun d(value: Int) = SimpleUi.dp(this@RecordingsActivity, value)
        addView(SimpleUi.muted(this@RecordingsActivity, day(item.optString("startedAt")) +
            (if (item.optString("mode") == "audio_video") ", sound and video" else ", sound"), 14f))
        if (!media.exists()) {
            addView(SimpleUi.muted(this@RecordingsActivity, "The phone's copy was cleaned up. It is in Google Drive.", 14f)); return@apply
        }
        val uri = FileProvider.getUriForFile(this@RecordingsActivity, "$packageName.files", media)
        val mime = if (media.extension == "mp4") "video/mp4" else "audio/mp4"
        val actions = LinearLayout(this@RecordingsActivity).apply { clipToPadding = false; setPadding(0, d(10), 0, d(4)) }
        actions.addView(SimpleUi.quietButton(this@RecordingsActivity, "Play") {
            runCatching { startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri, mime).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)) }
                .onFailure { Toast.makeText(this@RecordingsActivity, "This phone has no app that plays it.", Toast.LENGTH_LONG).show() }
        }, LinearLayout.LayoutParams(-2, -2).apply { marginEnd = d(10) })
        actions.addView(SimpleUi.quietButton(this@RecordingsActivity, "Share a copy") {
            startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType(mime).putExtra(Intent.EXTRA_STREAM, uri)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Share the recording"))
        })
        addView(actions)
    }

    private fun length(ms: Long) = if (ms < 60_000) "${ms / 1000} s" else "${(ms + 30_000) / 60_000} min"
    private fun day(value: String): String = runCatching {
        val at = Instant.parse(value).atZone(ZoneId.systemDefault())
        val name = when (at.toLocalDate()) {
            LocalDate.now() -> "Today"; LocalDate.now().minusDays(1) -> "Yesterday"
            else -> at.format(DateTimeFormatter.ofPattern("MMM d"))
        }
        "$name, ${android.text.format.DateFormat.getTimeFormat(this).format(java.util.Date.from(at.toInstant()))}"
    }.getOrDefault("")

    /** Look in Drive for what the PC has written about the newest recordings. Quietly: without a network the list stays as it is. */
    private fun askThePc() {
        val account = getSharedPreferences("settings", 0).getString("account", "").orEmpty()
        if (account.isBlank()) return
        background.execute {
            runCatching {
                val store = SegmentStore(this)
                val waiting = store.entries().map { it to store.read(it) }.filter { (_, item) ->
                    item.optBoolean("finalCopy") && item.optString("state") == "uploaded" && item.optString("pc") != "ready" && item.has("sidecarDriveId")
                }.sortedByDescending { (_, item) -> item.optString("startedAt") }.take(15)
                if (waiting.isEmpty()) return@execute
                val auth = Tasks.await(Identity.getAuthorizationClient(this).authorize(UploadWorker.request(account)), 30, TimeUnit.SECONDS)
                val token = auth.accessToken
                if (auth.hasResolution() || token.isNullOrBlank()) return@execute
                val api = DriveApi(token, { Thread.currentThread().isInterrupted })
                var changed = false
                for ((file, item) in waiting) {
                    val state = api.pcState(item.getString("sidecarDriveId"))
                    if (state.isNotBlank() && state != item.optString("pc")) {
                        store.write(file, store.read(file).put("pc", state)); changed = true
                    }
                }
                if (changed) runOnUiThread { if (!isFinishing && !isDestroyed) showFiles() }
            }
        }
    }
}
