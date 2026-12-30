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
package com.sevtinge.hyperceiler.libhook.rules.systemui.controlcenter.tiles;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.database.ContentObserver;
import android.net.Uri;
import android.os.Handler;
import android.provider.Settings;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;

import com.sevtinge.hyperceiler.libhook.R;
import com.sevtinge.hyperceiler.libhook.appbase.systemui.TileConfig;
import com.sevtinge.hyperceiler.libhook.appbase.systemui.TileContext;
import com.sevtinge.hyperceiler.libhook.appbase.systemui.TileState;
import com.sevtinge.hyperceiler.libhook.appbase.systemui.TileUtils;
import com.sevtinge.hyperceiler.common.log.XposedLog;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import com.sevtinge.hyperceiler.common.utils.ShellUtils;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.File;
import java.io.FileReader;
import java.io.FileWriter;
import java.io.IOException;
import java.lang.ref.WeakReference;
import java.util.Objects;

public class SunlightModeTile extends TileUtils {

    // ==================== 常量定义 ====================

    private static final String TILE_NAME = "custom_SUN";

    // 亮度文件路径
    private static final String BRIGHTNESS_FILE_PRIMARY = "/sys/class/mi_display/disp-DSI-0/brightness_clone";
    private static final String BRIGHTNESS_FILE_SECONDARY = "/sys/class/backlight/panel0-backlight/brightness";

    // 系统设置键
    private static final String SETTING_SCREEN_BRIGHTNESS = "screen_brightness";
    private static final String SETTING_SCREEN_BRIGHTNESS_ENABLE = "screen_brightness_enable";
    private static final String SETTING_SCREEN_BRIGHTNESS_MODE = "screen_brightness_mode";
    private static final String SETTING_SCREEN_BRIGHTNESS_CUSTOM_MODE = "screen_brightness_custom_mode";
    private static final String SETTING_SUNLIGHT_MODE = "sunlight_mode";

    // 附加字段键
    private static final String FIELD_CONTENT_OBSERVER = "sunlight_content_observer";
    // 亮度 0 是有效读数，不能用它代表读取失败或未保存。
    private static final int UNKNOWN_BRIGHTNESS = -1;

    // ==================== 运行模式枚举 ====================

    /**
     * 运行模式
     */
    private enum Mode {
        /** 系统阳光模式 */
        SYSTEM_SUNLIGHT,
        /** 强制最高亮度（直接写文件） */
        FORCE_MAX_BRIGHTNESS,
        /** 自定义亮度（Shell 命令） */
        CUSTOM_BRIGHTNESS_SHELL,
        /** 系统 API 最高亮度 */
        SYSTEM_API_MAX_BRIGHTNESS
    }

    // ==================== 状态字段 ====================

    private Mode mMode = Mode.SYSTEM_SUNLIGHT;
    private String mBrightnessPath = null;
    private ScreenOffReceiver mScreenOffReceiver;
    private int mCustomBrightness = 2048;

    // 运行时状态（使用 volatile 保证多线程可见性）
    private volatile int mLastBrightness = UNKNOWN_BRIGHTNESS;
    private volatile int mTargetBrightness = UNKNOWN_BRIGHTNESS;
    private volatile boolean mIsListeningBroadcast = false;
    private volatile boolean mIsSunlightActive = false;
    private volatile boolean mRestoreAutoBrightness;

    // 磁贴实例引用（用于从广播接收器刷新状态）
    private WeakReference<Object> mTileInstanceRef;

    // ==================== 初始化 ====================

    @Override
    public void init() {
        initMode();
        // 系统档只切换系统设置，自定义档沿用原有封装。只有直接写入档需要探测节点。
        if (mMode == Mode.FORCE_MAX_BRIGHTNESS) initBrightnessPath();
        super.init();
    }

    /**
     * 初始化运行模式
     */
    private void initMode() {
        int highMode = PrefsBridge.getStringAsInt("system_control_center_sunshine_new_mode_high", 0);
        int mode = highMode > 0 ? highMode
            : PrefsBridge.getStringAsInt("system_control_center_sunshine_new_mode", 0);
        if (highMode == 3) {
            mMode = Mode.CUSTOM_BRIGHTNESS_SHELL;
            mCustomBrightness = PrefsBridge.getInt("system_control_center_sunshine_mode_brightness", 2048);
        } else {
            mMode = mode == 2 ? Mode.FORCE_MAX_BRIGHTNESS : Mode.SYSTEM_SUNLIGHT;
        }
    }

    private void initBrightnessPath() {
        int writeMode = PrefsBridge.getStringAsInt("system_control_center_sunshine_new_mode_write", 1);
        try {
            // 保持原有节点优先级。节点存在但无权访问时交由系统处理，不改变文件权限。
            File file = new File(writeMode == 1 ? BRIGHTNESS_FILE_PRIMARY : BRIGHTNESS_FILE_SECONDARY);
            if (writeMode == 1 && !file.exists()) file = new File(BRIGHTNESS_FILE_SECONDARY);
            if (file.canRead() && file.canWrite()) {
                mBrightnessPath = file.getPath();
                return;
            }
        } catch (SecurityException e) {
            XposedLog.w(TAG, "无法检查背光节点权限，使用系统亮度接口");
        }
        mMode = Mode.SYSTEM_API_MAX_BRIGHTNESS;
    }

    // ==================== TileUtils 实现 ====================

    @NonNull
    @Override
    protected TileConfig onCreateTileConfig() {
        return new TileConfig.Builder()
            .setTileClass(findClassIfExists("com.android.systemui.qs.tiles.PowerSaverTile"))
            .setTileName(TILE_NAME)
            .setTileProvider("powerSaverTileProvider")
            .setLabelResId(R.string.tiles_sunshine_mode)
            .setIcons(R.drawable.baseline_wb_sunny_24, R.drawable.baseline_wb_sunny_24)
            .build();
    }

    @Override
    protected boolean onCheckAvailable(TileContext ctx) {
        return true;
    }

    @Override
    protected void onTileClick(TileContext ctx) {
        Context context = ctx.getContext();

        // 保存磁贴实例引用
        saveTileInstance(ctx);

        try {
            switch (mMode) {
                case SYSTEM_SUNLIGHT -> toggleSystemSunlightMode(context);
                case FORCE_MAX_BRIGHTNESS, CUSTOM_BRIGHTNESS_SHELL, SYSTEM_API_MAX_BRIGHTNESS ->
                    toggleBrightness(context);
            }
        } catch (Exception e) {
            XposedLog.e(TAG, "Error handling tile click", e);
        }

        ctx.refreshState();
    }

    @Nullable
    @Override
    protected Intent onGetLongClickIntent(TileContext ctx) {
        Intent intent = new Intent(Intent.ACTION_MAIN);
        intent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
        intent.setComponent(new ComponentName("com.android.settings", "com.android.settings.Settings$DisplaySettingsActivity"));
        return intent;
    }

    @Override
    protected void onListeningChanged(TileContext ctx, boolean listening) {
        Context context = ctx.getContext();

        saveTileInstance(ctx);

        if (listening) {
            registerContentObserver(ctx, context);
        } else {
            unregisterContentObserver(ctx, context);
        }
    }

    @Nullable
    @Override
    protected TileState onUpdateState(TileContext ctx) {
        saveTileInstance(ctx);

        Context context = ctx.getContext();
        boolean isEnabled = checkIsEnabled(context);
        if (!isEnabled && mIsSunlightActive && mMode != Mode.SYSTEM_SUNLIGHT) {
            // 外部调节优先，结束临时高亮时不覆盖用户刚设置的亮度。
            finishBrightness(context);
        }

        mIsSunlightActive = isEnabled;

        return new TileState(isEnabled);
    }

    // ==================== 磁贴实例管理 ====================

    /**
     * 保存磁贴实例引用
     */
    private void saveTileInstance(TileContext ctx) {
        Object tile = ctx.getTileInstance();
        if (mTileInstanceRef == null || mTileInstanceRef.get() != tile) {
            mTileInstanceRef = new WeakReference<>(tile);
        }
    }

    /**
     * 刷新磁贴状态（从非 TileContext 环境调用）
     */
    private void refreshTileState() {
        if (mTileInstanceRef != null) {
            Object tile = mTileInstanceRef.get();
            if (tile != null) {
                try {
                    tile.getClass().getMethod("refreshState").invoke(tile);
                } catch (Exception e) {
                    XposedLog.e(TAG, "Failed to refresh tile state", e);
                }
            }
        }
    }

    // ==================== 模式切换逻辑 ====================

    /**
     * 切换系统阳光模式
     */
    private void toggleSystemSunlightMode(Context context) {
        var resolver = context.getContentResolver();
        int mode = Settings.System.getInt(resolver, SETTING_SUNLIGHT_MODE, -1);
        if (mode < 0) return;
        Settings.System.putInt(resolver, SETTING_SUNLIGHT_MODE, mode == 1 ? 0 : 1);
    }

    private void toggleBrightness(Context context) {
        if (mIsSunlightActive) {
            restoreBrightness(context);
            return;
        }

        if (mMode != Mode.SYSTEM_API_MAX_BRIGHTNESS) {
            int current = readBrightness();
            if (current >= 0) {
                int target = mMode == Mode.CUSTOM_BRIGHTNESS_SHELL ? mCustomBrightness : Integer.MAX_VALUE;
                if (enableBrightness(context, current, target)) return;
            }
            // 节点权限可能在初始化之后变化。自定义档读取失败时不能替换为最高亮度。
            if (mMode == Mode.CUSTOM_BRIGHTNESS_SHELL) return;
            mMode = Mode.SYSTEM_API_MAX_BRIGHTNESS;
        }

        int current = Settings.System.getInt(context.getContentResolver(), SETTING_SCREEN_BRIGHTNESS, UNKNOWN_BRIGHTNESS);
        if (current >= 0) enableBrightness(context, current, Integer.MAX_VALUE);
    }

    // 返回值表示写入路径已处理，是否保持高亮由后续读回值决定。
    private boolean enableBrightness(Context context, int current, int target) {
        // 先准备恢复路径，无法保存原值或注册息屏监听时不写入亮度。
        registerBroadcastReceiver(context);
        boolean changed = false;
        try {
            handleAutoBrightnessOnEnable(context);
            mLastBrightness = current;
            if (mMode == Mode.SYSTEM_API_MAX_BRIGHTNESS) {
                var resolver = context.getContentResolver();
                changed = Settings.System.putInt(resolver, SETTING_SCREEN_BRIGHTNESS, target);
                if (!changed || !Settings.System.putInt(resolver, SETTING_SCREEN_BRIGHTNESS_ENABLE, 1)) return false;
            } else {
                changed = writeBrightness(target);
                if (!changed) return false;
                // 驱动可能限制最大值，必须使用写入后的实际读数。读回失败时先还原。
                mTargetBrightness = readBrightness();
                if (mTargetBrightness < 0) return true; // 已写过节点，不能再用另一套量程继续写入。
            }
            mIsSunlightActive = true;
            return true;
        } finally {
            if (!mIsSunlightActive) {
                if (changed) restoreBrightness(context);
                else finishBrightness(context);
            }
        }
    }

    private void restoreBrightness(Context context) {
        // 系统值与背光节点数值范围不同，始终沿原写入路径恢复。
        int previous = mLastBrightness;
        if (mMode == Mode.SYSTEM_API_MAX_BRIGHTNESS) {
            var resolver = context.getContentResolver();
            if (previous >= 0 && !Settings.System.putInt(resolver, SETTING_SCREEN_BRIGHTNESS, previous)) return;
            if (mIsSunlightActive && !Settings.System.putInt(resolver, SETTING_SCREEN_BRIGHTNESS_ENABLE, 0)) return;
        } else if (previous >= 0 && !writeBrightness(previous)) {
            return;
        }
        finishBrightness(context);
    }

    private void finishBrightness(Context context) {
        mLastBrightness = UNKNOWN_BRIGHTNESS;
        mTargetBrightness = UNKNOWN_BRIGHTNESS;
        mIsSunlightActive = false;
        unregisterBroadcastReceiver(context);
        handleAutoBrightnessOnDisable(context);
    }

    private boolean checkIsEnabled(Context context) {
        if (mMode == Mode.SYSTEM_SUNLIGHT) {
            return Settings.System.getInt(context.getContentResolver(), SETTING_SUNLIGHT_MODE, 0) == 1;
        }
        if (mMode == Mode.SYSTEM_API_MAX_BRIGHTNESS) {
            return Settings.System.getInt(context.getContentResolver(), SETTING_SCREEN_BRIGHTNESS_ENABLE, 0) == 1;
        }
        if (mTargetBrightness < 0) return false;
        int current = readBrightness();
        // 短暂读失败不能丢弃原值，否则息屏后无法还原。
        return current < 0 ? mIsSunlightActive : current == mTargetBrightness;
    }

    // ==================== 亮度文件操作 ====================

    /**
     * 读取当前亮度
     */
    private int readBrightness() {
        try {
            String line;
            if (mMode == Mode.CUSTOM_BRIGHTNESS_SHELL) {
                line = ShellUtils.rootExecCmd("cat " + BRIGHTNESS_FILE_SECONDARY);
            } else {
                try (BufferedReader reader = new BufferedReader(new FileReader(mBrightnessPath))) {
                    line = reader.readLine();
                }
            }
            return line == null ? UNKNOWN_BRIGHTNESS : Integer.parseInt(line.trim());
        } catch (IOException | NumberFormatException | SecurityException e) {
            XposedLog.e(TAG, "无法读取背光亮度", e);
            return UNKNOWN_BRIGHTNESS;
        }
    }

    private boolean writeBrightness(int brightness) {
        if (mMode == Mode.CUSTOM_BRIGHTNESS_SHELL) {
            return ShellUtils.rootExecCmd("echo " + brightness + " > " + BRIGHTNESS_FILE_SECONDARY).isEmpty();
        }
        try (BufferedWriter writer = new BufferedWriter(new FileWriter(mBrightnessPath, false))) {
            writer.write(String.valueOf(brightness));
            return true;
        } catch (IOException | SecurityException e) {
            XposedLog.e(TAG, "无法写入背光亮度", e);
            return false;
        }
    }

    // ==================== 自动亮度处理 ====================

    /**
     * 启用高亮时处理自动亮度
     */
    private void handleAutoBrightnessOnEnable(Context context) {
        var resolver = context.getContentResolver();
        if (Settings.System.getInt(resolver, SETTING_SCREEN_BRIGHTNESS_MODE, 0) == 1) {
            mRestoreAutoBrightness = Settings.System.putInt(resolver, SETTING_SCREEN_BRIGHTNESS_MODE, 0);
            if (mRestoreAutoBrightness) Settings.System.putInt(resolver, SETTING_SCREEN_BRIGHTNESS_CUSTOM_MODE, 1);
        }
    }

    private void handleAutoBrightnessOnDisable(Context context) {
        // 息屏时控制中心通常已停止监听，只恢复本次实际关闭的自动亮度。
        if (!mRestoreAutoBrightness) return;
        var resolver = context.getContentResolver();
        if (Settings.System.putInt(resolver, SETTING_SCREEN_BRIGHTNESS_MODE, 1)) {
            mRestoreAutoBrightness = false;
            Settings.System.putInt(resolver, SETTING_SCREEN_BRIGHTNESS_CUSTOM_MODE, 0);
        }
    }

    // ==================== 广播接收器 ====================

    private void registerBroadcastReceiver(Context context) {
        if (mIsListeningBroadcast) return;
        boolean first = mScreenOffReceiver == null;
        ScreenOffReceiver receiver = first ? new ScreenOffReceiver(context, this) : mScreenOffReceiver;
        context.registerReceiver(receiver, new IntentFilter(Intent.ACTION_SCREEN_OFF), Context.RECEIVER_EXPORTED);
        mScreenOffReceiver = receiver;
        mIsListeningBroadcast = true;
        if (first) registerReceiverHotReloadCleanup(context, receiver);
    }

    private void unregisterBroadcastReceiver(Context context) {
        if (!mIsListeningBroadcast) return;
        try {
            context.unregisterReceiver(mScreenOffReceiver);
        } catch (IllegalArgumentException ignored) {
            // 热重载时可能已经注销。
        }
        mIsListeningBroadcast = false;
    }

    private void onScreenOff(Context context) {
        if (mLastBrightness < 0) return;
        try {
            restoreBrightness(context);
        } catch (SecurityException e) {
            XposedLog.e(TAG, "息屏时未获准恢复亮度", e);
        }
        refreshTileState();
    }

    /**
     * 息屏广播接收器（静态内部类避免内存泄漏）
     */
    private static class ScreenOffReceiver extends BroadcastReceiver {
        private final WeakReference<Context> contextRef;
        private final WeakReference<SunlightModeTile> tileRef;

        ScreenOffReceiver(Context context, SunlightModeTile tile) {
            this.contextRef = new WeakReference<>(context);
            this.tileRef = new WeakReference<>(tile);
        }

        @Override
        public void onReceive(Context context, Intent intent) {
            if (!Objects.equals(intent.getAction(), Intent.ACTION_SCREEN_OFF)) return;

            SunlightModeTile tile = tileRef.get();
            Context ctx = contextRef.get();

            if (tile != null && ctx != null) {
                tile.onScreenOff(ctx);
            }
        }
    }

    // ==================== 内容观察者 ====================

    /**
     * 注册内容观察者
     */
    private void registerContentObserver(TileContext ctx, Context context) {
        unregisterContentObserver(ctx, context);

        var resolver = context.getContentResolver();
        ContentObserver observer = new ContentObserver(new Handler(context.getMainLooper())) {
            @Override
            public void onChange(boolean selfChange, @Nullable Uri uri) {
                ctx.refreshState();
            }
        };

        // 系统档仅关心阳光模式，避免每次屏幕亮度变化时重复刷新。
        String setting = mMode == Mode.SYSTEM_SUNLIGHT ? SETTING_SUNLIGHT_MODE : SETTING_SCREEN_BRIGHTNESS;
        resolver.registerContentObserver(Settings.System.getUriFor(setting), false, observer);
        if (mMode == Mode.SYSTEM_API_MAX_BRIGHTNESS || mMode == Mode.FORCE_MAX_BRIGHTNESS) {
            resolver.registerContentObserver(Settings.System.getUriFor(SETTING_SCREEN_BRIGHTNESS_ENABLE), false, observer);
        }
        registerContentObserverHotReloadCleanup(resolver, observer);
        ctx.setAdditionalField(FIELD_CONTENT_OBSERVER, observer);
    }

    /**
     * 注销内容观察者
     */
    private void unregisterContentObserver(TileContext ctx, Context context) {
        ContentObserver observer = ctx.getAdditionalField(FIELD_CONTENT_OBSERVER);
        if (observer != null) {
            try {
                context.getContentResolver().unregisterContentObserver(observer);
            } catch (IllegalArgumentException ignored) {
                // 已在热重载清理阶段注销。
            }
            ctx.removeAdditionalField(FIELD_CONTENT_OBSERVER);
        }
    }
}
