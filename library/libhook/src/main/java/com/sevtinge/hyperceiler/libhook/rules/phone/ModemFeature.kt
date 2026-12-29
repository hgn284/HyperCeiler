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
package com.sevtinge.hyperceiler.libhook.rules.phone

import com.sevtinge.hyperceiler.libhook.base.BaseHook
import io.github.libxposed.api.XposedInterface
import java.lang.reflect.Method
import java.lang.reflect.Modifier

object ModemFeature : BaseHook() {
    private val checkingMenu = ThreadLocal<Boolean>()

    override fun init() {
        val owner = findClassIfExists("com.android.phone.MiuiPhoneUtils") ?: return
        // 新旧菜单分开匹配，避免把两代入口串在一起。缺少配对的无参布尔方法时保留原行为。
        val pair = menuPair(owner, "shouldHideSmartDualSimButton", "isSmartDualSimSwitchSupported")
            ?: menuPair(owner, "shouldHideIntelligentDualSimButton", "isSmartSwitchDualSimSupported")
            ?: return

        // 先安装范围外无效的能力判断。任一步未能注册时，不会改变原厂判定。
        runCatching {
            chain(pair.second, XposedInterface.Hooker(::capabilityCall)) ?: return
            chain(pair.first, XposedInterface.Hooker(::menuCall))
        }
    }

    private fun menuPair(owner: Class<*>, menu: String, capability: String): Pair<Method, Method>? {
        val outer = runCatching { owner.getDeclaredMethod(menu) }.getOrNull() ?: return null
        val inner = runCatching { owner.getDeclaredMethod(capability) }.getOrNull() ?: return null
        return if (booleanQuery(outer) && supportsCapability(inner)) outer to inner else null
    }

    private fun booleanQuery(method: Method) =
        Modifier.isStatic(method.modifiers) && method.parameterCount == 0 &&
            method.returnType == Boolean::class.javaPrimitiveType

    // OS4 的 getModemFeatureMode 返回整数，isModemFeatureSupported 还用于频段检测。
    // 不修改上述结果或数据库读取参数，保留真实网络模式及用户开关。
    @JvmStatic
    private fun supportsCapability(method: Method) =
        booleanQuery(method) && (method.name == "isSmartDualSimSwitchSupported" ||
            method.name == "isSmartSwitchDualSimSupported")

    @JvmStatic
    private fun menuCall(chain: XposedInterface.Chain): Any? {
        if (checkingMenu.get() == true) return chain.proceed()
        checkingMenu.set(true)
        return try {
            chain.proceed()
        } finally {
            checkingMenu.remove()
        }
    }

    // 只在本线程执行智能双卡菜单的原厂可见性判断期间放开该项能力。
    // 外层仍检查设备类型、插卡数、副卡和地区。后台服务及实际切换逻辑继续使用原值。
    @JvmStatic
    private fun capabilityCall(chain: XposedInterface.Chain): Any? {
        val original = chain.proceed()
        return if (original == false && checkingMenu.get() == true) true else original
    }
}
