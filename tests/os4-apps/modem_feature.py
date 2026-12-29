# SPDX-License-Identifier: AGPL-3.0-or-later
"""在独立进程核对菜单、硬件条件和线程隔离，不调用电话服务。"""
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "library/libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules/phone/ModemFeature.kt"
STUBS = {
    "Xposed.kt": """package io.github.libxposed.api
interface XposedInterface {
    fun interface Chain { fun proceed(): Any? }
    fun interface Hooker { fun intercept(chain: Chain): Any? }
}
""",
    "Base.kt": """package com.sevtinge.hyperceiler.libhook.base
import io.github.libxposed.api.XposedInterface.Hooker
import java.lang.reflect.Method
abstract class BaseHook {
    abstract fun init()
    var owner: Class<*>? = null
    var failAt: String? = null
    val installed = linkedMapOf<String, Hooker>()
    fun findClassIfExists(name: String): Class<*>? {
        check(name == "com.android.phone.MiuiPhoneUtils")
        return owner
    }
    fun chain(method: Method, callback: Hooker): Any? {
        if (method.name == failAt) return null
        check(installed.put(method.name, callback) == null)
        return callback
    }
}
""",
    "Trial.kt": """import com.sevtinge.hyperceiler.libhook.rules.phone.ModemFeature
import java.util.concurrent.FutureTask
object Current {
    @JvmStatic fun shouldHideSmartDualSimButton() = true
    @JvmStatic fun isSmartDualSimSwitchSupported() = false
    @JvmStatic fun isSmartDualSimSwitchSupported(i: Int) = i > 0
    @JvmStatic fun getModemFeatureMode(a: Int, b: Int) = a + b
    @JvmStatic fun isModemFeatureSupported(i: Int) = i > 0
    @JvmStatic fun getModemFeatureFromDb(c: Any?, i: Int) = if (c == null) 0 else i
    @JvmStatic fun shouldHideIntelligentDualSimButton() = true
    @JvmStatic fun isSmartSwitchDualSimSupported() = false
}
object Legacy {
    @JvmStatic fun shouldHideIntelligentDualSimButton() = true
    @JvmStatic fun isSmartSwitchDualSimSupported() = false
}
object WrongType {
    @JvmStatic fun shouldHideSmartDualSimButton() = true
    @JvmStatic fun isSmartDualSimSwitchSupported() = 1
}
object WrongArgs {
    @JvmStatic fun shouldHideSmartDualSimButton() = true
    @JvmStatic fun isSmartDualSimSwitchSupported(i: Int) = i > 0
}
object Missing {
    @JvmStatic fun shouldHideSmartDualSimButton() = true
    @JvmStatic fun isSmartSwitchDualSimSupported() = false
}
class Instance {
    fun shouldHideSmartDualSimButton() = true
    fun isSmartDualSimSwitchSupported() = true
}
fun main() {
    val rule = ModemFeature
    val hooks = rule.installed
    fun install(owner: Class<*>?, failAt: String? = null) {
        hooks.clear()
        rule.owner = owner
        rule.failAt = failAt
        rule.init()
    }
    for (o in listOf(null, Missing::class.java, WrongType::class.java, WrongArgs::class.java, Instance::class.java)) {
        install(o)
        check(hooks.isEmpty())
    }
    for ((owner, outer, inner) in listOf(
        Triple(Current::class.java, "shouldHideSmartDualSimButton", "isSmartDualSimSwitchSupported"),
        Triple(Legacy::class.java, "shouldHideIntelligentDualSimButton", "isSmartSwitchDualSimSupported")
    )) {
        install(owner, inner)
        check(hooks.isEmpty())
        install(owner, outer)
        check(hooks.keys == setOf(inner) && hooks.getValue(inner).intercept { false } == false)
        install(owner)
        check(hooks.keys.toList() == listOf(inner, outer))
        val gate = hooks.getValue(outer)
        val support = hooks.getValue(inner)
        check(support.intercept { false } == false)
        for (flags in 0..31) {
            val blocked = flags and 15 != 0
            val raw = flags and 16 != 0
            var calls = 0
            val result = gate.intercept {
                val enabled = support.intercept { calls++; raw }
                check(enabled == true)
                blocked || enabled != true
            }
            check(result == blocked && calls == 1 && support.intercept { raw } == raw)
        }
        val outside = FutureTask { support.intercept { false } }
        gate.intercept {
            Thread(outside).start()
            check(outside.get() == false)
            check(gate.intercept { support.intercept { false } } == true)
            check(support.intercept { false } == true)
            check(support.intercept { null } == null)
            check(support.intercept { 7 } == 7)
            true
        }
        val error = IllegalStateException()
        check(runCatching { gate.intercept { support.intercept { throw error } } }.exceptionOrNull() === error)
        check(support.intercept { false } == false)
        check(Current.getModemFeatureMode(3, 4) == 7 && Current.getModemFeatureFromDb(null, 3) == 0)
    }
    println("通过两代菜单、六十四组硬件和地区分支、错误签名、安装失败、异常退出、嵌套与跨线程回退检查")
}
""",
}

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        for name, code in STUBS.items():
            (Path(tmp) / name).write_text(code, encoding="utf8")
        subprocess.run([os.environ.get("KOTLINC", "kotlinc"), str(SOURCE), *STUBS,
                        "-include-runtime", "-d", "trial.jar"], cwd=tmp, check=True)
        subprocess.run(["java", "-jar", "trial.jar"], cwd=tmp, check=True)
