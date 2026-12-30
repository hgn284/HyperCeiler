// SPDX-License-Identifier: AGPL-3.0-or-later
package com.sevtinge.hyperceiler.libhook.rules.voiceassist

import android.app.Service
import android.content.Intent
import com.sevtinge.hyperceiler.libhook.base.BaseHook
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.interceptHookMethod

object WeChatScreenTranslation : BaseHook() {
    private const val SERVICE = "com.xiaomi.voiceassist.ScreenTranslationService"

    override fun init() {
        val service = findClassIfExists(SERVICE) ?: return
        val bottom = findClassIfExists("$SERVICE\$d") ?: return
        val side = findClassIfExists("$SERVICE\$j") ?: return
        // 先核实本机整组方法。启动时不查询包管理器，首次手动请求再核对完整版本。
        val (api, language, field) = WeChatTranslationApi.entries.mapNotNull { candidate ->
            val type = findClassIfExists(candidate.language) ?: return@mapNotNull null
            val packages = candidate.verify(service, bottom, side, type) ?: return@mapNotNull null
            Triple(candidate, type, packages)
        }.singleOrNull() ?: return
        val policy = WeChatTranslationPolicy()
        registerHotReloadCleanup { policy.retire() }

        // 只处理明确的手动请求，保留切换应用、滚动、自动重启和无障碍检查的原有行为。
        service.interceptHookMethod("onStartCommand", Intent::class.java,
            Int::class.javaPrimitiveType!!, Int::class.javaPrimitiveType!!) { chain ->
            val intent = chain.getArg(0) as? Intent
            val menu = chain.getArg(1) == 0 && runCatching {
                intent?.getBooleanExtra("extra_from_internal_menu", false) == true
            }.getOrDefault(false)
            policy.duringAction(menu) { chain.proceed() }
        }
        // 服务已运行时，菜单请求会投递到这个界面回调。
        service.interceptHookMethod(api.menu, service, language) { chain ->
            policy.duringAction(true) { chain.proceed() }
        }
        bottom.interceptHookMethod(api.bottomClick, Boolean::class.javaPrimitiveType!!) { chain ->
            policy.duringAction(chain.getArg(0) == true) { chain.proceed() }
        }
        side.interceptHookMethod(api.sideClick, Boolean::class.javaPrimitiveType!!) { chain ->
            policy.duringAction(chain.getArg(0) == true) { chain.proceed() }
        }
        bottom.interceptHookMethod(api.retry) { chain ->
            policy.duringAction(true) { chain.proceed() }
        }
        service.interceptHookMethod(api.packageCheck) { chain ->
            if (!policy.isManual()) return@interceptHookMethod chain.proceed()
            val target = chain.thisObject as? Service
            val packages = runCatching {
                if (target == null || target.packageName != "com.miui.voiceassist") return@runCatching null
                val supported = policy.verifiedFor(target) {
                    val info = target.packageManager.getPackageInfo(target.packageName, 0)
                    api.accepts(info.longVersionCode, info.versionName)
                }
                if (!supported) return@runCatching null
                field.get(null) as? Set<*>
            }.getOrNull()
            policy.check(packages) { chain.proceed() as Boolean }
        }
    }
}
