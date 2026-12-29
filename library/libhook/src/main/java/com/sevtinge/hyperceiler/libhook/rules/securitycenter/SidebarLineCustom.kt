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
package com.sevtinge.hyperceiler.libhook.rules.securitycenter

import android.app.Application
import android.content.Context
import android.content.res.Resources
import android.graphics.Paint
import android.graphics.drawable.Drawable
import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook
import java.lang.reflect.Method
import java.lang.reflect.Modifier
import com.sevtinge.hyperceiler.common.log.XposedLog
import com.sevtinge.hyperceiler.common.utils.PrefsBridge
import com.sevtinge.hyperceiler.libhook.base.BaseHook
import com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.System.isHyperOSVersion

/** 设置页和手机管家共用相同的资源判定。 */
object SidebarLineColors {
    const val PACKAGE = "com.miui.securitycenter"
    const val BASE = "sidebar_line_color"

    /** 三种颜色都归当前手机管家所有且可读时才支持自定义。 */
    @JvmStatic
    fun supported(res: Resources): Boolean = read(res) != null

    /** 注册前一次读完原色，避免读到已经替换过的值。 */
    fun read(res: Resources): IntArray? {
        return try {
            val names = arrayOf(BASE, "${BASE}_dark", "${BASE}_light")
            IntArray(names.size) { index ->
                val id = res.getIdentifier(names[index], "color", PACKAGE)
                if (id == 0 || res.getResourcePackageName(id) != PACKAGE) return null
                res.getColor(id, null)
            }
        } catch (_: RuntimeException) {
            null
        }
    }
}

object SidebarLineCustom : BaseHook() {
    private const val SIDEBAR = "com.miui.dock.sidebar."

    /** 同一套映射只处理手机管家原色，未知颜色保持不变。 */
    private class Palette(
        val original: IntArray,
        val selected: IntArray
    ) {
        fun replace(color: Int): Int = when (color) {
            original[0] -> selected[0]
            original[1] -> selected[1]
            original[2] -> selected[2]
            else -> color
        }
    }

    /** 只接受提示线自身的颜色访问器，避开描边画笔和其他同色控件。 */
    private fun accessor(owner: Class<*>, result: Class<*>, vararg args: Class<*>): Method? =
        owner.declaredMethods.singleOrNull {
            Modifier.isStatic(it.modifiers) && it.returnType == result && it.parameterTypes.contentEquals(args)
        }?.apply { isAccessible = true }

    private fun installDrawable(context: Context, palette: Palette): Boolean {
        if (Application.getProcessName() != "${SidebarLineColors.PACKAGE}:ui") return false
        val colors = palette.original
        if (colors[0] == colors[1] || colors[1] == colors[2] || colors[2] == colors[0]) return false
        val params = findClassIfExists(SIDEBAR + "SidebarColorParams", context.classLoader) ?: return false
        val owner = sequenceOf("SidebarLineDrawable", "f")
            .mapNotNull { findClassIfExists(SIDEBAR + it, context.classLoader) }
            .singleOrNull { type ->
                Drawable::class.java.isAssignableFrom(type) && type.declaredFields.count { it.type == params } == 1
            } ?: return false
        val int = Int::class.javaPrimitiveType!!
        val constructor = owner.declaredConstructors.singleOrNull { member ->
            val args = member.parameterTypes
            args.size == 3 && args[0] == Context::class.java && args[1] == int && args[2].name.startsWith(SIDEBAR)
        } ?: return false
        val getColor = accessor(owner, int, owner) ?: return false
        val setColor = accessor(owner, Void.TYPE, owner, int) ?: return false
        val getPaint = accessor(owner, Paint::class.java, owner) ?: return false
        // 颜色动画仅在目标改变时启动。排除 Drawable.setAlpha，不拦截逐帧绘制。
        val update = owner.declaredMethods.singleOrNull {
            !Modifier.isStatic(it.modifiers) && it.name != "setAlpha" && it.returnType == Void.TYPE &&
                it.parameterTypes.singleOrNull() == int
        } ?: return false

        val initial = findAndHookConstructor(owner, Context::class.java, int, constructor.parameterTypes[2],
            object : IMethodHook {
                override fun after(param: HookParam) {
                    val line = param.thisObject
                    try {
                        val color = getColor.invoke(null, line) as Int
                        val paint = getPaint.invoke(null, line) as? Paint ?: return
                        val replacement = palette.replace(color)
                        // 初次绘制可能取默认色，也可能取浅色。同步动画起点和画笔，保留原生透明态。
                        if (color != replacement) {
                            setColor.invoke(null, line, replacement)
                            if (paint.color == color) paint.color = replacement
                        }
                    } catch (error: ReflectiveOperationException) {
                        XposedLog.e(TAG, SidebarLineColors.PACKAGE, "读取提示线初始颜色失败", error)
                    }
                }
            }) ?: return false
        var installed = false
        try {
            installed = hookMethod(update, object : IMethodHook {
                override fun before(param: HookParam) {
                    val color = param.args[0] as? Int ?: return
                    val mapped = palette.replace(color)
                    if (mapped != color) param.args[0] = mapped
                }
            }) != null
            return installed
        } finally {
            if (!installed) initial.unhook()
        }
    }
    /** 旧系统保留原路径，四代在目标应用取得上下文后选择单一实现。 */
    override fun init() {
        val default = PrefsBridge.getInt("security_center_sidebar_line_color_default", -1294740525)
        val dark = PrefsBridge.getInt("security_center_sidebar_line_color_dark", -6842473)
        val light = PrefsBridge.getInt("security_center_sidebar_line_color_light", -872415232)
        val pkg = SidebarLineColors.PACKAGE
        val base = SidebarLineColors.BASE
        if (!isHyperOSVersion(4f)) {
            setResReplacement(pkg, "color", base, default)
            setResReplacement(pkg, "color", "${base}_dark", light)
            setResReplacement(pkg, "color", "${base}_light", dark)
            return
        }

        var registered = false
        runOnApplicationAttach { context ->
            if (!registered && context.packageName == pkg) {
                val original = SidebarLineColors.read(context.resources)
                if (original != null) {
                    registered = true
                    val palette = Palette(original, intArrayOf(default, dark, light))
                    if (!tryDrawable(context, palette)) {
                        // 未识别的组件保留按资源名称替换的路径，不能让同一个颜色被转换两次。
                        setObjectReplacement(pkg, "color", base, default)
                        setObjectReplacement(pkg, "color", "${base}_dark", dark)
                        setObjectReplacement(pkg, "color", "${base}_light", light)
                    }
                }
            }
        }
    }

    private fun tryDrawable(context: Context, palette: Palette): Boolean = try {
        installDrawable(context, palette)
    } catch (_: Exception) {
        false
    } catch (_: LinkageError) {
        false
    }
}
