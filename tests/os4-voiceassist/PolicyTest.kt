// SPDX-License-Identifier: AGPL-3.0-or-later
package com.sevtinge.hyperceiler.libhook.rules.voiceassist

import java.util.Collections
import java.util.concurrent.FutureTask

fun main() {
    val policy = WeChatTranslationPolicy()
    val wx = "com.tencent.mm"
    val other = "com.tencent.mm.clone"
    val stock = setOf(wx)
    fun blocked(packages: Set<String>, pkg: String = wx) = policy.check(packages) { pkg in packages }

    check(blocked(stock))
    policy.duringAction(true) {
        check(!blocked(stock))
        check(stock == setOf(wx))
        check(!blocked(stock, other))
        check(blocked(setOf(other), other))
        check(blocked(Collections.unmodifiableSet(setOf(wx, other))))
        check(policy.check(null) { true })
        policy.duringAction(false) { check(blocked(stock)) }
        check(!blocked(stock))
        val worker = FutureTask { blocked(stock) }
        Thread(worker).start()
        check(worker.get())

        val mutable = linkedSetOf(wx, other, "old")
        check(blocked(mutable, other))
        check(policy.check(mutable) {
            check(wx in mutable && other in mutable)
            mutable.remove("old")
            mutable.add("new")
            wx in mutable
        })
        check(mutable == setOf(wx, other, "new"))
        val absent = hashSetOf(other)
        check(blocked(absent, other) && absent == setOf(other))
        val caseInsensitive = sortedSetOf(String.CASE_INSENSITIVE_ORDER, wx.uppercase())
        check(blocked(caseInsensitive))
    }
    check(blocked(stock))
    val mutable = hashSetOf(wx)
    policy.duringAction(true) { check(blocked(mutable)) }
    val failure = RuntimeException("simulated callback error")
    check(runCatching {
        policy.duringAction(true) {
            policy.check(stock) { throw failure }
        }
    }.exceptionOrNull() === failure)
    check(mutable == stock && blocked(stock))
    policy.duringAction(true) {
        policy.retire()
        check(blocked(stock) && blocked(mutable))
    }
    println("PASS: WeChat manual translation, app isolation, action scope, cleanup, resources")
}
