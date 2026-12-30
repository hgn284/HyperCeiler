/*
 * This file is part of HyperCeiler.
 *
 * HyperCeiler is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as
 * published by the Free Software Foundation, either version 3 of the
 * License.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU Affero General Public License for more details.
 *
 * You should have received a copy of the GNU Affero General Public License
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.
 *
 * Copyright (C) 2023-2026 HyperCeiler Contributions
 */
package com.sevtinge.hyperceiler.libhook.rules.various.dialog;

import android.content.res.Configuration;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.FrameLayout;

import com.sevtinge.hyperceiler.common.log.XposedLog;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import com.sevtinge.hyperceiler.libhook.utils.api.DisplayUtils;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;

import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;

public class DialogCustom extends BaseHook {

    private static final String BACKGROUND = "various_dialog_bg_blur";

    public static boolean hasCustomBackground() {
        return PrefsBridge.getBoolean(BACKGROUND + "_custom_enable");
    }

    private int mDialogGravity;
    private int mDialogHorizontalMargin;
    private int mDialogBottomMargin;
    private Field mWindowField;
    private Field mParentPanelField;

    @Override
    public void init() {
        Class<?> alertControllerCls;
        if ("com.miui.home".equals(getPackageName())) {
            alertControllerCls = findClassIfExists("miui.home.lib.dialog.AlertController");
            if (alertControllerCls == null) {
                alertControllerCls = findClassIfExists("miuix.appcompat.app.AlertController");
            }
        } else {
            alertControllerCls = findClassIfExists("miuix.appcompat.app.AlertController");
        }
        if (alertControllerCls == null) {
            return;
        }

        if (PrefsBridge.getBoolean("various_dialog_window_blur")) {
            mWindowField = findFieldIfExists(alertControllerCls, "mWindow");
            if (mWindowField != null) mWindowField.setAccessible(true);
            final int blurRadius = Math.max(0, Math.min(300,
                PrefsBridge.getInt("various_dialog_window_blur_radius", 60)));
            hookAllConstructors(alertControllerCls, new IMethodHook() {
                @Override
                public void after(HookParam param) {
                    Window window = getWindow(param.getThisObject());
                    if (window != null) {
                        window.getAttributes().setBlurBehindRadius(blurRadius);
                        window.addFlags(WindowManager.LayoutParams.FLAG_BLUR_BEHIND);
                    }
                }
            });
        }

        // 后景模糊属于窗口，默认位置也可以单独启用。
        mDialogGravity = PrefsBridge.getStringAsInt("various_dialog_gravity", 0);
        boolean customBackground = hasCustomBackground();
        if (mDialogGravity == 0 && !customBackground) return;

        mParentPanelField = findFieldIfExists(alertControllerCls, "mParentPanel");
        if (mParentPanelField != null) mParentPanelField.setAccessible(true);

        if (mDialogGravity != 0) {
            mDialogHorizontalMargin = PrefsBridge.getInt("various_dialog_margin_horizontal", 0);
            mDialogBottomMargin = PrefsBridge.getInt("various_dialog_margin_bottom", 0);
        }
        DialogPanelBackground background = customBackground ? new DialogPanelBackground(BACKGROUND) : null;

        IMethodHook panelHook = new IMethodHook() {
            @Override
            public void after(HookParam param) {
                View parentPanel = getParentPanel(param.getThisObject());
                if (parentPanel == null) return;
                if (mDialogGravity != 0) applyPanelLayout(parentPanel);
                if (background != null) background.bind(parentPanel);
            }
        };

        Method setup = findPanelSetup(alertControllerCls);
        if (setup != null) {
            hookMethod(setup, panelHook);
            if (background != null && "determineCornerRadius".equals(setup.getName())) {
                hookMaterialRefresh(alertControllerCls, background);
            }
        } else {
            hookAllMethods(alertControllerCls, "updateDialogPanel", panelHook);
        }

        if (mDialogGravity == 0) return;
        try {
            hookAllMethods(alertControllerCls, "updateParentPanelMarginByWindowInsets", new IMethodHook() {
                @Override
                public void after(HookParam param) {
                    View parentPanel = getParentPanel(param.getThisObject());
                    if (parentPanel == null) return;
                    applyPanelLayout(parentPanel);
                }
            });
        } catch (Exception e) {
            XposedLog.e(TAG, getPackageName(), e);
        }
    }

    // 系统设置 37 的单选框在启动后会再应用一次材质，随后异步清空背景透明度。
    // 只更新已绑定的自定义面板，不重新计算布局，不改变列表项和窗口后景。
    private void hookMaterialRefresh(Class<?> controller, DialogPanelBackground background) {
        Method refresh = declared(controller, "setupMaterial");
        if (!isInstanceSetup(refresh)) return;
        hookMethod(refresh, new IMethodHook() {
            @Override
            public void after(HookParam param) {
                View panel = getParentPanel(param.getThisObject());
                if (panel != null) background.onMaterialChanged(panel);
            }
        });
    }

    private static Method findPanelSetup(Class<?> controller) {
        Method original = declared(controller, "setupDialogPanel", Configuration.class);
        if (original != null) return original;

        // 下载管理 1261008609 在四参数重载内装配面板。不要同时绑定无参入口。
        Method modern = declared(controller, "setupView", boolean.class, boolean.class, boolean.class, float.class);
        if (!isInstanceSetup(modern) || hasPanelUpdate(controller)) return null;

        // 带外层裁剪的面板在装配完成后才决定圆角，配置变化时也会再次执行。
        Method corner = declared(controller, "determineCornerRadius");
        return isInstanceSetup(corner) ? corner : modern;
    }

    private static boolean isInstanceSetup(Method method) {
        return method != null && method.getReturnType() == void.class && !Modifier.isStatic(method.getModifiers());
    }

    private static boolean hasPanelUpdate(Class<?> controller) {
        try {
            // 仅新版候选需要检查重叠。保留旧版所有 updateDialogPanel 重载的优先级。
            for (Method method : controller.getDeclaredMethods()) {
                if ("updateDialogPanel".equals(method.getName())) return true;
            }
            return false;
        } catch (SecurityException | LinkageError ignored) {
            return true;
        }
    }

    private static Method declared(Class<?> controller, String name, Class<?>... types) {
        try {
            return controller.getDeclaredMethod(name, types);
        } catch (NoSuchMethodException | SecurityException | LinkageError ignored) {
            return null;
        }
    }

    private Window getWindow(Object controller) {
        try {
            Object value = mWindowField != null ? mWindowField.get(controller)
                : getObjectField(controller, "mWindow");
            return value instanceof Window window ? window : null;
        } catch (IllegalAccessException | RuntimeException ignored) {
            // 窗口字段不可用或类型变化时保留原厂行为。
            return null;
        }
    }

    private View getParentPanel(Object controller) {
        try {
            Object value = mParentPanelField != null ? mParentPanelField.get(controller)
                : getObjectField(controller, "mParentPanel");
            return value instanceof View view ? view : null;
        } catch (IllegalAccessException | RuntimeException ignored) {
            return null;
        }
    }

    private void applyPanelLayout(View parentPanel) {
        if (!(parentPanel.getLayoutParams() instanceof FrameLayout.LayoutParams layoutParams)) {
            return;
        }
        boolean center = mDialogGravity == 1;
        int gravity = center ? Gravity.CENTER : Gravity.BOTTOM | Gravity.CENTER;
        // 横向两边共享一次换算。每次回调按当前密度计算，不跨配置缓存像素。
        int horizontal = mDialogHorizontalMargin == 0 ? 0 : DisplayUtils.dp2px(mDialogHorizontalMargin);
        int bottom = center || mDialogBottomMargin == 0 ? 0 : DisplayUtils.dp2px(mDialogBottomMargin);
        if (layoutParams.width == FrameLayout.LayoutParams.MATCH_PARENT && layoutParams.gravity == gravity
            && layoutParams.bottomMargin == bottom && marginsMatch(layoutParams, parentPanel, horizontal)) {
            return;
        }

        layoutParams.width = FrameLayout.LayoutParams.MATCH_PARENT;
        layoutParams.gravity = gravity;
        layoutParams.leftMargin = horizontal;
        layoutParams.rightMargin = horizontal;
        layoutParams.setMarginStart(horizontal);
        layoutParams.setMarginEnd(horizontal);
        layoutParams.bottomMargin = bottom;
        parentPanel.setLayoutParams(layoutParams);
    }

    private static boolean marginsMatch(FrameLayout.LayoutParams params, View panel, int horizontal) {
        // 系统可能只改写左右绝对边距，起止边距仍保留原值。布局方向改变时也要重新应用。
        return params.isMarginRelative() && params.getLayoutDirection() == panel.getLayoutDirection()
            && params.leftMargin == horizontal && params.rightMargin == horizontal
            && params.getMarginStart() == horizontal && params.getMarginEnd() == horizontal;
    }
}
