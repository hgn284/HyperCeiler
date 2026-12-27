// SPDX-License-Identifier: AGPL-3.0-or-later
package com.sevtinge.hyperceiler.libhook.rules.voiceassist

import java.util.Collections

internal class WeChatTranslationPolicy {
    private val manual = ThreadLocal<Boolean>()
    @Volatile private var retired = false

    fun retire() { retired = true }

    fun isManual() = !retired && manual.get() == true

    fun <T> duringAction(requested: Boolean, original: () -> T): T {
        val previous = manual.get()
        manual.set(requested)
        return try {
            original()
        } finally {
            if (previous == null) manual.remove() else manual.set(previous)
        }
    }

    fun check(packages: Set<*>?, original: () -> Boolean): Boolean {
        // On 8.2.100.12415 B0() tests only O1.contains(topActivity.packageName).
        // Its true result identifies WeChat uniquely for the stock singleton.
        if (!isManual() || packages == null || packages.javaClass != SINGLETON || WECHAT != packages.single()) {
            return original()
        }
        val blocked = original()
        return blocked && retired
    }

    companion object {
        private const val WECHAT = "com.tencent.mm"
        private val SINGLETON = Collections.singleton(WECHAT).javaClass
    }
}
