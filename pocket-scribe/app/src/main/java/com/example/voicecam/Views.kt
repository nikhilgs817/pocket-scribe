package com.example.voicecam

import android.content.Context
import android.graphics.*
import android.os.SystemClock
import android.view.View
import kotlin.math.max

/** The app's own logo. The picture holds 30 frames side by side; they play while the app is recording. */
class LogoView(context: Context) : View(context) {
    private val strip = BitmapFactory.decodeResource(resources, R.drawable.logo_strip)
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val clip = Path()
    var playing = false
        set(value) { if (field != value) { field = value; invalidate() } }
    init { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO }
    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        clip.reset(); clip.addRoundRect(0f, 0f, w.toFloat(), h.toFloat(), w * .27f, w * .27f, Path.Direction.CW)
    }
    override fun onDraw(canvas: Canvas) {
        val side = strip.height; val frames = strip.width / side
        val moving = playing && SimpleUi.moves()
        val frame = if (moving) (SystemClock.uptimeMillis() / 90 % frames).toInt() else 0
        canvas.clipPath(clip)
        canvas.drawBitmap(strip, Rect(frame * side, 0, (frame + 1) * side, side), Rect(0, 0, width, height), paint)
        if (moving) postInvalidateDelayed(90)
    }
}

/** Bars that move with the sound the microphone really hears. The newest sound is in the middle. */
class WaveView(context: Context) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val half = FloatArray(10)
    private val shown = FloatArray(10)
    private var last = 0L
    init { contentDescription = "Sound level" }
    override fun onDraw(canvas: Canvas) {
        val live = RecordingService.active && !RecordingService.isVideo
        val now = SystemClock.uptimeMillis()
        if (live && now - last > 90) {
            for (i in half.size - 1 downTo 1) half[i] = half[i - 1] * .96f
            // quiet speech is only a few percent of full scale, so the root makes it visible
            half[0] = kotlin.math.sqrt((RecordingService.audioLevel / 32767f).coerceIn(0f, 1f)); last = now
        } else if (!live) half.fill(0f)
        paint.color = if (live) SimpleUi.CORAL else SimpleUi.WAVE
        val count = half.size * 2 - 1
        val step = width * .78f / count; val bar = step * .5f
        val full = minOf(height * .7f, 190 * resources.displayMetrics.density)
        var moving = false
        for (i in half.indices) {
            val gap = half[i] - shown[i]
            shown[i] = if (SimpleUi.moves()) shown[i] + gap * .35f else half[i]
            if (kotlin.math.abs(gap) > .004f) moving = true
        }
        for (n in 0 until count) {
            val i = kotlin.math.abs(n - (half.size - 1))
            val rest = .10f + .16f * REST[i]
            val tall = full * max(rest, shown[i] * (1f - i * .035f))
            val x = width * .11f + step * n + (step - bar) / 2
            canvas.drawRoundRect(x, (height - tall) / 2, x + bar, (height + tall) / 2, bar / 2, bar / 2, paint)
        }
        if (live || moving) postInvalidateDelayed(33)
    }
    companion object { private val REST = floatArrayOf(1f, .72f, .9f, .5f, .7f, .35f, .55f, .2f, .3f, .1f) }
}

/** The one button: a red dot that becomes a square while it records. */
class RecordButton(context: Context) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private var square = 0f
    var recording = false
        set(value) {
            if (field == value) return
            field = value; contentDescription = if (value) "Stop recording" else "Start recording"
            android.animation.ValueAnimator.ofFloat(square, if (value) 1f else 0f).apply {
                duration = 240; interpolator = android.view.animation.DecelerateInterpolator(2f)
                addUpdateListener { square = it.animatedValue as Float; invalidate() }
            }.start()
        }
    init {
        isClickable = true; isFocusable = true; contentDescription = "Start recording"
        background = SimpleUi.buttonBackground(context, SimpleUi.RAISE, if (SimpleUi.dark) SimpleUi.LINE else 0, 46)
        elevation = SimpleUi.dp(context, 6).toFloat()
    }
    override fun getAccessibilityClassName(): CharSequence = "android.widget.Button"
    override fun drawableStateChanged() {
        super.drawableStateChanged()
        val size = if (isPressed) .94f else 1f
        animate().scaleX(size).scaleY(size).setDuration(if (SimpleUi.moves()) 140 else 0).start()
        alpha = if (isEnabled) 1f else .5f
    }
    override fun onDraw(canvas: Canvas) {
        val side = width * (.74f - .31f * square)
        val radius = side / 2 * (1 - square) + side * .22f * square
        paint.color = SimpleUi.RED
        canvas.drawRoundRect((width - side) / 2, (height - side) / 2, (width + side) / 2, (height + side) / 2, radius, radius, paint)
    }
}
