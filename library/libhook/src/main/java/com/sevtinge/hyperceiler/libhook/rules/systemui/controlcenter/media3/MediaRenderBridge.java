// SPDX-License-Identifier: AGPL-3.0-or-later
package com.sevtinge.hyperceiler.libhook.rules.systemui.controlcenter.media3;

import android.os.Looper;
import android.widget.SeekBar;
import com.sevtinge.hyperceiler.libhook.utils.hookapi.systemui.controlcenter.progress.SquigglySeekBar;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;

/** One notification or island holder. Native listeners and render state remain with SystemUI. */
final class MediaRenderBridge {
    private static final String BASE = "com.android.systemui.statusbar.notification.mediacontrol.";
    private static final String ISLAND = "com.android.systemui.statusbar.notification.mediaisland.";
    private static final String LISTENER =
        "com.android.systemui.media.controls.ui.viewmodel.SeekBarViewModel$SeekBarChangeListener";
    interface Bars {
        /** Only create for a successfully attached holder with a working native listener. */
        SeekBar resolve(Object holder, boolean create);
    }
    final Method attach, detach, render;
    private final Field holder, state, animating, source, listener, scrubbing;
    private final Bars bars;
    private Playback playback;
    private boolean playbackChecked;

    static MediaRenderBridge probe(Class<?> controller, Bars bars) {
        if (controller == null || bars == null || !controller.getName().equals(BASE+"MiuiMediaViewControllerImpl"))
            return null;
        try {
            return new MediaRenderBridge(controller, bars, false, false);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            return null;
        }
    }

    /** Verify both roles before registering any callbacks. A missing runtime dummy is valid. */
    static MediaRenderBridge[] probeIsland(Class<?> cls, Bars bars) {
        if (cls == null || bars == null || !cls.getName().equals(ISLAND+"MiuiIslandMediaViewBinderImpl"))
            return null;
        try {
            MediaRenderBridge main = new MediaRenderBridge(cls, bars, true, false);
            MediaRenderBridge dummy = new MediaRenderBridge(cls, bars, true, true);
            Method changed = cls.getMethod("seekBarChanged", main.state.getType(), main.holder.getType(), boolean.class);
            if (Modifier.isStatic(changed.getModifiers()) || changed.getReturnType()!=void.class
                    || !main.attach.equals(dummy.attach) || !main.render.equals(dummy.render)) return null;
            return new MediaRenderBridge[]{main, dummy};
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            return null;
        }
    }

    private MediaRenderBridge(Class<?> cls, Bars bars, boolean island, boolean dummy) throws ReflectiveOperationException {
        this.bars = bars;
        holder = cls.getField(dummy ? "dummyHolder" : "holder");
        state = cls.getField(dummy ? "dummySeekBarRenderState" : "seekBarRenderState");
        animating = island ? null : cls.getField("panelAnimating");
        source = holder.getType().getField("seekBar");
        listener = source.getType().getField("mOnSeekBarChangeListener");
        scrubbing = state.getType().getField("scrubbing");
        attach = island ? cls.getMethod("attach", holder.getType(), holder.getType())
                        : cls.getMethod("attach", holder.getType());
        detach = cls.getMethod("detach");
        render = cls.getMethod("onRenderState", state.getType());
        for (Field f : new Field[]{holder, state, animating, source, listener, scrubbing}) {
            if (f!=null && Modifier.isStatic(f.getModifiers())) throw new NoSuchFieldException(f.getName());
        }
        for (Method m : new Method[]{attach, detach, render}) {
            if (Modifier.isStatic(m.getModifiers())) throw new NoSuchMethodException(m.getName());
        }
        String expected = island ? ISLAND+"MiuiIslandMediaViewHolder" : BASE+"MiuiMediaViewHolder";
        if (!holder.getType().getName().equals(expected)
                || !state.getType().getName().equals(BASE+"MiuiSeekBarRenderState")
                || !source.getType().getName().equals("miuix.miuixbasewidget.widget.HyperProgressSeekBar")
                || !SeekBar.class.isAssignableFrom(source.getType())
                || listener.getType()!=SeekBar.OnSeekBarChangeListener.class
                || (!island && animating.getType()!=boolean.class) || scrubbing.getType()!=boolean.class
                || attach.getReturnType()!=void.class || detach.getReturnType()!=void.class
                || render.getReturnType()!=void.class) throw new NoSuchFieldException();
    }

    /** Pass the original argument only after a successful attach. */
    SeekBar attached(Object owner, Object argument) {
        if (!main() || owner==null || argument==null) return null;
        try {
            if (holder.get(owner)!=argument) return null;
            SeekBar nativeBar = (SeekBar) source.get(argument);
            if (nativeBar==null) return null;
            Object callback = listener.get(nativeBar);
            if (!(callback instanceof SeekBar.OnSeekBarChangeListener)
                    || !LISTENER.equals(callback.getClass().getName())) return null;
            SeekBar custom = bars.resolve(argument,true);
            if (!replaced(nativeBar,custom)) return null;
            custom.setOnSeekBarChangeListener((SeekBar.OnSeekBarChangeListener) callback);
            custom.setVisibility(nativeBar.getVisibility());
            copy(nativeBar, custom, false);
            // 复用条在收到本次绑定的有效渲染前保持静止。
            if (custom instanceof SquigglySeekBar wave) wave.setAnimate(false);
            return custom;
        } catch (IllegalAccessException | RuntimeException | LinkageError ignored) { return null; }
    }

    /** The platform updates its own holder and commits seekBarRenderState after apply(). */
    void rendered(Object owner, Object argument) {
        if (!main() || owner==null || argument==null) return;
        try {
            if ((animating!=null && animating.getBoolean(owner)) || state.get(owner)!=argument) return;
            Object current = holder.get(owner);
            if (current==null) return;
            SeekBar nativeBar = (SeekBar) source.get(current);
            SeekBar custom = bars.resolve(current,false);
            if (!replaced(nativeBar,custom)) return;
            boolean dragging = scrubbing.getBoolean(argument);
            copy(nativeBar,custom,dragging);
            if (custom instanceof SquigglySeekBar wave) syncWave(owner, argument, wave, dragging);
        } catch (IllegalAccessException | RuntimeException | LinkageError ignored) { }
    }

    /** Must be called before detach() clears holder. Do not create a bar on this path. */
    void detaching(Object owner) {
        if (!main() || owner==null) return;
        try {
            Object current = holder.get(owner);
            if (current==null) return;
            SeekBar custom = bars.resolve(current,false);
            if (custom!=null && custom!=source.get(current)) {
                custom.setOnSeekBarChangeListener(null);
                if (custom instanceof SquigglySeekBar wave) wave.setAnimate(false);
            }
        } catch (IllegalAccessException | RuntimeException | LinkageError ignored) { }
    }

    private void syncWave(Object owner, Object committed, SquigglySeekBar wave, boolean dragging) {
        boolean play = false;
        try {
            // 只在首次遇到波浪条时解析字段。结构不兼容时保留原有进度同步。
            if (!playbackChecked) {
                playbackChecked = true;
                playback = new Playback(attach.getDeclaringClass(), state.getType());
            }
            if (playback != null && !dragging && !wave.isPressed()) {
                play = playback.playing(owner, committed, wave);
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            // 缺少可信播放状态时不根据进度猜测。
        }
        wave.setAnimate(play);
    }

    private static final class Playback {
        private final Field progressOwner, lastState, model, stream;
        private final Field playing, listening, enabled, scrubbing, seekAvailable, duration, durationMs;
        private final Method value;

        Playback(Class<?> owner, Class<?> render) throws ReflectiveOperationException {
            progressOwner = member(owner, "seekBarProgressOwner");
            Class<?> source = progressOwner.getType();
            lastState = member(source, "_seekBarRenderState");
            model = member(source, "seekBarViewModel");
            stream = member(model.getType(), "_progress");
            value = stream.getType().getMethod("getValue");
            if (Modifier.isStatic(value.getModifiers()) || value.getReturnType().isPrimitive()
                    || lastState.getType() != render)
                throw new NoSuchFieldException();
            Class<?> data = Class.forName(model.getType().getName() + "$Progress", false, owner.getClassLoader());
            playing = member(data, "playing");
            listening = member(data, "listening");
            enabled = member(data, "enabled");
            scrubbing = member(data, "scrubbing");
            seekAvailable = member(data, "seekAvailable");
            duration = member(data, "duration");
            durationMs = member(render, "durationMs");
            // 遇到同名异型字段，在首次解析时退出，避免每帧反射抛错。
            if (playing.getType() != boolean.class || listening.getType() != boolean.class
                    || enabled.getType() != boolean.class || scrubbing.getType() != boolean.class
                    || seekAvailable.getType() != boolean.class || duration.getType() != int.class
                    || durationMs.getType() != int.class) throw new NoSuchFieldException();
        }

        private static Field member(Class<?> type, String name) throws NoSuchFieldException {
            Field field = type.getField(name);
            if (Modifier.isStatic(field.getModifiers())) throw new NoSuchFieldException(name);
            return field;
        }

        boolean playing(Object owner, Object committed, SquigglySeekBar wave) throws ReflectiveOperationException {
            Object source = progressOwner.get(owner);
            if (source == null || lastState.get(source) != committed) return false;
            // 读取已经分发的进度，避免后台待提交的数据提前影响旧卡片。
            Object viewModel = model.get(source);
            Object progress = viewModel == null ? null : stream.get(viewModel);
            Object data = progress == null ? null : value.invoke(progress);
            if (!enabled.getDeclaringClass().isInstance(data) || !enabled.getBoolean(data) || scrubbing.getBoolean(data)
                    || duration.getInt(data) != durationMs.getInt(committed)) return false;
            boolean seek = seekAvailable.getBoolean(data);
            if (seek && !wave.isEnabled()) return false;
            boolean transition = !seek;
            if (wave.getTransitionEnabled() != transition) wave.setTransitionEnabled(transition);
            return playing.getBoolean(data) && listening.getBoolean(data);
        }
    }

    private static boolean main() { return Looper.myLooper()==Looper.getMainLooper(); }
    private static boolean replaced(SeekBar original, SeekBar custom) {
        return original!=null && custom!=null && original!=custom && original.getParent()==null
            && custom.getParent()!=null;
    }
    private static void copy(SeekBar from, SeekBar to, boolean scrubbing) {
        if (to.isEnabled()!=from.isEnabled()) to.setEnabled(from.isEnabled());
        if (from.isEnabled() && (scrubbing || to.isPressed())) return;
        if (to.getMax()!=from.getMax()) to.setMax(from.getMax());
        if (to.getProgress()!=from.getProgress()) to.setProgress(from.getProgress());
    }
}
