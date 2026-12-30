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
import java.lang.reflect.Modifier;
import java.util.WeakHashMap;

/** 每个面板仅保留一份监听器，热重载时统一还原。 */
final class DialogPanelBackground {
    private final String key;
    // 面板持有监听器。热重载队列不应延长已关闭面板及其背景的生命周期。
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

    // 系统视图的材质接口可以共用。圆角接口属于宿主类，只保留到面板分离。
    private record Property(Method read, Method write) {
        static final Property MATERIAL = resolve(View.class, "PassWindowBlurEnabled", boolean.class);

        static Property resolve(Class<?> type, String name, Class<?> value) {
            try {
                Method read = type.getMethod("get" + name);
                Method write = type.getMethod("set" + name, value);
                if (read.getReturnType() != value || (value == float.class && write.getReturnType() != void.class)
                    || Modifier.isStatic(read.getModifiers())
                    || Modifier.isStatic(write.getModifiers())) return null;
                return new Property(read, write);
            } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
                return null;
            }
        }
    }

    private final class Binding implements View.OnAttachStateChangeListener {
        private Drawable installed;
        private Drawable previous;
        private Property corners;
        private boolean restoreMaterial;
        private float radius;
        private Float originalRadius;

        // 下载管理的延迟材质任务会把当前背景设为全透明。仅在新面板已装上
        // 自定义背景时暂停它，弹窗后景模糊属于窗口，保持原设置。
        private void updateMaterial(View panel, boolean restore) {
            if (corners == null || (restore && !restoreMaterial)) return;
            Property material = Property.MATERIAL;
            if (material == null) return;
            try {
                boolean active = (boolean) material.read().invoke(panel);
                if (active == restore) return;
                material.write().invoke(panel, restore);
                restoreMaterial = !restore;
            } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
                // 部分系统虽提供同名方法，调用时仍可能拒绝。圆角和普通背景继续工作。
            }
        }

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
                updateMaterial(panel, false);
                updateCorners(panel, false);
                return;
            }
            try {
                BlurUtils.PanelStyle style = BlurUtils.createPanelStyle(panel, key);
                if (closed || style == null) return;
                previous = panel.getBackground();
                panel.setBackground(style.background());
                installed = style.background();
                Class<?> type = panel.getClass();
                if ("miuix.appcompat.internal.widget.DialogParentPanel2".equals(type.getName())) {
                    corners = Property.resolve(type, "CornerRadius", float.class);
                }
                radius = style.radius();
                updateMaterial(panel, false);
                updateCorners(panel, false);
            } catch (Exception | LinkageError ignored) {
                // 创建模糊背景失败时保留原面板。
            }
        }

        @Override
        public void onViewDetachedFromWindow(View panel) {
            if (installed != null && panel.getBackground() == installed) panel.setBackground(previous);
            updateMaterial(panel, true);
            restoreMaterial = false;
            updateCorners(panel, true);
            originalRadius = null;
            corners = null;
            installed = null;
            previous = null;
        }
    }
}
