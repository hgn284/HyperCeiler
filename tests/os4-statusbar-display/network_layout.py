# SPDX-License-Identifier: AGPL-3.0-or-later
"""编译生产回调并检查间距重读、密度变化及文字刷新时的布局归属。"""
from pathlib import Path
import argparse
import os
import subprocess
import tempfile

RULE = (Path(__file__).resolve().parents[2]
        / 'library/libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules/systemui/statusbar/network')

CASE = r'''
class ViewGroup {
    class LayoutParams(var width: Int) { companion object { const val WRAP_CONTENT = -2 } }
}
open class View {
    companion object { const val GONE = 8 }
    var parent: Any? = null
    var reads = 0
    var writes = 0
    var layoutParams: ViewGroup.LayoutParams? = ViewGroup.LayoutParams(19)
        get() { reads++; return field }
        set(value) { writes++; field = value }
}
class TextView : View() {
    var visibility = 0
    var isSingleLine = true
    var maxLines = 1
    var translationX = 1f
    var translationY = 2f
    var padding = listOf<Int>()
    fun setPaddingRelative(l:Int, t:Int, r:Int, b:Int) { padding = listOf(l,t,r,b) }
}
class Meter : View() {
    @JvmField var number = "1 KB/s"
    @JvmField val label = TextView()
}
object StatusBarRefreshClock {
    fun setTextPreservingLayout(label: TextView, value: CharSequence) { check(value == "1 KB/s") }
}
object PrefsBridge {
    val options = mutableMapOf<String, Int>()
    var reads = 0
    fun getInt(key:String, default:Int):Int { reads++; return options[key] ?: default }
}
class Check(val networkStyle:Int, val legacyMeterWidth:Boolean, val userFixedWidth:Int) {
    private val mNetworkSpeedNumberField = Meter::class.java.getField("number")
    private val mNetworkSpeedNumberTextField = Meter::class.java.getField("label")
    private var density = 1f
    private var conversions = 0
    private fun dp2px(value:Float):Int { conversions++; return (value*density+0.5f).toInt() }
    private fun align(label:TextView) {}
    private fun textFont(label:TextView) {}
    private fun textSize(label:TextView) {}
    private fun textLineSpacing(label:TextView) {}

    // 注入生产代码

    fun verify() {
        val meter = Meter()
        val num = meter.label
        val unit = TextView()
        val prefix = "system_ui_statusbar_network_speed_"
        for (scale in listOf(1f, 3f, 2f)) {
            density = scale
            for (offset in listOf(40, 30, 50)) {
                PrefsBridge.options[prefix+"left_margin"] = 4
                PrefsBridge.options[prefix+"right_margin"] = 6
                PrefsBridge.options[prefix+"vertical_offset"] = offset
                PrefsBridge.reads = 0
                conversions = 0
                applyStyle(num, unit)
                check(PrefsBridge.reads == 3 && conversions == if (offset == 40) 2 else 3)
                val top = ((offset-40)*0.1f*scale+0.5f).toInt()
                check(num.padding == listOf((2*scale).toInt(), top, (3*scale).toInt(), 0))
                if (networkStyle == 0) {
                    check(unit.padding == num.padding && num.translationX == 1f && num.translationY == 2f)
                } else {
                    check(unit.padding.isEmpty() && num.translationX == 0f && num.translationY == 0f)
                }
            }
        }
        for (container in listOf(null, meter, View())) {
            num.parent = container
            val outer = ViewGroup.LayoutParams(61)
            meter.layoutParams = outer
            meter.reads = 0
            meter.writes = 0
            num.layoutParams = ViewGroup.LayoutParams(52)
            num.writes = 0
            repeat(10) { check(applyNetworkSpeedToMeter(meter)) }
            val auto = userFixedWidth <= 10
            check(meter.reads == if (auto && legacyMeterWidth) 10 else 0)
            check(meter.writes == if (auto && legacyMeterWidth) 1 else 0)
            check(outer.width == if (auto && legacyMeterWidth) -2 else 61)
            check(num.writes == if (auto) 1 else 0)
            if (container != null && container !== meter) check(container.writes == if (auto) 1 else 0)
        }
    }
}
fun main() {
    for (style in 0..4) for (legacy in listOf(true,false)) for (width in listOf(10,54)) {
        Check(style, legacy, width).verify()
    }
    println("网速回归通过。覆盖五种样式、旧版与四代外层宽度归属、密度变化和布局参数替换。")
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kotlin-lib', type=Path)
    args = parser.parse_args()
    style = (RULE / 'NewNetworkSpeedStyle.kt').read_text('utf8')
    speed = (RULE / 'NewNetworkSpeed.kt').read_text('utf8')
    methods = '\n'.join((
        style[style.index('    private fun applyStyle('):style.index('    private fun textLineSpacing(')],
        style[style.index('    private fun margin('):style.rindex('}')],
        speed[speed.index('    private fun applyNetworkSpeedToMeter('):speed.index('    private fun flushDirtyMetersIfVisible(')]
    ))
    with tempfile.TemporaryDirectory() as tmp:
        case = Path(tmp, 'Case.kt')
        case.write_text(CASE.replace('    // 注入生产代码', methods), encoding='utf8')
        jar = Path(tmp, 'test.jar')
        if args.kotlin_lib:
            lib = args.kotlin_lib.resolve(strict=True)
            stdlib = next(lib.glob('kotlin-stdlib-[0-9]*.jar'))
            compiler = ['java', '-cp', str(lib / '*'), 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                        '-no-reflect', '-no-stdlib', '-classpath', str(stdlib)]
            run = ['java', '-cp', str(jar) + os.pathsep + str(stdlib), 'CaseKt']
        else:
            compiler = [os.environ.get('KOTLINC', 'kotlinc'), '-include-runtime']
            run = ['java', '-jar', jar]
        subprocess.run([*compiler, '-nowarn', '-jvm-target', '17', case, '-d', jar], cwd=tmp, check=True)
        subprocess.run(run, cwd=tmp, check=True)


if __name__ == '__main__':
    main()
