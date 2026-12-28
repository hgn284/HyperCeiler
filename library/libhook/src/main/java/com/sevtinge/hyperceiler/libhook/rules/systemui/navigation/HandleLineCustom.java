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
package com.sevtinge.hyperceiler.libhook.rules.systemui.navigation;

import static com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.System.isHyperOSVersion;

import android.graphics.RectF;
import android.view.View;

import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import com.sevtinge.hyperceiler.common.log.XposedLog;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;

import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;

public class HandleLineCustom extends BaseHook {
    @Override
    public void init() {
        float mNavigationHandleRadius = (float) PrefsBridge.getInt("system_ui_navigation_handle_custom_thickness", 185) / 100;
        try {
            setDensityReplacement("com.android.systemui", "dimen", "navigation_handle_radius", mNavigationHandleRadius);
        } catch (Exception e) {
            XposedLog.w(TAG, getPackageName(), e.toString());
        }
        int mNavigationHandleLightColor =
                PrefsBridge.getInt("system_ui_navigation_handle_custom_color", -872415232);
        int mNavigationHandleDarkColor =
                PrefsBridge.getInt("system_ui_navigation_handle_custom_color_dark", -1);
        setObjectReplacement("com.android.systemui", "color",
                "navigation_bar_home_handle_dark_color", mNavigationHandleLightColor);
        setObjectReplacement("com.android.systemui", "color",
                "navigation_bar_home_handle_light_color", mNavigationHandleDarkColor);

        if (isHyperOSVersion(4f)) installBoundsCorrection();
    }

    private void installBoundsCorrection() {
        Class<?> type = findClassIfExists("com.android.systemui.navigationbar.gestural.NavigationHandle");
        if (type == null || !View.class.isAssignableFrom(type)) return;
        try {
            Method compute = type.getDeclaredMethod("computePillGeometry", boolean.class);
            Field bounds = type.getDeclaredField("mLastPillRect");
            if (compute.getReturnType() != void.class || Modifier.isStatic(compute.getModifiers())
                    || bounds.getType() != RectF.class || Modifier.isStatic(bounds.getModifiers())) return;
            bounds.setAccessible(true);
            hookMethod(compute, new IMethodHook() {
                @Override
                public void after(HookParam param) {
                    if (!Boolean.TRUE.equals(param.getArgs()[0])) return;
                    View handle = (View) param.getThisObject();
                    try {
                        fitPill((RectF) bounds.get(handle), handle.getHeight());
                    } catch (IllegalAccessException ignored) {
                        // Leave the host's geometry intact if the field becomes inaccessible.
                    }
                }
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            // Other SystemUI layouts still use the radius and color resources above.
        }
    }

    // OS4 subtracts both the bottom inset and the full diameter from the view
    // height. A compact navigation bar can therefore cut off the top of the pill.
    static void fitPill(RectF pill, int height) {
        if (pill == null || height <= 0 || pill.isEmpty() || pill.top >= 0) return;
        float diameter = pill.height();
        if (!Float.isFinite(diameter) || diameter > height || diameter > pill.width()) return;
        pill.offset(0f, (height - diameter) * 0.5f - pill.top);
    }
}
