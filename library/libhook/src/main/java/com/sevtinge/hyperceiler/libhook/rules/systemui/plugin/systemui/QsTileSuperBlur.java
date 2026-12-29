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
package com.sevtinge.hyperceiler.libhook.rules.systemui.plugin.systemui;

import android.content.Context;
import android.content.res.Configuration;
import android.content.res.Resources;
import android.graphics.Point;
import android.view.View;

import com.sevtinge.hyperceiler.libhook.base.BaseHook;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;

import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;

/** Apply the plugin's palettes at rest, leaving its animation and material policy in charge. */
public final class QsTileSuperBlur {
    private static final String PREFIX = "miui.systemui.controlcenter.qs.tileview.";

    private QsTileSuperBlur() {}

    public static void initQsTileSuperBlur(ClassLoader loader) {
        install(loader, false);
        install(loader, true);
    }

    private static void install(ClassLoader loader, boolean card) {
        try {
            Class<?> owner = loader.loadClass(PREFIX + (card ? "QSCardItemView" : "QSTileItemIconView"));
            if (!View.class.isAssignableFrom(owner)) return;
            Blend blend = new Blend(loader, owner, card);
            if (card) {
                Method update = owner.getDeclaredMethod("updateBlurBlendBackground", boolean.class);
                Method animate = owner.getDeclaredMethod("animateMaterialBackground", float.class);
                BaseHook.hookMethod(update, blend);
                BaseHook.hookMethod(animate, blend);
            } else {
                BaseHook.hookMethod(owner.getDeclaredMethod("applyTileBackgroundStyle", float.class, float.class), blend);
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            // Plugin generations expose the two views independently.
        }
    }

    private static Field field(Class<?> owner, String name) throws NoSuchFieldException {
        Field f = owner.getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }

    private static MethodHandle method(Class<?> owner, String name, Class<?>... parameters)
            throws ReflectiveOperationException {
        Method m = owner.getDeclaredMethod(name, parameters);
        m.setAccessible(true);
        return MethodHandles.lookup().unreflect(m);
    }

    private static final class Blend implements IMethodHook {
        private final Field state, value, disabled, card, detail, icon, pluginContext, activeColor;
        private final MethodHandle restricted, enabled, material, apply;
        private Palette palette;

        Blend(ClassLoader loader, Class<?> owner, boolean large) throws ReflectiveOperationException {
            state = field(owner, "state");
            Class<?> type = state.getType();
            value = field(type, "state");
            disabled = field(type, "disabledByPolicy");
            activeColor = large ? null : field(type, "activeBgColor");
            card = large ? null : field(owner, "card");
            detail = large ? null : field(owner, "isDetailTile");
            icon = large ? null : field(owner, "icon");
            pluginContext = large ? null : field(owner, "pluginContext");
            restricted = method(owner, "isRestrictedState");
            enabled = method(owner, large ? "getBackgroundBlendEnabled" : "getApplyBlendStyle");
            material = method(loader.loadClass("miui.systemui.controlcenter.utils.ControlCenterUtils"),
                    "getBackgroundMaterialOpenedWithoutSuperPower", Context.class);
            apply = method(loader.loadClass("miui.systemui.util.MiBlurCompat"),
                    "setMiBackgroundBlendColorConfig", View.class, ArrayList.class);
        }

        @Override
        public void after(HookParam param) {
            if (param.getThrowable() != null) return;
            Object[] args = param.getArgs();
            boolean small = icon != null;
            if (small) {
                float progress = (float) args[0];
                if (progress != 0f && progress != 1f || (float) args[1] != 0f) return;
            } else if (args[0] instanceof Float progress && progress != 1f) {
                return;
            }
            try {
                View owner = (View) param.getThisObject();
                Object current = state.get(owner);
                if (current == null || disabled.getBoolean(current)) return;
                int level = value.getInt(current);
                if (level != 1 && level != 2) return;
                if (small && (card.getBoolean(owner) || detail.getBoolean(owner)
                        || activeColor.getInt(current) == 1 || (float) args[0] != level - 1)) return;
                if ((boolean) restricted.invoke(owner) || !(boolean) enabled.invoke(owner)
                        || !(boolean) material.invoke(owner.getContext())) return;

                View target = small ? (View) icon.get(owner) : owner;
                // The icon itself uses the SystemUI context, not the plugin's resources.
                Context plugin = small ? (Context) pluginContext.get(owner) : owner.getContext();
                if (target == null || plugin == null) return;
                Resources res = plugin.getResources();
                if (palette == null || !palette.matches(res)) palette = new Palette(plugin);
                ArrayList<Point> selected = level == 2 ? palette.active : palette.normal;
                if (selected != null) apply.invoke(target, selected);
            } catch (Throwable failure) {
                if (failure instanceof VirtualMachineError fatal) throw fatal;
                if (failure instanceof ThreadDeath fatal) throw fatal;
                // Keep the original frame on unsupported plugin variants.
            }
        }
    }

    /** Same color/mode pairs as MiBlurCompat.setMiBackgroundBlendColors(View,int[]). */
    private static final class Palette {
        private final WeakReference<Resources> resources;
        private final Configuration configuration;
        final ArrayList<Point> active, normal;

        Palette(Context plugin) {
            Resources res = plugin.getResources();
            resources = new WeakReference<>(res);
            configuration = new Configuration(res.getConfiguration());
            String pkg = plugin.getPackageName();
            active = read(res, pkg, "miui_seekbar_fg_blend_colors_collapsed");
            normal = read(res, pkg, "cc_tile_default_blend_colors");
        }

        boolean matches(Resources res) {
            return resources.get() == res && configuration.equals(res.getConfiguration());
        }

        private static ArrayList<Point> read(Resources res, String pkg, String name) {
            int id = res.getIdentifier(name, "array", pkg);
            if (id == 0) return null;
            try {
                int[] values = res.getIntArray(id);
                if (values.length < 2 || values.length % 2 != 0) return null;
                ArrayList<Point> pairs = new ArrayList<>(values.length / 2);
                for (int i = 0; i < values.length; i += 2) pairs.add(new Point(values[i], values[i + 1]));
                return pairs;
            } catch (Resources.NotFoundException ignored) {
                return null;
            }
        }
    }
}
