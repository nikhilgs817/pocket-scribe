package com.example.voicecam

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Paint
import android.os.*
import android.view.*
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale
import java.util.concurrent.Executors

class MainActivity : ComponentActivity() {
    private val prefs by lazy { getSharedPreferences("settings", 0) }
    private val main = Handler(Looper.getMainLooper())
    private val reader = Executors.newSingleThreadExecutor()
    private lateinit var previewView: PreviewView
    private lateinit var wave: WaveView
    private lateinit var logo: LogoView
    private lateinit var previewMessage: TextView
    private lateinit var recBadge: TextView
    private lateinit var recordingsLink: Button
    private lateinit var recordPanel: LinearLayout
    private lateinit var namePanel: LinearLayout
    private lateinit var sentPanel: LinearLayout
    private lateinit var timer: TextView
    private lateinit var modes: RadioGroup
    private lateinit var screenOff: TextView
    private lateinit var note: TextView
    private lateinit var action: RecordButton
    private lateinit var nameInput: EditText
    private lateinit var nameNote: TextView
    private lateinit var sentTitle: TextView
    private lateinit var sentText: TextView
    private lateinit var sentAction: Button
    private lateinit var audio: RadioButton
    private lateinit var video: RadioButton
    private var provider: ProcessCameraProvider? = null
    private var idlePreview: Preview? = null
    private var previewLoading = false
    private var previewGeneration = 0
    private var servicePreviewAttached = false
    private var pendingCommand = ""
    private var pendingSince = 0L
    private var selectedVideo = true
    private var visible = false
    private var pendingRead = false
    private var lastRead = 0L
    private var finalSyncState = ""
    private var saving = false
    private var saveFailed = ""
    /** The recording whose name is being asked for, and the one that was just saved. */
    private var namingSession = ""
    private var sentSession = ""
    private var restoredName = ""
    private var restoredSession = ""
    private var themeAtCreate = ""
    private fun TextView.show(value: String) { if (text.toString() != value) text = value }
    private val refresh = object : Runnable {
        override fun run() {
            render()
            if (!pendingRead && SystemClock.elapsedRealtime() - lastRead > 1000) {
                pendingRead = true
                reader.execute {
                    val store = SegmentStore(this@MainActivity)
                    val sessions = store.sessions().mapNotNull { file ->
                        runCatching { file to store.read(file) }.getOrNull()
                    }
                    val sent = sentSession.takeIf { it.isNotBlank() }?.let { id ->
                        sessions.firstOrNull { (_, session) -> session.optString("sessionId") == id }
                    }
                    val syncState = sent?.let { (file, session) ->
                        if (session.optString("state") != "saved") session.optString("state")
                        else runCatching { store.read(java.io.File(file.parentFile, session.getString("finalJournal"))).optString("state") }
                            .getOrDefault("")
                    }.orEmpty()
                    val waiting = store.pendingNames().firstOrNull()?.let { store.read(it) }
                    val unnamed = waiting?.optString("sessionId").orEmpty()
                    val failure = waiting?.takeIf { it.optString("state") == "save_failed" }?.optString("saveError").orEmpty()
                    val inProgress = sessions.any { (_, session) -> session.optString("state") == "finalizing" }
                    main.post {
                        pendingRead = false; lastRead = SystemClock.elapsedRealtime()
                        finalSyncState = syncState; saving = inProgress; saveFailed = failure
                        if (visible) {
                            if (!RecordingService.active && unnamed.isNotBlank()) askName(unnamed)
                            render()
                        }
                    }
                }
            }
            main.postDelayed(this, 250)
        }
    }
    private val previewPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { configurePreview() }
    private val recordingPermissions = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        if (canRecord()) begin() else toast("Allow microphone${if (selectedVideo) " and camera" else ""} access to record.")
    }
    override fun attachBaseContext(newBase: android.content.Context) { super.attachBaseContext(SimpleUi.themed(newBase)) }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (!RecordingService.active) SegmentStore(this).recoverAbandoned()
        restoredName = savedInstanceState?.getString("nameText").orEmpty()
        restoredSession = savedInstanceState?.getString("nameSession").orEmpty()
        selectedVideo = if (RecordingService.active) RecordingService.isVideo else prefs.getBoolean("videoMode", true)
        SimpleUi.apply(this)
        themeAtCreate = prefs.getString("theme", "system").orEmpty()
        sentSession = savedInstanceState?.getString("sentSession").orEmpty()
        fun d(value: Int) = SimpleUi.dp(this, value)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setBackgroundColor(SimpleUi.PAPER); clipToPadding = false; clipChildren = false
        }
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.ime() or WindowInsetsCompat.Type.displayCutout())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom); insets
        }
        val bar = SimpleUi.header(this, "Pocket Scribe", back = false).apply { setPadding(d(16), d(12), d(16), d(12)) }
        logo = LogoView(this)
        bar.addView(logo, 0, LinearLayout.LayoutParams(d(40), d(40)).apply { marginEnd = d(12) })
        recBadge = SimpleUi.text(this, "●  REC", 15f, true).apply { setTextColor(SimpleUi.RED_TEXT) }
        bar.addView(recBadge, LinearLayout.LayoutParams(-2, d(46)))
        recBadge.gravity = Gravity.CENTER
        recordingsLink = SimpleUi.quietButton(this, "Recordings") { startActivity(Intent(this, RecordingsActivity::class.java)) }
        bar.addView(recordingsLink, LinearLayout.LayoutParams(-2, d(46)))
        root.addView(bar, LinearLayout.LayoutParams(-1, -2))

        val top = FrameLayout(this).apply { clipToOutline = true; background = SimpleUi.rounded(this@MainActivity, SimpleUi.SUNK, 24) }
        val landscape = resources.configuration.orientation == android.content.res.Configuration.ORIENTATION_LANDSCAPE
        // lying on its side the phone is wide and low, so the picture and the button sit beside each other
        val body = if (!landscape) root else LinearLayout(this).also { root.addView(it, LinearLayout.LayoutParams(-1, 0, 1f)) }
        body.addView(top, if (landscape) LinearLayout.LayoutParams(0, -1, 1f).apply { setMargins(d(14), 0, 0, d(14)) }
            else LinearLayout.LayoutParams(-1, 0, 1f).apply { setMargins(d(14), 0, d(14), 0) })
        previewView = PreviewView(this).apply {
            implementationMode = PreviewView.ImplementationMode.COMPATIBLE
            scaleType = PreviewView.ScaleType.FILL_CENTER; setBackgroundColor(SimpleUi.SUNK)
        }
        top.addView(previewView, FrameLayout.LayoutParams(-1, -1))
        wave = WaveView(this)
        top.addView(wave, FrameLayout.LayoutParams(-1, -1))
        previewMessage = SimpleUi.text(this, "Show the camera", 16f, true).apply {
            gravity = Gravity.CENTER; isClickable = true; isFocusable = true
            setOnClickListener { if (!hasCamera()) previewPermission.launch(Manifest.permission.CAMERA) else configurePreview() }
        }
        top.addView(previewMessage, FrameLayout.LayoutParams(-1, -1))

        val scroll = ScrollView(this).apply { isFillViewport = true; clipChildren = false }
        body.addView(scroll, if (landscape) LinearLayout.LayoutParams(0, -1, 1f) else LinearLayout.LayoutParams(-1, -2))
        val panels = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; clipChildren = false; clipToPadding = false
            setPadding(d(18), d(14), d(18), d(18))
        }
        scroll.addView(panels, FrameLayout.LayoutParams(-1, -2))
        fun panel() = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER_HORIZONTAL; clipChildren = false; clipToPadding = false
        }.also { panels.addView(it, LinearLayout.LayoutParams(-1, -2)) }

        recordPanel = panel()
        timer = SimpleUi.text(this, "00:00", 46f, true).apply { gravity = Gravity.CENTER; fontFeatureSettings = "tnum" }
        recordPanel.addView(timer)
        modes = SimpleUi.segmentGroup(this)
        audio = RadioButton(this).apply { id = View.generateViewId(); text = "Sound" }
        video = RadioButton(this).apply { id = View.generateViewId(); text = "Sound and video" }
        listOf(audio, video).forEach {
            it.textSize = 15f; SimpleUi.segment(this, it)
            modes.addView(it, RadioGroup.LayoutParams(0, d(46), 1f))
        }
        recordPanel.addView(modes, LinearLayout.LayoutParams(-1, -2).apply { topMargin = d(8) })
        modes.check(if (selectedVideo) video.id else audio.id)
        modes.setOnCheckedChangeListener { _, id ->
            selectedVideo = id == video.id; prefs.edit().putBoolean("videoMode", selectedVideo).apply()
            stopIdlePreview(); configurePreview(); render()
        }
        screenOff = SimpleUi.text(this, "You can turn the screen off.", 16f).apply { gravity = Gravity.CENTER }
        recordPanel.addView(screenOff, LinearLayout.LayoutParams(-1, d(54)).apply { topMargin = d(8) })
        action = RecordButton(this).apply { setOnClickListener { if (RecordingService.active) stop() else requestStart() } }
        recordPanel.addView(action, LinearLayout.LayoutParams(d(92), d(92)).apply { topMargin = d(16); bottomMargin = d(8) })
        note = SimpleUi.muted(this, "", 14f).apply {
            gravity = Gravity.CENTER; minHeight = d(48)
            setOnClickListener { if (driveNeedsYou()) openSettings() }
        }
        recordPanel.addView(note, LinearLayout.LayoutParams(-1, -2))

        namePanel = panel()
        val question = SimpleUi.text(this, "What was this about?", 20f, true).apply { typeface = SimpleUi.display(this@MainActivity) }
        namePanel.addView(question, LinearLayout.LayoutParams(-1, -2))
        nameInput = EditText(this).apply {
            id = View.generateViewId(); setSingleLine(); textSize = 17f; typeface = SimpleUi.regular(this@MainActivity); setTextColor(SimpleUi.INK)
            filters = arrayOf(android.text.InputFilter.LengthFilter(100)); setSelectAllOnFocus(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
            imeOptions = android.view.inputmethod.EditorInfo.IME_ACTION_DONE
            background = SimpleUi.rounded(this@MainActivity, SimpleUi.SUNK, 14, SimpleUi.LINE); setPadding(d(16), d(14), d(16), d(14))
            setOnEditorActionListener { _, _, _ -> save(text.toString()); true }
        }
        question.labelFor = nameInput.id
        namePanel.addView(nameInput, LinearLayout.LayoutParams(-1, -2).apply { topMargin = d(10) })
        nameNote = SimpleUi.muted(this, "", 14f)
        namePanel.addView(nameNote, LinearLayout.LayoutParams(-1, -2).apply { topMargin = d(8); bottomMargin = d(14) })
        namePanel.addView(SimpleUi.primaryButton(this, "Save and send to the PC") { save(nameInput.text.toString()) }, LinearLayout.LayoutParams(-1, -2))
        namePanel.addView(SimpleUi.link(this, "Name it later") { save(suggestedName) }, LinearLayout.LayoutParams(-2, -2).apply { topMargin = d(4) })

        sentPanel = panel()
        sentTitle = SimpleUi.text(this, "", 22f, true).apply { gravity = Gravity.CENTER; typeface = SimpleUi.display(this@MainActivity) }
        sentPanel.addView(sentTitle, LinearLayout.LayoutParams(-1, -2))
        sentText = SimpleUi.text(this, "", 16f).apply { gravity = Gravity.CENTER }
        sentPanel.addView(sentText, LinearLayout.LayoutParams(-1, -2).apply { topMargin = d(6); bottomMargin = d(16) })
        sentAction = SimpleUi.primaryButton(this, "") {
            if (driveNeedsYou()) openSettings() else startActivity(Intent(this, RecordingsActivity::class.java))
        }
        sentPanel.addView(sentAction, LinearLayout.LayoutParams(-1, -2))
        sentPanel.addView(SimpleUi.link(this, "Record another") { sentSession = ""; finalSyncState = ""; render() }, LinearLayout.LayoutParams(-2, -2).apply { topMargin = d(4) })
        setContentView(root); ViewCompat.requestApplyInsets(root)
        if (restoredSession.isNotBlank()) askName(restoredSession)
    }
    private fun driveNeedsYou() = prefs.getString("account", "").isNullOrBlank() || prefs.getString("backupState", "") == "attention"
    private fun swap(show: LinearLayout) {
        for (panel in listOf(recordPanel, namePanel, sentPanel)) {
            val wanted = panel === show
            if (wanted == (panel.visibility == View.VISIBLE)) continue
            panel.visibility = if (wanted) View.VISIBLE else View.GONE
            if (wanted && SimpleUi.moves()) {
                panel.alpha = 0f; panel.translationY = SimpleUi.dp(this, 14).toFloat()
                panel.animate().alpha(1f).translationY(0f).setDuration(240).setInterpolator(android.view.animation.DecelerateInterpolator(2f)).start()
            }
        }
    }
    private fun render() {
        val active = RecordingService.active
        if ((pendingCommand == "start" && (active || RecordingService.lastStartRequest >= pendingSince)) ||
            (pendingCommand == "stop" && !active)) pendingCommand = ""
        if (pendingCommand.isNotEmpty() && SystemClock.elapsedRealtime() - pendingSince > 15_000) pendingCommand = ""
        val stopping = pendingCommand == "stop" || RecordingService.phase == "stopping"
        val preparing = pendingCommand == "start" || RecordingService.phase == "preparing"
        val live = active || preparing || stopping
        val elapsed = when {
            active && RecordingService.sessionStarted > 0 -> SystemClock.elapsedRealtime() - RecordingService.sessionStarted
            stopping || namingSession.isNotBlank() -> RecordingService.lastSessionDuration
            else -> 0L
        }
        timer.show(clock(elapsed))
        swap(when { live -> recordPanel; namingSession.isNotBlank() -> namePanel; sentSession.isNotBlank() -> sentPanel; else -> recordPanel })
        logo.playing = active; wave.postInvalidateOnAnimation()
        recBadge.visibility = if (live) View.VISIBLE else View.GONE
        recordingsLink.visibility = if (live) View.GONE else View.VISIBLE
        modes.visibility = if (live) View.GONE else View.VISIBLE
        screenOff.visibility = if (live) View.VISIBLE else View.GONE
        screenOff.show(when { stopping -> "Saving"; preparing && !active -> "Starting"; else -> "You can turn the screen off." })
        action.recording = active || preparing
        action.isEnabled = !stopping && !preparing && !(saving && !active)
        val connected = !prefs.getString("account", "").isNullOrBlank()
        note.show(when {
            live -> "Saved every two minutes"
            !connected -> "Connect Google Drive to send recordings to the PC"
            prefs.getString("backupState", "") == "attention" -> "Google Drive needs you. Recordings are safe on this phone"
            else -> "Goes to your Google Drive when you stop"
        })
        val ask = !live && driveNeedsYou()
        note.isClickable = ask
        note.paintFlags = if (ask) note.paintFlags or Paint.UNDERLINE_TEXT_FLAG else note.paintFlags and Paint.UNDERLINE_TEXT_FLAG.inv()
        if (namingSession.isNotBlank()) nameNote.show(when {
            saveFailed.isNotBlank() -> saveFailed
            RecordingService.lastSessionDuration > 0 -> "${clock(RecordingService.lastSessionDuration)} saved on the phone. You can also rename it on the PC."
            else -> "Saved on the phone. You can also rename it on the PC."
        })
        if (sentSession.isNotBlank()) {
            val needs = driveNeedsYou()
            sentTitle.show(when { finalSyncState == "uploaded" -> "Sent to your PC"; finalSyncState == "ready" && !needs -> "On its way to your PC"; finalSyncState == "ready" -> "Saved on this phone"; else -> "Saving" })
            sentText.show(when {
                finalSyncState == "uploaded" -> "It starts by itself there. The document comes back to your Drive."
                finalSyncState == "ready" && !connected -> "Connect Google Drive once, and it goes to the PC."
                finalSyncState == "ready" && needs -> "Google Drive needs you before it can be sent."
                finalSyncState == "ready" && prefs.getBoolean("wifiOnly", true) -> "It is sent as soon as there is Wi-Fi. You can close the app."
                finalSyncState == "ready" -> "You can close the app."
                else -> "Putting the parts together."
            })
            sentAction.show(if (needs) (if (connected) "Look at Google Drive" else "Connect Google Drive") else "See your recordings")
        }
        wave.visibility = if (selectedVideo) View.GONE else View.VISIBLE
        previewView.visibility = if (selectedVideo) View.VISIBLE else View.GONE
        if (selectedVideo && active && !RecordingService.previewAvailable) {
            previewMessage.show("This phone can't show the picture while it records"); previewMessage.visibility = View.VISIBLE
        }
        configurePreview()
    }
    private fun clock(ms: Long): String {
        val sec = ms.coerceAtLeast(0) / 1000
        return if (sec >= 3600) String.format(Locale.US, "%d:%02d:%02d", sec / 3600, sec / 60 % 60, sec % 60)
            else String.format(Locale.US, "%02d:%02d", sec / 60, sec % 60)
    }
    private fun configurePreview() {
        if (!::previewView.isInitialized || !visible) return
        if (!selectedVideo) { stopIdlePreview(); previewMessage.visibility = View.GONE; return }
        if (!hasCamera()) { previewMessage.show("Show the camera"); previewMessage.visibility = View.VISIBLE; return }
        if (RecordingService.active || pendingCommand == "start") {
            stopIdlePreview()
            if (!servicePreviewAttached) { RecordingService.attachPreview(previewView.surfaceProvider); servicePreviewAttached = true }
            previewMessage.visibility = if (RecordingService.previewAvailable) View.GONE else View.VISIBLE
            return
        }
        if (servicePreviewAttached) { RecordingService.attachPreview(null); servicePreviewAttached = false }
        if (idlePreview != null || previewLoading) return
        previewMessage.show("Starting the camera"); previewMessage.visibility = View.VISIBLE
        previewLoading = true; val generation = ++previewGeneration
        val future = ProcessCameraProvider.getInstance(this)
        future.addListener({
            if (generation != previewGeneration) return@addListener
            previewLoading = false
            if (!visible || !selectedVideo || RecordingService.active || pendingCommand.isNotEmpty()) return@addListener
            try {
                provider = future.get()
                idlePreview = Preview.Builder().setTargetAspectRatio(androidx.camera.core.AspectRatio.RATIO_16_9)
                    .build().also { it.setSurfaceProvider(previewView.surfaceProvider) }
                provider!!.bindToLifecycle(this, CameraSelector.DEFAULT_BACK_CAMERA, idlePreview!!)
                previewMessage.visibility = View.GONE
            } catch (_: Exception) {
                idlePreview = null; previewMessage.show("Camera unavailable"); previewMessage.visibility = View.VISIBLE
            }
        }, ContextCompat.getMainExecutor(this))
    }
    private fun stopIdlePreview() {
        previewGeneration++; previewLoading = false
        idlePreview?.let { provider?.unbind(it) }; idlePreview = null
    }
    private fun hasCamera() = ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
    private fun canRecord() = ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED && (!selectedVideo || hasCamera())
    private fun requestStart() {
        val request = mutableListOf(Manifest.permission.RECORD_AUDIO)
        if (selectedVideo) request.add(Manifest.permission.CAMERA)
        if (Build.VERSION.SDK_INT >= 33) request.add(Manifest.permission.POST_NOTIFICATIONS)
        val missing = request.filter { ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isEmpty()) begin() else recordingPermissions.launch(missing.toTypedArray())
    }
    private fun begin() {
        if (RecordingService.active) return
        stopIdlePreview(); sentSession = ""; finalSyncState = ""
        if (selectedVideo) { RecordingService.attachPreview(previewView.surfaceProvider); servicePreviewAttached = true }
        try {
            pendingCommand = "start"; pendingSince = SystemClock.elapsedRealtime()
            ContextCompat.startForegroundService(this, Intent(this, RecordingService::class.java).setAction(RecordingService.START).putExtra("video", selectedVideo))
        } catch (_: Exception) { pendingCommand = ""; toast("Couldn't start recording. Please try again.") }
        render()
    }
    private fun stop() {
        pendingCommand = "stop"; pendingSince = SystemClock.elapsedRealtime(); lastRead = 0
        startService(Intent(this, RecordingService::class.java).setAction(RecordingService.STOP)); render()
    }
    private var suggestedName = ""
    /** Ask in place, under the picture, so nothing covers the screen. */
    private fun askName(id: String) {
        if (namingSession == id || RecordingService.active) return
        val store = SegmentStore(this)
        val session = runCatching { store.read(store.sessionFile(id)) }.getOrNull() ?: return
        if (session.optString("state") !in listOf("awaiting_name", "save_failed")) return
        namingSession = id; sentSession = ""
        val started = runCatching { java.time.Instant.parse(session.getString("startedAt")).atZone(java.time.ZoneId.systemDefault()).toLocalDateTime() }
            .getOrDefault(LocalDateTime.now())
        suggestedName = "Recording " + started.format(DateTimeFormatter.ofPattern("MMM d, HH.mm"))
        nameInput.setText(if (restoredSession == id && restoredName.isNotBlank()) restoredName else session.optString("name").ifBlank { suggestedName })
        render()
    }
    private fun save(typed: String) {
        val id = namingSession.ifBlank { return }
        FinalizeWorker.save(this, id, typed.trim().ifBlank { suggestedName })
        (getSystemService(INPUT_METHOD_SERVICE) as android.view.inputmethod.InputMethodManager).hideSoftInputFromWindow(nameInput.windowToken, 0)
        nameInput.clearFocus()
        saving = true; namingSession = ""; restoredSession = ""; restoredName = ""; saveFailed = ""
        sentSession = id; finalSyncState = ""; lastRead = 0; render()
    }
    private fun openSettings() { startActivity(Intent(this, SettingsActivity::class.java)) }
    private fun toast(value: String) { Toast.makeText(this, value, Toast.LENGTH_LONG).show() }
    override fun onResume() {
        super.onResume()
        if (prefs.getString("theme", "system").orEmpty() != themeAtCreate) { recreate(); return }
        SimpleUi.apply(this); visible = true
        intent.getStringExtra("nameSession")?.let { intent.removeExtra("nameSession"); namingSession = ""; askName(it) }
        main.removeCallbacks(refresh); refresh.run()
    }
    override fun onPause() {
        visible = false; main.removeCallbacks(refresh); stopIdlePreview()
        RecordingService.attachPreview(null); servicePreviewAttached = false
        super.onPause()
    }
    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString("nameSession", namingSession); outState.putString("nameText", nameInput.text.toString())
        outState.putString("sentSession", sentSession)
        super.onSaveInstanceState(outState)
    }
    override fun onDestroy() { reader.shutdown(); main.removeCallbacksAndMessages(null); super.onDestroy() }
}
