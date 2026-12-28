/* SPDX-License-Identifier: AGPL-3.0-or-later */
package com.sevtinge.hyperceiler.libhook.rules.camera;

import android.app.Application;
import android.graphics.Rect;
import android.util.Log;
import android.widget.TextView;

import com.sevtinge.hyperceiler.libhook.BuildConfig;
import com.sevtinge.hyperceiler.libhook.base.BaseHook;

import java.lang.ref.WeakReference;
import java.util.concurrent.atomic.AtomicInteger;

import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;

/** Check the rendered control's own state in debug builds. Never sample the preview,
 * read text, or emit a user-selected color. Missing samples are inconclusive.
 */
public final class CameraAccentTrace {
    private CameraAccentTrace() {}

    public static void install() {
        if (!BuildConfig.DEBUG) return;
        try {
            if (!"com.android.camera".equals(Application.getProcessName())) return;
            Class<?> type = BaseHook.findClassIfExists("com.android.camera.ui.ColorActivateTextView");
            if (type == null || !TextView.class.isAssignableFrom(type)) return;
            AtomicInteger remaining = new AtomicInteger(12);
            BaseHook.findAndHookMethod(type, "setActivated", boolean.class, new IMethodHook() {
                @Override
                public void after(HookParam param) {
                    try {
                        if (remaining.get() <= 0 || param.isSkipped() || param.getHasThrowable()
                            || !(param.getThisObject() instanceof TextView view)
                            || !view.isActivated() || remaining.getAndDecrement() <= 0) return;
                        WeakReference<TextView> ref = new WeakReference<>(view);
                        for (int i = 1; i <= 3; ++i) {
                            view.postDelayed(() -> sample(ref.get()), i * 1000L);
                        }
                    } catch (Throwable ignored) {
                        // Observation only.
                    }
                }
            });
        } catch (Throwable ignored) {
            // Missing or incompatible camera UI.
        }
    }

    private static void sample(TextView view) {
        try {
            if (view == null || !view.isActivated() || !view.isShown() || !view.hasWindowFocus()
                || view.getAlpha() <= 0f || !view.getGlobalVisibleRect(new Rect())) return;
            String status = switch (view.getCurrentTextColor()) {
                case 0xff18cea4 -> "ACCENT_A";
                case 0xff7134ef -> "ACCENT_B";
                default -> "ACCENT_OTHER";
            };
            Log.i("HCTargetPath", status);
        } catch (Throwable ignored) {
            // Observation only.
        }
    }
}
