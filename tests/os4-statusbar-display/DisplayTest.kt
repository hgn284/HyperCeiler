// SPDX-License-Identifier: AGPL-3.0-or-later
import android.graphics.*
import android.view.View
import android.widget.TextView
import com.sevtinge.hyperceiler.libhook.rules.systemui.statusbar.battery.BatteryDisplayOS4
import com.sevtinge.hyperceiler.libhook.rules.systemui.statusbar.clock.ClockSlotsOS4
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.*

private class Hollow {
    val textPaint = Paint(17f)
    val hollowTextPaint = Paint(13f)
    fun onDraw(canvas: Canvas) {}
}
private class Icon {
    var mCharging = true
    var mQuickCharging = true
    fun onDarkChangeInternal() {}
    fun clearTint() {}
}
private class Meter : View() {
    val mBatteryDigitalView = View(4, 28).also { it.parent = this }
    val mBatteryPercentContainer = View(30, 69).also { it.parent = this }
    val mBatteryPercentView = TextView()
    val mBatteryPercentMarkView = TextView()
    val mBatteryChargingView = View()
    val mBatteryIconView = Icon()
    val mHollowBatteryIconView = Hollow()
    var mBatteryStyle = 3
    fun onLayout(changed: Boolean, left: Int, top: Int, right: Int, bottom: Int) {}
    fun onBatteryStyleChanged(style: Int) {}
    fun onChanged(enabled: Boolean) {}
    fun updateChargeAndText() {}
    fun updateAll() {}
    fun emit(name: String, skipped: Boolean = false, failed: Boolean = false) =
        after.getValue(name)(Param(this, skipped, failed))
}

private fun testExternalText() {
    val meter = Meter()
    val number = meter.mBatteryPercentView
    val symbol = meter.mBatteryPercentMarkView
    val style = BatteryDisplayOS4.TextStyle(15f, 9f, true, false, 4, 6, 10, 27)
    BatteryDisplayOS4.installText(Meter::class.java, style) { throw it }
    symbol.paddingTop = 7
    meter.emit("updateAll", failed = true)
    check(number.size == 10f && symbol.paddingTop == 7)
    meter.mBatteryStyle = 1
    meter.mBatteryPercentContainer.visibility = View.GONE
    repeat(5) { meter.emit("updateAll") }
    check(meter.mBatteryPercentContainer.visibility == View.GONE)
    check(number.size == 15f && symbol.size == 9f)
    check(number.paddingStart == 6 && number.paddingTop == -3 && number.paddingEnd == 0)
    check(symbol.paddingTop == 7 && symbol.paddingEnd == 9)
    check(number.typeface === Typeface.DEFAULT_BOLD)
    meter.mBatteryStyle = 3
    number.typeface = null
    meter.emit("onChanged")
    check(number.typeface === Typeface.DEFAULT_BOLD)

    for (hideMark in listOf(false, true)) {
        after.clear()
        val next = BatteryDisplayOS4.TextStyle(7.5f, 7.5f, false, hideMark, 0, 4, 12, 13)
        if (hideMark) BatteryDisplayOS4.installVisibility(Meter::class.java, false, false, true, false) { throw it }
        BatteryDisplayOS4.installText(Meter::class.java, next) { throw it }
        val fresh = Meter()
        fresh.mBatteryPercentMarkView.paddingTop = 11
        fresh.emit("updateAll")
        check(fresh.mBatteryPercentView.size == 10f && fresh.mBatteryPercentView.typeface == null)
        check(fresh.mBatteryPercentView.paddingEnd == if (hideMark) 6 else 0)
        check(fresh.mBatteryPercentMarkView.paddingTop == if (hideMark) 11 else 0)
        check(fresh.mBatteryPercentMarkView.visibility == if (hideMark) View.GONE else View.VISIBLE)
    }
    after.clear()
    println("PASS external digits and mark sizes, independent offsets, OEM padding, bold renewal and hidden mark")
}

fun main() {
    testExternalText()
    check(ClockSlotsOS4.resolve("keyguard_clock") == null)
    check(ClockSlotsOS4.resolve("unknown") == null)
    check(ClockSlotsOS4.resolve("horizontal_date_time") == "date_time")
    for (name in listOf("clock", "big_time", "date_time", "pad_clock", "horizontal_time"))
        check(ClockSlotsOS4.resolve(name) == name)
    BatteryDisplayOS4.installSwap(Meter::class.java)
    val meter = Meter()
    val icon = meter.mBatteryDigitalView
    val text = meter.mBatteryPercentContainer
    meter.emit("onLayout", skipped = true)
    meter.emit("onLayout", failed = true)
    for (style in 0..2) {
        meter.mBatteryStyle = style
        meter.emit("onLayout")
    }
    meter.mBatteryStyle = 3
    text.visibility = View.GONE
    meter.emit("onLayout")
    check(icon.left == 4 && text.right == 69)
    text.visibility = View.VISIBLE
    repeat(2) { meter.emit("onLayout") }
    check(icon.left == 45 && icon.right == 69 && text.left == 4 && text.right == 43)
    meter.layoutDirection = View.LAYOUT_DIRECTION_RTL
    repeat(2) { meter.emit("onLayout") }
    check(icon.left == 4 && icon.right == 28 && text.left == 30 && text.right == 69)
    println("PASS clock slots, external battery placement, RTL, repeated layout and hidden/inner styles")

    fun install(icon: Boolean = false, percent: Boolean = false, mark: Boolean = false, charging: Boolean = false) {
        intercept.clear()
        BatteryDisplayOS4.installVisibility(Meter::class.java, icon, percent, mark, charging) { throw it }
    }
    install(mark = true)
    meter.emit("updateAll")
    check(meter.mBatteryPercentMarkView.visibility == View.GONE && text.visibility == View.VISIBLE)
    check(intercept.isEmpty())
    install(percent = true, charging = true)
    meter.emit("updateChargeAndText")
    check(text.visibility == View.GONE && meter.mBatteryChargingView.visibility == View.GONE)
    check(icon.visibility == View.VISIBLE)
    val hollow = meter.mHollowBatteryIconView
    val inner = meter.mBatteryIconView
    val failure = Exception("draw")
    for (throws in listOf(false, true)) {
        val drawn = runCatching {
            intercept.getValue("onDraw")(Chain(hollow) {
                check(hollow.textPaint.textSize == 0f && hollow.hollowTextPaint.textSize == 0f)
                if (throws) throw failure
                123
            })
        }
        check(if (throws) drawn.exceptionOrNull() === failure else drawn.getOrNull() == 123)
        check(hollow.textPaint.textSize == 17f && hollow.hollowTextPaint.textSize == 13f)
        for (method in listOf("clearTint", "onDarkChangeInternal")) {
            val tinted = runCatching {
                intercept.getValue(method)(Chain(inner) {
                    check(!inner.mCharging && !inner.mQuickCharging)
                    if (throws) throw failure
                    456
                })
            }
            check(if (throws) tinted.exceptionOrNull() === failure else tinted.getOrNull() == 456)
            check(inner.mCharging && inner.mQuickCharging)
        }
    }
    install(icon = true)
    meter.emit("onBatteryStyleChanged")
    check(icon.visibility == View.GONE && intercept.isEmpty())
    println("PASS container, mark, percentage and charging visibility, restoration after draw and exceptions")
}
