#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""用 JVM 加载文件管理器的真实文件名回调，核对目标控件和异常布局。

需要 JDK 17 及以上版本。使用 kotlinc 或通过 --kotlin-lib 指定 Kotlin 编译器目录。
用 --hooks 选择其他工作树的 rules/fileexplorer 目录。此测试不模拟 Android 手势。
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


FIXTURES = {
    "Label": """
package android.widget
open class TextView(var selectable: Boolean = false, single: Boolean = false) {
    var selectionWrites = 0
    var lineWrites = 0
    fun setTextIsSelectable(enabled: Boolean) { selectionWrites++; selectable = enabled }
    var isSingleLine = single
        set(value) { lineWrites++; field = value }
}
""",
    "Prefs": """
package com.sevtinge.hyperceiler.common.utils
object PrefsBridge {
    var select = false
    var single = false
    fun getBoolean(name: String) = when (name) {
        "file_explorer_can_selectable" -> select
        "file_explorer_is_single_line" -> single
        else -> error("意外的设置键 $name")
    }
}
""",
    "Log": """
package com.sevtinge.hyperceiler.common.log
object XposedLog { fun w(tag: String, message: String, failure: Throwable) {} }
""",
    "Base": """
package com.sevtinge.hyperceiler.libhook.base
abstract class BaseHook {
    abstract fun init()
    val TAG = "测试"
    fun findClassIfExists(name: String): Class<*>? {
        if (name == broken) throw failure
        return owners[name]
    }
    companion object {
        val owners = mutableMapOf<String, Class<*>>()
        var broken: String? = null
        var failure: Throwable = NoClassDefFoundError()
    }
}
""",
    "Hook": """
package io.github.lingqiqi5211.ezhooktool.xposed.dsl
import java.lang.reflect.Method
class Param(val thisObject: Any, val hasThrowable: Boolean = false)
val hooks = mutableMapOf<Method, (Param) -> Unit>()
fun Method.createAfterHook(callback: (Param) -> Unit) {
    check(hooks.put(this, callback) == null) { "重复注册 $this" }
}
""",
    "Test": """
import android.widget.TextView
import com.sevtinge.hyperceiler.common.utils.PrefsBridge
import com.sevtinge.hyperceiler.libhook.base.BaseHook
import com.sevtinge.hyperceiler.libhook.rules.fileexplorer.SelectName
import io.github.lingqiqi5211.ezhooktool.xposed.dsl.*

class Label(enabled: Boolean) : TextView(enabled, enabled)
open class Item {
    // 让图标及说明文字也能接受同样的操作，才能识别误改其他控件。
    val mFileIcon = TextView()
    val mFileSummary = TextView()
}
open class FileListItem(private val mFileNameTextView: TextView?) : Item() {
    fun onFinishInflate() {}
}
class FileListItemWithFav(label: Label?) : FileListItem(label)
class FileGridItem(private val mFileNameTextView: Label?) : Item() { fun onFinishInflate() {} }
class DocsGridItemWithFav(private val mFileNameTextView: Label?) : Item() { fun onFinishInflate() {} }
class ListItemView(private val mFileName: Label?) : Item() { fun onFinishInflate() {} }
class GridItemView(private val mFileName: Label?) : Item() { fun onFinishInflate() {} }

class MissingField { fun onFinishInflate() {} }
class WrongType(private val mFileNameTextView: Any) { fun onFinishInflate() {} }
class StaticField {
    companion object { @JvmField val mFileNameTextView = TextView() }
    fun onFinishInflate() {}
}
class StaticMethod(private val mFileNameTextView: TextView) {
    companion object { @JvmStatic fun onFinishInflate() {} }
}
class WrongReturn(private val mFileNameTextView: TextView) { fun onFinishInflate() = 1 }
class WrongArgs(private val mFileNameTextView: TextView) { fun onFinishInflate(arg: Int) {} }

fun TextView.unchanged() = selectionWrites == 0 && lineWrites == 0

fun main() {
    val prefix = "com.android.fileexplorer.view."
    val layouts = mapOf<Class<*>, (Label?) -> Item>(
        FileListItem::class.java to ::FileListItemWithFav,
        FileGridItem::class.java to ::FileGridItem,
        DocsGridItemWithFav::class.java to ::DocsGridItemWithFav,
        ListItemView::class.java to ::ListItemView,
        GridItemView::class.java to ::GridItemView
    )
    for (owner in layouts.keys) BaseHook.owners[prefix + owner.simpleName] = owner
    SelectName.init()
    check(hooks.size == layouts.size)
    val flags = listOf(false, true)
    for ((owner, create) in layouts) {
        val hook = hooks.getValue(owner.getDeclaredMethod("onFinishInflate"))
        for (select in flags) for (single in flags) for (initial in flags) {
            PrefsBridge.select = select
            PrefsBridge.single = single
            val label = Label(initial)
            val item = create(label)
            hook(Param(item, hasThrowable = true))
            check(label.unchanged())
            hook(Param(item))
            check(label.selectable == (initial || select) && label.isSingleLine == (initial || single))
            check(label.selectionWrites == (if (select) 1 else 0))
            check(label.lineWrites == (if (single) 1 else 0))
            check(item.mFileIcon.unchanged() && item.mFileSummary.unchanged())
        }
        val empty = create(null)
        hook(Param(empty))
        check(empty.mFileIcon.unchanged() && empty.mFileSummary.unchanged())
    }
    // 中间一种布局不兼容时，前后四种布局均应继续工作。
    val grid = prefix + "FileGridItem"
    val intact = hooks.keys.filter { it.declaringClass != FileGridItem::class.java }.toSet()
    val invalid = listOf(null, MissingField::class.java, WrongType::class.java, StaticField::class.java,
        StaticMethod::class.java, WrongReturn::class.java, WrongArgs::class.java, FileGridItem::class.java)
    for (layout in invalid) {
        hooks.clear()
        if (layout == null) BaseHook.owners.remove(grid) else BaseHook.owners[grid] = layout
        BaseHook.broken = if (layout == FileGridItem::class.java) grid else null
        SelectName.init()
        check(hooks.keys == intact) { "不兼容布局未隔离 $layout" }
    }
    // 读取字段或注册回调出错时，只跳过当前布局，后面的布局仍可正常安装。
    for (failure in listOf(SecurityException(), IllegalArgumentException(), IllegalStateException())) {
        hooks.clear()
        BaseHook.failure = failure
        SelectName.init()
        check(hooks.keys == intact) { "未能隔离布局注册错误 $failure" }
    }
    println("通过：5 种布局共 40 组开关与初始状态，空标题、异常回调、图标和说明文字保护，11 种布局异常隔离")
}
""",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hooks", type=Path)
    parser.add_argument("--kotlin-lib", type=Path)
    args = parser.parse_args()
    hooks = args.hooks or (Path(__file__).resolve().parents[2] / "library/libhook/src/main/java"
                           / "com/sevtinge/hyperceiler/libhook/rules/fileexplorer")
    sources = [(hooks / "SelectName.kt").resolve(strict=True)]
    with tempfile.TemporaryDirectory() as folder:
        cwd = Path(folder)
        for name, code in FIXTURES.items():
            fixture = cwd / f"{name}.kt"
            fixture.write_text(code, encoding="utf-8")
            sources.append(fixture)
        if args.kotlin_lib:
            lib = args.kotlin_lib.resolve(strict=True)
            stdlib = next(lib.glob("kotlin-stdlib-[0-9]*.jar"))
            compiler = ["java", "-cp", lib / "*", "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler",
                        "-no-stdlib", "-no-reflect", "-classpath", stdlib]
            out = cwd / "classes"
            run = ["java", "-cp", os.pathsep.join(map(str, (out, stdlib))), "TestKt"]
        else:
            compiler = [os.environ.get("KOTLINC") or "kotlinc", "-include-runtime"]
            out = cwd / "cases.jar"
            run = ["java", "-jar", out]
        subprocess.run([*compiler, "-jvm-target", "17", "-d", out, *sources], cwd=cwd, check=True)
        subprocess.run(run, cwd=cwd, check=True)


if __name__ == "__main__":
    main()
