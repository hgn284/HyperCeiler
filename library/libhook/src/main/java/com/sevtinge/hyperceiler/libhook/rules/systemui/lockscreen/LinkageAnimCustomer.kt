/*
 * This file is part of HyperCeiler.
 *
 * HyperCeiler is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as
 * published by the Free Software Foundation, either version 3 of the
 * License.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU Affero General Public License for more details.
 *
 * You should have received a copy of the GNU Affero General Public License
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.
 *
 * Copyright (C) 2023-2026 HyperCeiler Contributions
 */

package com.sevtinge.hyperceiler.libhook.rules.systemui.lockscreen

import android.view.SurfaceControl
import com.sevtinge.hyperceiler.common.utils.PrefsBridge
import com.sevtinge.hyperceiler.libhook.base.BaseHook
import io.github.lingqiqi5211.ezhooktool.core.callMethod
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.beforeHookMethod
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.getObjectFieldOrNull

// from https://github.com/Art-Chen/MIUI-Extra-YukiAPI/blob/f5a3ba5d17e0e62114fc355c3ff1a8daa9da94ff/app/src/main/java/moe/chenxy/miuiextra/hooker/entity/systemui/LinkageAnimCustomer.kt
class LinkageAnimCustomer : BaseHook() {

    var listener: Any? = null
    var animConfig: Any? = null
    var showEase: Any? = null
    fun initAnim() {
        if (listener != null) return

        // 三版目标 ROM 的 ClockBaseAnimation$1 已随 R8 重排不存在（class 缺失即 findClass 抛错），
        // ease/AnimConfig 内部亦跨版漂移：整体 try 一次，失败时三个状态量保持 null，
        // 钩体经既有 `?.` 路径自然降级（不再挂接联动动画监听）。
        runCatching {
            listener =
                findClass($$"com.android.keyguard.clock.animation.ClockBaseAnimation$1").getDeclaredConstructor(
                    SurfaceControl.Transaction::class.java, Int::class.java
                ).newInstance(SurfaceControl.Transaction(), 1 /* toLock */)
            showEase =
                findClass($$"miuix.animation.utils.EaseManager$InterpolateEaseStyle").declaredConstructors[0].newInstance(
                    20,
                    floatArrayOf(1.0f)
                )

            animConfig =
                findClass("miuix.animation.base.AnimConfig").declaredConstructors[0].newInstance()
            val listeners = animConfig!!.getObjectFieldOrNull("listeners") as? HashSet<Any>
            listeners?.add(listener!!)
        }.onFailure {
            listener = null
            showEase = null
            animConfig = null
        }
    }

    override fun init() {
        // doAnimationToAod 重载跨版漂移；402 真机实证：ClockBaseAnimation 仅存 (ZZ)V 与
        // (ZZZZ,AnimationTracker)V 两个重载，字节码 iput 序+日志字符串证实后者参数序为
        // (toAod, hasNotification, fromKeyguard, needAnim, tracker)，与钩体 args[0..2] 语义一致。
        // 原 (Z,Z,Z) 挂点三版皆无 → 改挂 (Z,Z,Z,Z,AnimationTracker)；
        // 其余版本若重载缺失，注册期抛错由 runCatching 吞掉、不中断宿主规则 init。
        // 钩体内保留 `as?` + 越界守卫：类型/下标不符也安全早退。
        runCatching {
            findClass("com.android.keyguard.clock.animation.ClockBaseAnimation")
                .beforeHookMethod(
                    "doAnimationToAod",
                    Boolean::class.java,
                    Boolean::class.java,
                    Boolean::class.java,
                    Boolean::class.java,
                    findClass("com.android.keyguard.clock.animation.AnimationTracker")
                ) { param ->
                    if (param.args.size < 3) return@beforeHookMethod
                    val fromKeyguard = param.args[2] as? Boolean ?: return@beforeHookMethod
                    if (!fromKeyguard) return@beforeHookMethod

                    val toAod = param.args[0] as? Boolean ?: return@beforeHookMethod
                    val hasNotification = param.args[1] as? Boolean ?: return@beforeHookMethod

                    val on = PrefsBridge.getInt("system_ui_lock_screen_linkage_anim_on", 300)
                    val off = PrefsBridge.getInt("system_ui_lock_screen_linkage_anim_off", 300)

                    if (toAod) {
                        // mWallpaperHideEase 三版皆无（跨版改名）：改空安全读法，缺失即跳过
                        val mWallpaperHideEase =
                            param.thisObject.getObjectFieldOrNull("mWallpaperHideEase")
                        mWallpaperHideEase?.callMethod("setDuration", off.toLong())
                    } else {
                        initAnim()

                        showEase?.callMethod("setDuration", on.toLong())
                        val stateStyle = callStaticMethod(
                            findClass("miuix.animation.Folme"),
                            "useValue",
                            arrayOf("WallpaperParam")
                        )
                        animConfig?.callMethod("setEase", showEase)
                        stateStyle?.callMethod("to", arrayOf("wallpaperBlack", 0f, animConfig))

                        param.thisObject.callMethod("doAnimationToAod", false, hasNotification)
                        param.result = null
                    }
                }
        }
    }
}
