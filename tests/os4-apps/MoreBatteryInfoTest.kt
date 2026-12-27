// SPDX-License-Identifier: AGPL-3.0-or-later
// Compile alongside MoreBatteryInfoNew.kt, or use -Xfriend-paths=<compiled libhook jar>.
import com.sevtinge.hyperceiler.libhook.rules.securitycenter.battery.ChargeInfoRefresh
import java.lang.ref.WeakReference

private class ChargeHandler(fragment: Any) {
    val owner = WeakReference(fragment)
    var chargeUpdates = 0
    private fun a(flag: Any, fragment: Any) { error("health must remain system-owned") }
    private fun b() { error("cycle/date callback must not be invoked again") }
    private fun c() { chargeUpdates++ }
    private fun other() { error("ambiguous count callback") }
    private fun wrongReturn() = 1
    companion object { @JvmStatic private fun wrongStatic() { error("static callback") } }
}

fun main() {
    val fragment = Any()
    val handler = ChargeHandler(fragment)
    val owner = handler.javaClass
    val methods = owner.declaredMethods.associateBy { it.name }
    val noise = listOf("a", "wrongReturn", "wrongStatic").map { methods.getValue(it) }
    val count = methods.getValue("c")
    val refresh = ChargeInfoRefresh(owner, noise + count)
    check(refresh.isCurrent(handler, fragment))
    check(!refresh.isCurrent(handler, Any()))
    handler.owner.clear()
    check(!refresh.isCurrent(handler, fragment))
    val active = ChargeHandler(fragment)
    var text = ""
    val display = { label: String -> text = label }
    for ((what, payload) in listOf(2 to true, 2 to "32℃", 3 to "32℃", 1 to false, 1 to null, 1 to "")) {
        refresh.fillMissing(active, what, payload, display) { true }
    }
    check(text.isEmpty() && active.chargeUpdates == 0)
    refresh.fillMissing(active, 1, "31.7℃", display) { true }
    check(text == "31.7℃" && active.chargeUpdates == 1)
    refresh.fillMissing(active, 1, "正常", display) { false }
    check(text == "正常" && active.chargeUpdates == 1)
    for (candidates in listOf(noise, listOf(count, methods.getValue("other")))) {
        val unknown = ChargeInfoRefresh(owner, candidates)
        unknown.fillMissing(active, 1, "36℃", display) { true }
        check(text == "36℃" && active.chargeUpdates == 1)
    }
    println("PASS: retained charge rows, typed messages, single callback, ambiguous matches and stale fragments")
}
