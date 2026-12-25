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
package com.sevtinge.hyperceiler.libhook.rules.systemui.lockscreen

import android.view.View
import android.widget.LinearLayout
import com.sevtinge.hyperceiler.libhook.base.BaseHook
import com.sevtinge.hyperceiler.libhook.utils.hookapi.systemui.Keyguard.keyguardBottomAreaInjector
import io.github.lingqiqi5211.ezhooktool.core.findAllMethods
import io.github.lingqiqi5211.ezhooktool.core.findMethodOrNull
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.getObjectFieldOrNullAs
import io.github.lingqiqi5211.ezhooktool.core.loadClassOrNull
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.createHook
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.createHooks

object RemoveCamera : BaseHook()
    {
    // OS4.0.5 ROM DEX 核验：右滑控制器已迁至 negative 包且不再声明 onTouchMove/reset，
    // 方法上移基类 BaseKeyguardMoveController#onTouchMove(FF)Z；左控制器与
    // TinyKeyguardCameraViewController 各自覆写并 invoke-super，故不能盲目
    // returnConstant(false)，需按接收者实例区分。
    private const val RIGHT_CONTROLLER_OS4 = "com.android.keyguard.negative.KeyguardMoveRightController"
    private const val RIGHT_CONTROLLER_LEGACY = "com.android.keyguard.KeyguardMoveRightController"

    override fun init() {
        // 屏蔽右下角组件显示（OS4 上 injector 存在但目标方法可能缺失，findAllMethods 空集自然跳过）
        keyguardBottomAreaInjector.findAllMethods { filter { name in setOf(
                "updateRightAffordanceViewLayoutVisibility",
                "startButtonLayoutAnimate"
            ) } }.createHooks {
            after {
                val right =
                    it.thisObject.getObjectFieldOrNullAs<LinearLayout>("mRightAffordanceViewLayout") ?: return@after
                right.visibility = View.GONE
            }
        }

        // 屏蔽滑动撞墙动画：基类挂点 + 接收者判定（仅右控制器实例返回 false）
        loadClassOrNull("com.android.keyguard.BaseKeyguardMoveController")
            ?.findMethodOrNull { name("onTouchMove"); paramCount(2) }
            ?.createHook {
                after {
                    if (it.thisObject.javaClass.name == RIGHT_CONTROLLER_OS4) {
                        it.result = false
                    }
                }
            }

        // reset 挂点 OS4 消失；保留旧 ROM 回退链，缺失则跳过不中断
        (loadClassOrNull(RIGHT_CONTROLLER_OS4)
            ?: loadClassOrNull(RIGHT_CONTROLLER_LEGACY))
            ?.findMethodOrNull { name("reset") }
            ?.createHook {
                after { it.result = null }
            }
    }
}
