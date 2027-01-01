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
/**
 * 优化剪贴板粘贴提示 Toast
 *
 * @author LuoYunXi0407
 */
package com.sevtinge.hyperceiler.libhook.rules.lbe;

import android.content.Context;
import android.view.View;
import android.widget.TextView;

import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;

import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;

public class PasteToast extends BaseHook {
    @Override
    public void init() {
        // 澎湃 OS4 权限管理沿用原包名，但提示组件已迁移。按实际类名兼容新旧版本。
        Class<?> toastUtil = findClassIfExists("com.hyperos.security.utility.ToastUtil");
        if (toastUtil == null) toastUtil = findClassIfExists("com.lbe.security.utility.ToastUtil");
        if (toastUtil == null) return;

        findAndHookMethod(
            toastUtil,
            "initToastView",
            String.class,
            int.class,
            new IMethodHook() {

                @Override
                public void after(HookParam param) {
                    if (param == null || !(param.getResult() instanceof View view)
                            || !Integer.valueOf(1).equals(param.getArgs()[1])) return;

                    int opacity = PrefsBridge.getInt("prefs_key_lbe_paste_toast_custom_toast_opacity", 100);
                    view.setAlpha(opacity / 100f);

                    Context context = view.getContext();
                    int closeId = context.getResources().getIdentifier("closeButton", "id", "android");
                    if (closeId == 0 || !(view.findViewById(closeId) instanceof TextView btn)) return;

                    String btnStr = PrefsBridge.getString("prefs_key_lbe_paste_toast_custom_close_button_text_custom", "");
                    if (btnStr != null && !btnStr.isEmpty()) btn.setText(btnStr);

                    if (PrefsBridge.getBoolean("prefs_key_lbe_paste_toast_custom_close_button_to_close", false)) {
                        btn.setOnClickListener(v -> {
                            View root = view;
                            root.setVisibility(View.GONE);

                            root.setAlpha(0f);

                            try {
                                Object wm = context.getSystemService(Context.WINDOW_SERVICE);
                                callMethod(wm, "removeView", root);
                            } catch (Throwable ignored) {
                            }

                        });
                    }
                }
            }
        );
    }
}
