/*
  * This file is part of HyperCeiler.

  * HyperCeiler is free software: you can redistribute it and/or modify
  * it under the terms of the GNU Affero General Public License as
  * published by the Free Software Foundation, either version 3 of the
  * License.

  * This program is distributed in the hope that it will be useful,
  * but WITHOUT ANY WARRANTY; without even the implied warranty of
  * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  * GNU Affero General Public License for more details.

  * You should have received a copy of the GNU Affero General Public License
  * along with this program.  If not, see <https://www.gnu.org/licenses/>.

  * Copyright (C) 2023-2026 HyperCeiler Contributions
*/
package com.sevtinge.hyperceiler.libhook.rules.systemui.other

import android.view.View
import com.sevtinge.hyperceiler.libhook.base.BaseHook
import com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.System.isMoreAndroidVersion
import io.github.lingqiqi5211.ezhooktool.core.findFieldOrNull
import io.github.lingqiqi5211.ezhooktool.core.findMethodOrNull
import io.github.lingqiqi5211.ezhooktool.core.loadClassOrNull
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.createHook
import java.lang.reflect.Field
import java.util.WeakHashMap

object DisableBottomBar : BaseHook() {
    private const val DECOR = "com.android.wm.shell.multitasking.miuimultiwinswitch.miuiwindowdecor."
    private const val PREFIX = DECOR + "decoration.MiuiDecoration"
    private const val FREEFORM = 5

    // Resolve both present and absent fields once per concrete shell class.
    // The view itself can be replaced without changing the host.
    private class Slot(private val key: String) : ClassValue<Field?>() {
        override fun computeValue(type: Class<*>): Field? = type.findFieldOrNull { name(this@Slot.key) }

        fun read(owner: Any): Any? = get(owner.javaClass)?.get(owner)
    }

    private val mode = Slot("mWindowingMode")
    private val host = Slot("mMiuiDecorationRootViewHost")
    private val legacyBottom = Slot("mMiuiDecorationBottomView")
    private val root = Slot("mRootView")

    private class Alpha(var target: Float, var queued: Boolean = false)
    private val updates = WeakHashMap<View, Alpha>()

    override fun init() {
        if (!isMoreAndroidVersion(36)) {
            loadClassOrNull(DECOR + "MiuiBottomDecoration", classLoader)
                ?.findMethodOrNull { name("createBottomCaption") }
                ?.createHook { returnConstant(null) }
            return
        }

        loadClassOrNull(PREFIX + "Info", classLoader)
            ?.findMethodOrNull { name("getFreeformBottomCaptionHeight"); paramCount(0) }
            ?.createHook { returnConstant(0) }

        loadClassOrNull(PREFIX + "Bottom", classLoader)
            ?.findMethodOrNull { name("getBottomCaptionHeight"); paramCount(0) }
            ?.createHook {
                after {
                    val decoration = it.thisObject ?: return@after
                    val windowMode = mode.read(decoration) as? Int ?: return@after
                    val owner = host.read(decoration) ?: return@after
                    val view = legacyBottom.read(owner) as? View
                        ?: (root.read(owner) as? View)?.takeIf { v -> v.javaClass.name == PREFIX + "BottomView" }
                        ?: return@after
                    updateAlpha(view, if (windowMode == FREEFORM) 0f else 1f)
                }
            }
    }

    // Repeated height queries can arrive before the UI thread drains its queue.
    // Keep only the latest mode and never hold a strong view reference in the map.
    private fun updateAlpha(view: View, target: Float) {
        synchronized(updates) {
            val state = updates[view]
            if (state?.target == target) return
            val update = state ?: Alpha(target).also { updates[view] = it }
            update.target = target
            if (update.queued) return
            update.queued = true
            val posted = view.post {
                val alpha = synchronized(updates) {
                    update.queued = false
                    update.target
                }
                if (view.alpha != alpha) view.alpha = alpha
            }
            if (!posted) updates.remove(view)
        }
    }
}
