// SPDX-License-Identifier: AGPL-3.0-or-later
package com.sevtinge.hyperceiler.libhook.rules.various.dialog;

import android.graphics.drawable.Drawable;
import android.os.Handler;
import android.os.Looper;
import android.view.View;

import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import com.sevtinge.hyperceiler.libhook.utils.hookapi.blur.BlurUtils;

import java.lang.ref.WeakReference;
import java.lang.reflect.Method;
import java.util.WeakHashMap;

/** One listener per panel and a single cleanup for the entire hook generation. */
final class DialogPanelBackground {
    private final String key;
    // The panel itself holds its listener. Neither the view nor its drawables should
    // be kept alive by the reload queue after a dialog is dismissed.
    private final WeakHashMap<View, WeakReference<Binding>> bindings = new WeakHashMap<>();
    private volatile boolean closed;

    DialogPanelBackground(String key) {
        this.key = key;
        BaseHook.registerHotReloadCleanup(this::close);
    }

    void bind(View panel) {
        if (closed || Looper.myLooper() != Looper.getMainLooper()) return;
        WeakReference<Binding> ref = bindings.get(panel);
        Binding binding = ref == null ? null : ref.get();
        if (binding == null) {
            binding = new Binding();
            panel.addOnAttachStateChangeListener(binding);
            bindings.put(panel, new WeakReference<>(binding));
        }
        if (panel.isAttachedToWindow()) binding.onViewAttachedToWindow(panel);
    }

    private void close() {
        closed = true;
        if (Looper.myLooper() == Looper.getMainLooper()) release();
        else new Handler(Looper.getMainLooper()).post(this::release);
    }

    private void release() {
        bindings.forEach((panel, ref) -> {
            Binding binding = ref.get();
            if (binding != null) {
                panel.removeOnAttachStateChangeListener(binding);
                binding.onViewDetachedFromWindow(panel);
            }
        });
        bindings.clear();
    }

    // 新版面板在绘制背景前裁剪整个画布。只有确认读写接口成对存在时才调整外层。
    private record Corners(Method read, Method write) {
        static Corners resolve(View panel) {
            Class<?> type = panel.getClass();
            if (!"miuix.appcompat.internal.widget.DialogParentPanel2".equals(type.getName())) return null;
            try {
                Method read = type.getMethod("getCornerRadius");
                Method write = type.getMethod("setCornerRadius", float.class);
                return read.getReturnType() == float.class && write.getReturnType() == void.class
                    ? new Corners(read, write) : null;
            } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
                return null;
            }
        }
    }

    private final class Binding implements View.OnAttachStateChangeListener {
        private Drawable installed;
        private Drawable previous;
        private Corners corners;
        private float radius;
        private Float originalRadius;

        private void updateCorners(View panel, boolean restore) {
            if (corners == null || (restore && originalRadius == null)) return;
            try {
                float current = (float) corners.read().invoke(panel);
                if (restore) {
                    // 宿主另行改过圆角时，保留它的新值。
                    if (current == radius) corners.write().invoke(panel, originalRadius);
                } else if (current != radius) {
                    originalRadius = current;
                    corners.write().invoke(panel, radius);
                }
            } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
                // 保留普通背景，单独的裁剪接口异常不影响旧面板。
            }
        }

        @Override
        public void onViewAttachedToWindow(View panel) {
            if (closed) return;
            if (installed != null && panel.getBackground() == installed) {
                updateCorners(panel, false);
                return;
            }
            try {
                BlurUtils.PanelStyle style = BlurUtils.createPanelStyle(panel, key);
                if (closed || style == null) return;
                previous = panel.getBackground();
                panel.setBackground(style.background());
                installed = style.background();
                corners = Corners.resolve(panel);
                radius = style.radius();
                updateCorners(panel, false);
            } catch (Exception | LinkageError ignored) {
                // Some host builds lack the requested blur drawable. Preserve their panel.
            }
        }

        @Override
        public void onViewDetachedFromWindow(View panel) {
            if (installed != null && panel.getBackground() == installed) panel.setBackground(previous);
            updateCorners(panel, true);
            originalRadius = null;
            corners = null;
            installed = null;
            previous = null;
        }
    }
}
