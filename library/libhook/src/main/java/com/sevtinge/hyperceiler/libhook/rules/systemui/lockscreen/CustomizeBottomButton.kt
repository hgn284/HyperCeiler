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

import android.annotation.SuppressLint
import android.graphics.drawable.Drawable
import android.os.SystemClock
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import android.widget.ImageView
import com.sevtinge.hyperceiler.common.log.XposedLog
import com.sevtinge.hyperceiler.libhook.R
import com.sevtinge.hyperceiler.libhook.base.BaseHook
import com.sevtinge.hyperceiler.libhook.utils.hookapi.systemui.FlashlightController
import com.sevtinge.hyperceiler.libhook.utils.hookapi.systemui.Keyguard.keyguardBottomAreaInjector
import com.sevtinge.hyperceiler.libhook.utils.hookapi.systemui.Keyguard.leftButtonType
import com.sevtinge.hyperceiler.libhook.utils.hookapi.systemui.MiuiStub
import com.sevtinge.hyperceiler.libhook.utils.hookapi.tool.AppsTool
import io.github.lingqiqi5211.ezhooktool.core.findMethodOrNull
import io.github.lingqiqi5211.ezhooktool.core.loadClass
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.afterHookMethod
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.createAfterHook
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.createBeforeHook
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.getObjectFieldAs
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.getObjectFieldOrNullAs
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.hookAllConstructors
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.replaceHookMethod as replaceMethod

/**
 * 锁屏底部左侧按钮自定义（OS4 重设计）。
 *
 * OS4 中旧挂点（KeyguardBottomAreaInjector.mLeftButton / mLeftAffordanceViewLayout /
 * updateLeftIcon）已全部消失，改为：
 * 1. 通过 DefaultShortcutsSection.bindData 的 leftShortcutHandle.$view 捕获左按钮；
 * 2. 模式 1（隐藏）：before-hook LaunchableImageView.setVisibility(int)，
 *    identity 命中左按钮时强制 GONE；
 * 3. 模式 2（手电筒）：
 *    - after-hook 静态 IconViewBinder.bind(Icon, ImageView)，重贴手电筒图标
 *      （立即 + post 双通道，抵抗系统 setTint/重新 bind）；
 *    - before-hook View.setOnTouchListener，替换为长按开关手电筒的 listener；
 *    - hookAllConstructors 捕获 KeyguardBottomAreaInjector 读取
 *      mBottomIconRectIsDeep 决定图标深浅色（未捕获时默认黑色图标）。
 */
object CustomizeBottomButton : BaseHook() {
    private const val HOT_RELOAD_LEFT_BUTTON_KEY = "CustomizeBottomButton.leftButton"

    override fun init() {
        when (leftButtonType) {
            // 隐藏左侧按钮
            1 -> hideLeftButton()
            // 左侧按钮 -> 手电筒按钮
            2 -> replaceFlashlightButton()
        }
    }

    /**
     * 捕获锁屏底部左按钮：
     * DefaultShortcutsSection.bindData -> leftShortcutHandle（KeyguardQuickAffordanceViewBinder$bind$1）
     * -> "$view" 字段即左按钮 View。402/405 双版本均成立，不硬编码资源 ID。
     */
    private fun captureLeftButton(onCapture: (ImageView) -> Unit) {
        loadClass("com.android.systemui.keyguard.ui.view.layout.sections.DefaultShortcutsSection")
            .findMethodOrNull {
                name("bindData")
                currentClassOnly()
            }
            ?.createAfterHook { param ->
                val handle =
                    param.thisObject.getObjectFieldOrNullAs<Any?>("leftShortcutHandle")
                val left =
                    handle?.getObjectFieldOrNullAs<ImageView?>("\$view")
                        ?: (handle as? ImageView)
                if (left != null) {
                    onCapture(left)
                }
            }
            ?: XposedLog.w(
                TAG, lpparam.packageName,
                "DefaultShortcutsSection.bindData not found, left button capture unavailable"
            )
    }

    // ==================== 模式 1：隐藏左按钮 ====================

    // public：RemoveSmartScreen 复用此方法隐藏左按钮
    fun hideLeftButton() {
        val applyGone = { button: ImageView ->
            putHotReloadRuntimeState(HOT_RELOAD_LEFT_BUTTON_KEY, button)
            button.visibility = View.GONE
        }

        // 热重载恢复：已有捕获结果时直接重新生效
        getHotReloadRuntimeState(HOT_RELOAD_LEFT_BUTTON_KEY, ImageView::class.java)
            ?.let(applyGone)

        // 守卫：左按钮被系统重新 setVisibility 时强制 GONE
        loadClass("com.android.systemui.animation.view.LaunchableImageView")
            .findMethodOrNull {
                name("setVisibility")
                parameterTypes(Int::class.javaPrimitiveType!!)
                currentClassOnly()
            }
            ?.createBeforeHook { param ->
                val captured =
                    getHotReloadRuntimeState(HOT_RELOAD_LEFT_BUTTON_KEY, View::class.java)
                if (captured != null && param.thisObject === captured) {
                    param.args[0] = View.GONE
                }
            }

        captureLeftButton(applyGone)
    }

    // ==================== 模式 2：左按钮 -> 手电筒 ====================

    @SuppressLint("ClickableViewAccessibility")
    private fun replaceFlashlightButton() {
        var downTime = 0L
        var leftButton: ImageView? = null
        var injector: Any? = null
        var offDrawable: Drawable? = null
        var onDrawable: Drawable? = null

        val flashlightController by lazy {
            runCatching { MiuiStub.sysUIProvider.flashlightController }.getOrNull()
        }

        fun chargeImage() {
            // injector 未捕获时 mBottomIconRectIsDeep 按默认 false 处理（黑色图标）
            val deep = injector?.let {
                runCatching {
                    it.getObjectFieldAs<Boolean>("mBottomIconRectIsDeep")
                }.getOrDefault(false)
            } ?: false
            val context = MiuiStub.baseProvider.context
            val modRes = AppsTool.getModuleRes(context)
            val theme = context.theme
            offDrawable = if (deep) {
                modRes.getDrawable(R.drawable.ic_flashlight_off_filled, theme)
            } else {
                modRes.getDrawable(R.drawable.ic_flashlight_off_filled_black, theme)
            }
            onDrawable = if (deep) {
                modRes.getDrawable(R.drawable.ic_flashlight_on_filled, theme)
            } else {
                modRes.getDrawable(R.drawable.ic_flashlight_on_filled_black, theme)
            }
        }

        val touchListener = View.OnTouchListener { view, event ->
            when (event.action) {
                MotionEvent.ACTION_DOWN -> {
                    downTime = SystemClock.uptimeMillis()
                    view.animate().setDuration(100).scaleX(1.21F).scaleY(1.21F)
                }

                MotionEvent.ACTION_UP -> {
                    view.animate().setDuration(100).scaleX(1F).scaleY(1F).withEndAction {
                        if (SystemClock.uptimeMillis() - downTime >= 400) {
                            flashlightController?.toggleFlashlight()
                            leftButton?.performHapticFeedback(
                                HapticFeedbackConstants.LONG_PRESS
                            )
                        }
                    }
                }

                MotionEvent.ACTION_CANCEL -> {
                    view.animate().setDuration(150).scaleX(1F).scaleY(1F)
                }
            }

            true
        }

        val resetImageDrawable = { isEnabled: Boolean, isPost: Boolean ->
            val button = leftButton
            if (button != null) {
                val apply = {
                    button.setImageDrawable(if (isEnabled) onDrawable else offDrawable)
                }
                if (isPost) {
                    button.post(apply)
                } else {
                    apply()
                }
            }
        }

        fun bindLeftButton(button: ImageView) {
            leftButton = button
            button.setOnTouchListener(touchListener)
            putHotReloadRuntimeState(HOT_RELOAD_LEFT_BUTTON_KEY, button)
            registerHotReloadCleanup {
                button.setOnTouchListener(null)
            }
        }

        val flashlightListener = object : FlashlightController.FlashlightListener {
            override fun onFlashlightError() {
                XposedLog.d(TAG, lpparam.packageName, "onFlashlightError")
                resetImageDrawable(false, true)
            }

            override fun onFlashlightChanged(isEnabled: Boolean) {
                XposedLog.d(TAG, lpparam.packageName, "onFlashlightChanged($isEnabled)")
                resetImageDrawable(isEnabled, true)
            }

            override fun onFlashlightAvailabilityChanged(isEnabled: Boolean) {
                XposedLog.d(
                    TAG, lpparam.packageName,
                    "onFlashlightAvailabilityChanged($isEnabled)"
                )
                if (!isEnabled) {
                    resetImageDrawable(false, true)
                }
            }
        }

        // 热重载恢复
        getHotReloadRuntimeState(HOT_RELOAD_LEFT_BUTTON_KEY, ImageView::class.java)
            ?.let { button ->
                runCatching {
                    chargeImage()
                    bindLeftButton(button)
                }.onFailure {
                    XposedLog.w(
                        TAG, lpparam.packageName,
                        "Failed to restore flashlight button listener", it
                    )
                }
            }

        // 锁屏状态变化：显示时同步手电筒图标并注册监听
        loadClass("com.android.systemui.statusbar.policy.KeyguardStateControllerImpl")
            .afterHookMethod(
                "notifyKeyguardState",
                Boolean::class.java, Boolean::class.java
            ) { param ->
                val showing = param.args[0] as Boolean
                val occluded = param.args[1] as Boolean

                if (showing && !occluded) {
                    resetImageDrawable(
                        flashlightController?.isEnabled() == true, true
                    )
                    FlashlightController.addListener(flashlightListener)
                } else {
                    FlashlightController.removeListener(flashlightListener)
                }
            }

        // 守卫 1：系统 IconViewBinder.bind 重贴图标后，立即 + post 双通道恢复手电筒图标
        loadClass("com.android.systemui.common.ui.binder.IconViewBinder")
            .findMethodOrNull {
                name("bind")
                isStatic()
                parameterTypes(
                    loadClass("com.android.systemui.common.shared.model.Icon"),
                    ImageView::class.java
                )
            }
            ?.createAfterHook { param ->
                if (param.args.getOrNull(1) === leftButton) {
                    val enabled = flashlightController?.isEnabled() == true
                    resetImageDrawable(enabled, false)
                    leftButton?.post { resetImageDrawable(enabled, true) }
                }
            }

        // 守卫 2：系统对左按钮 setOnTouchListener 时替换为我们的 listener
        View::class.java.findMethodOrNull {
            name("setOnTouchListener")
            parameterTypes(View.OnTouchListener::class.java)
            currentClassOnly()
        }?.createBeforeHook { param ->
            if (param.thisObject === leftButton) {
                param.args[0] = touchListener
            }
        }

        // 捕获 injector：读取 mBottomIconRectIsDeep 决定图标深浅色
        keyguardBottomAreaInjector.hookAllConstructors {
            after { param ->
                injector = param.thisObject
                chargeImage()
            }
        }

        // 捕获左按钮并绑定
        captureLeftButton { button ->
            chargeImage()
            bindLeftButton(button)
            resetImageDrawable(flashlightController?.isEnabled() == true, false)
        }

        // 左按钮不再作为启动 Activity 的视图（避免系统接管点击）
        loadClass("com.android.keyguard.negative.KeyguardMoveLeftController")
            .replaceMethod("isLeftViewLaunchActivity") {
                false
            }
    }
}
