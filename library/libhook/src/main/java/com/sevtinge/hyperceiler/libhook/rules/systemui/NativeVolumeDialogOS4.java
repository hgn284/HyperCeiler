// SPDX-License-Identifier: AGPL-3.0-or-later
package com.sevtinge.hyperceiler.libhook.rules.systemui;

import com.sevtinge.hyperceiler.libhook.base.BaseHook;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.function.Supplier;

import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;

/** Prefer the built-in dialog, without changing the installed plugin's component state. */
public final class NativeVolumeDialogOS4 extends BaseHook {
    private static final String UI = "com.android.systemui.";
    private static final String OWNER = UI + "volume.VolumeDialogComponent";
    private static final String EXT = UI + "statusbar.policy.ExtensionControllerImpl";

    @Override
    public void init() {
        try {
            Class<?> owner = findClassIfExists(OWNER);
            Class<?> dialog = findClassIfExists(UI + "plugins.VolumeDialog");
            Class<?> fallback = findClassIfExists(UI + "volume.dialog.VolumeDialogPlugin");
            Class<?> builder = findClassIfExists(EXT + "$ExtensionBuilder");
            if (owner == null || dialog == null || fallback == null || builder == null
                || !dialog.isInterface() || !dialog.isAssignableFrom(fallback)
                || Modifier.isAbstract(fallback.getModifiers())) return;
            var ctors = owner.getDeclaredConstructors();
            if (ctors.length != 1 || ctors[0].getParameterCount() != 9) return;
            var types = ctors[0].getParameterTypes();
            if (types[8] != fallback || !EXT.equals(types[6].getName())) return;
            Method plugin = builder.getDeclaredMethod("withPlugin", Class.class);
            Method defaults = builder.getDeclaredMethod("withDefault", Supplier.class);
            if (!instanceVoid(plugin) || !instanceVoid(defaults)) return;

            // The OS4 volume component adds the built-in default immediately afterwards.
            // No other extension, including GlobalActions, should be affected.
            hookMethod(plugin, new IMethodHook() {
                @Override
                public void before(HookParam p) {
                    if (p.isSkipped() || p.getArgs().length != 1 || p.getArgs()[0] != dialog) return;
                    for (StackTraceElement frame : Thread.currentThread().getStackTrace()) {
                        if (OWNER.equals(frame.getClassName()) && "<init>".equals(frame.getMethodName())) {
                            p.setResult(null);
                            return;
                        }
                    }
                }
            });
        } catch (ReflectiveOperationException | SecurityException | LinkageError error) {
            debugCallbackError("OS4 native volume extension", error);
        }
    }

    private static boolean instanceVoid(Method method) {
        return method.getReturnType() == void.class && !Modifier.isStatic(method.getModifiers());
    }
}
