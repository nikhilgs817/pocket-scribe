package com.example.voicecam

import android.animation.ValueAnimator
import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.graphics.drawable.StateListDrawable
import android.view.Gravity
import android.view.View
import android.widget.*
import androidx.core.content.res.ResourcesCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat

/**
 * Small view kit shared by every screen. Colours follow the Pocket Scribe Desktop
 * tokens (static/app.css) so the phone and the PC look like one product, in light and dark.
 */
object SimpleUi {
    /** Set by [apply] from the activity's configuration (system setting or the in-app override). */
    var dark = false
        private set

    val PAPER get() = if (dark) Color.rgb(0x1c, 0x21, 0x29) else Color.rgb(0xe8, 0xec, 0xf2)
    val RAISE get() = if (dark) Color.rgb(0x26, 0x2d, 0x37) else Color.rgb(0xf3, 0xf5, 0xf9)
    val SUNK get() = if (dark) Color.rgb(0x19, 0x1d, 0x24) else Color.rgb(0xe1, 0xe6, 0xee)
    val INK get() = if (dark) Color.rgb(0xee, 0xf2, 0xf8) else Color.rgb(0x2a, 0x35, 0x49)
    val TEXT get() = if (dark) Color.rgb(0xc9, 0xd2, 0xe0) else Color.rgb(0x3d, 0x4b, 0x63)
    val MUTED get() = if (dark) Color.rgb(0x98, 0xa3, 0xb5) else Color.rgb(0x56, 0x63, 0x7a)
    val LINE get() = if (dark) Color.rgb(0x33, 0x3b, 0x47) else Color.rgb(0xcf, 0xd6, 0xe2)
    /** The main button. Coral, one in each group. */
    val RED = Color.rgb(0xd2, 0x3f, 0x35)
    val RED_TEXT get() = if (dark) Color.rgb(0xff, 0x8b, 0x80) else Color.rgb(0xa6, 0x2d, 0x24)
    val CORAL get() = if (dark) Color.rgb(0xef, 0x6a, 0x5d) else Color.rgb(0xe8, 0x59, 0x4c)
    val WAVE get() = if (dark) Color.rgb(0x9a, 0xa7, 0xbd) else Color.rgb(0x4a, 0x58, 0x73)
    /** A switch that is on, and nothing else. */
    val ON = Color.rgb(0xe6, 0x7e, 0x22)
    val PASS get() = if (dark) Color.rgb(0x3c, 0xc4, 0x8a) else Color.rgb(0x0d, 0x6b, 0x44)
    val WARN get() = if (dark) Color.rgb(0xe2, 0xb0, 0x4a) else Color.rgb(0x7a, 0x52, 0x00)

    fun regular(context: Context): Typeface = ResourcesCompat.getFont(context, R.font.red_hat_text_regular) ?: Typeface.DEFAULT
    fun semibold(context: Context): Typeface = ResourcesCompat.getFont(context, R.font.red_hat_text_bold) ?: Typeface.DEFAULT_BOLD
    fun display(context: Context): Typeface = ResourcesCompat.getFont(context, R.font.red_hat_display_bold) ?: Typeface.DEFAULT_BOLD

    /** False when the phone is set to remove animations. */
    fun moves() = ValueAnimator.areAnimatorsEnabled()

    fun dp(context: Context, value: Int) = (value * context.resources.displayMetrics.density).toInt()

    /** Applies the saved theme choice (system, light or dark). Call from attachBaseContext. */
    fun themed(base: Context): Context {
        val mode = base.getSharedPreferences("settings", 0).getString("theme", "system")
        if (mode != "light" && mode != "dark") return base
        val config = Configuration(base.resources.configuration)
        val night = if (mode == "dark") Configuration.UI_MODE_NIGHT_YES else Configuration.UI_MODE_NIGHT_NO
        config.uiMode = (config.uiMode and Configuration.UI_MODE_NIGHT_MASK.inv()) or night
        return base.createConfigurationContext(config)
    }

    /** Reads dark/light for this screen and colours the system bars to match. */
    @Suppress("DEPRECATION")
    fun apply(activity: Activity) {
        dark = (activity.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
        activity.window.statusBarColor = PAPER
        activity.window.navigationBarColor = PAPER
        activity.window.decorView.systemUiVisibility =
            if (dark) 0 else View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
    }

    fun screen(activity: Activity): LinearLayout {
        apply(activity)
        val scroll = ScrollView(activity).apply { isFillViewport = true; setBackgroundColor(PAPER) }
        val root = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            val padding = dp(activity, 20); setPadding(padding, dp(activity, 8), padding, dp(activity, 24))
        }
        scroll.addView(root, FrameLayout.LayoutParams(-1, -1))
        ViewCompat.setOnApplyWindowInsetsListener(scroll) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom); insets
        }
        activity.setContentView(scroll); ViewCompat.requestApplyInsets(scroll)
        return root
    }

    fun text(context: Context, label: String, size: Float = 16f, bold: Boolean = false) = TextView(context).apply {
        text = label; textSize = size; setTextColor(if (bold) INK else TEXT)
        typeface = if (bold) semibold(context) else regular(context)
        setLineSpacing(dp(context, 3).toFloat(), 1f)
    }

    fun muted(context: Context, label: String, size: Float = 13f) = text(context, label, size).apply { setTextColor(MUTED) }

    /** Heading above a group. */
    fun section(context: Context, label: String) = TextView(context).apply {
        text = label; textSize = 18f; setTextColor(INK); typeface = display(context)
        setPadding(dp(context, 4), dp(context, 20), 0, dp(context, 8))
    }

    fun rounded(context: Context, color: Int, radius: Int = 18, stroke: Int = 0) = GradientDrawable().apply {
        setColor(color); cornerRadius = dp(context, radius).toFloat()
        if (stroke != 0) setStroke(dp(context, 1), stroke)
    }

    /** A raised panel that groups related rows. */
    fun card(context: Context) = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        background = rounded(context, RAISE, 22, if (dark) LINE else 0)
        val pad = dp(context, 16); setPadding(pad, dp(context, 12), pad, dp(context, 12))
        elevation = dp(context, if (dark) 0 else 2).toFloat()
    }

    fun buttonBackground(context: Context, color: Int, stroke: Int = 0, radius: Int = 18): RippleDrawable {
        val ripple = if (dark) 0x30FFFFFF else 0x22000000
        return RippleDrawable(ColorStateList.valueOf(ripple), rounded(context, color, radius, stroke), null)
    }

    fun primaryButton(context: Context, label: String, onClick: () -> Unit) = Button(context).apply {
        text = label; textSize = 17f; isAllCaps = false; setTextColor(Color.WHITE)
        typeface = semibold(context); background = buttonBackground(context, RED, radius = 16)
        stateListAnimator = null
        minHeight = dp(context, 54); setPadding(dp(context, 16), dp(context, 12), dp(context, 16), dp(context, 12))
        setOnClickListener { onClick() }
    }

    fun quietButton(context: Context, label: String, onClick: () -> Unit) = Button(context).apply {
        text = label; textSize = 15f; isAllCaps = false; setTextColor(INK); typeface = semibold(context)
        stateListAnimator = null; elevation = dp(context, if (dark) 0 else 2).toFloat()
        minHeight = dp(context, 48); minimumHeight = dp(context, 48); minimumWidth = dp(context, 76)
        background = buttonBackground(context, RAISE, if (dark) LINE else 0, 14)
        setPadding(dp(context, 16), dp(context, 8), dp(context, 16), dp(context, 8))
        setOnClickListener { onClick() }
    }

    /** Icon button for a header, drawn as lines like the ones on the PC. */
    fun iconButton(context: Context, icon: Int, description: String, onClick: () -> Unit) = ImageButton(context).apply {
        setImageResource(icon); imageTintList = ColorStateList.valueOf(INK); contentDescription = description
        scaleType = ImageView.ScaleType.CENTER; stateListAnimator = null; elevation = dp(context, if (dark) 0 else 2).toFloat()
        background = buttonBackground(context, RAISE, if (dark) LINE else 0, 14)
        setOnClickListener { onClick() }
    }

    /** Text that acts: no box around it, underlined so it is recognised as a link. */
    fun link(context: Context, label: String, onClick: () -> Unit) = text(context, label, 15f, true).apply {
        paintFlags = paintFlags or Paint.UNDERLINE_TEXT_FLAG; gravity = Gravity.CENTER
        minHeight = dp(context, 48); setPadding(dp(context, 12), 0, dp(context, 12), 0)
        isClickable = true; isFocusable = true; setOnClickListener { onClick() }
    }

    /** Header row: back button (optional) and title. Add trailing buttons to the returned row. */
    fun header(activity: Activity, title: String, back: Boolean): LinearLayout {
        val row = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL; clipToPadding = false; setPadding(0, dp(activity, 10), 0, dp(activity, 10))
        }
        val size = dp(activity, 46)
        if (back) row.addView(iconButton(activity, R.drawable.ic_back, "Back") { activity.finish() },
            LinearLayout.LayoutParams(size, size).apply { marginEnd = dp(activity, 12) })
        row.addView(text(activity, title, 22f, true).apply { typeface = display(activity) }, LinearLayout.LayoutParams(0, -2, 1f))
        return row
    }

    /** Styles a RadioButton as one half of a segmented control: a raised pill when checked. */
    fun segment(context: Context, button: RadioButton) {
        button.buttonDrawable = null
        button.gravity = Gravity.CENTER
        button.typeface = semibold(context)
        button.background = StateListDrawable().apply {
            addState(intArrayOf(android.R.attr.state_checked), rounded(context, RAISE, 14, LINE))
            addState(intArrayOf(), rounded(context, Color.TRANSPARENT, 14))
        }
        button.setTextColor(ColorStateList(
            arrayOf(intArrayOf(-android.R.attr.state_enabled), intArrayOf(android.R.attr.state_checked), intArrayOf()),
            intArrayOf(LINE, RED_TEXT, MUTED)))
    }

    fun segmentGroup(context: Context) = RadioGroup(context).apply {
        orientation = RadioGroup.HORIZONTAL
        background = rounded(context, SUNK, 18)
        val pad = dp(context, 4); setPadding(pad, pad, pad, pad)
    }

    fun switchTint(view: Switch) {
        view.setTextColor(INK); view.typeface = regular(view.context)
        view.thumbTintList = ColorStateList(arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf()),
            intArrayOf(ON, if (dark) Color.rgb(0x9a, 0xa7, 0xbd) else Color.WHITE))
        view.trackTintList = ColorStateList(arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf()),
            intArrayOf((ON and 0x00FFFFFF) or 0x66000000, LINE))
    }

    /** The "i" sheet: how the phone and the desktop app work together. */
    fun showInfo(activity: Activity) {
        val pad = dp(activity, 24)
        val body = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(pad, dp(activity, 8), pad, 0) }
        fun step(n: String, title: String, detail: String) {
            val row = LinearLayout(activity).apply { setPadding(0, dp(activity, 8), 0, dp(activity, 8)) }
            row.addView(TextView(activity).apply {
                text = n; textSize = 14f; gravity = Gravity.CENTER; setTextColor(Color.WHITE); typeface = semibold(activity)
                background = GradientDrawable().apply { shape = GradientDrawable.OVAL; setColor(RED) }
            }, LinearLayout.LayoutParams(dp(activity, 28), dp(activity, 28)).apply { marginEnd = dp(activity, 14) })
            val col = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
            col.addView(text(activity, title, 16f, true)); col.addView(muted(activity, detail, 14f))
            row.addView(col, LinearLayout.LayoutParams(0, -2, 1f)); body.addView(row)
        }
        step("1", "Record here", "Lean the phone so the camera sees the shared screen, or record the sound only. You can turn the screen off.")
        step("2", "Name it", "It then goes to the Pocket Scribe folder in your own Google Drive.")
        step("3", "Open the PC app", "It picks the recording up and makes the transcript, screenshots, KT document and follow-up invite.")
        body.addView(muted(activity, "Recordings stay on this phone until Drive confirms the upload. Nothing is sent anywhere else.", 13f).apply {
            setPadding(0, dp(activity, 12), 0, 0)
        })
        val scroll = ScrollView(activity).apply { addView(body) }
        AlertDialog.Builder(activity).setTitle("How Pocket Scribe works").setView(scroll)
            .setPositiveButton("Got it", null).show()
    }
}
