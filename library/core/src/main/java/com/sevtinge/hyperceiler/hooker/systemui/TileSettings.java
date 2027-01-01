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
package com.sevtinge.hyperceiler.hooker.systemui;

import static com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.System.getWhoAmI;
import static com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.System.isMoreHyperOSVersion;
import static com.sevtinge.hyperceiler.common.utils.ShellUtils.rootExecCmd;

import android.os.Handler;
import android.os.Looper;

import androidx.annotation.NonNull;
import androidx.preference.Preference;
import androidx.preference.SwitchPreference;

import com.sevtinge.hyperceiler.common.utils.Os4FeatureStatus;
import com.sevtinge.hyperceiler.core.R;
import com.sevtinge.hyperceiler.dashboard.DashboardFragment;
import com.sevtinge.hyperceiler.libhook.utils.api.TelephonyManager;
import com.sevtinge.hyperceiler.libhook.utils.api.ThreadPoolManager;
import com.sevtinge.hyperceiler.libhook.utils.hookapi.tool.AppsTool;

import fan.preference.DropDownPreference;
import fan.preference.SeekBarPreferenceCompat;

public class TileSettings extends DashboardFragment implements Preference.OnPreferenceChangeListener {
    SwitchPreference mTaplus;
    SwitchPreference mRoundedRect;
    SeekBarPreferenceCompat mRoundedRectRadius;
    SeekBarPreferenceCompat mSunshineModeHighBrightness;
    DropDownPreference mFiveG;
    DropDownPreference mSunshineMode;
    DropDownPreference mSunshineModeHigh;
    Handler handler;

    @Override
    public int getPreferenceScreenResId() {
        return R.xml.system_ui_control_center_tiles;
    }

    @Override
    public void initPrefs() {
        if (Os4FeatureStatus.isOs4() && !Os4FeatureStatus.isOs4Tablet()) {
            // 仿生玻璃模式下，普通磁贴点亮后使用系统滑杆材质。关闭状态保持系统样式。
            Preference tileBlur = findPreference("prefs_key_system_ui_control_center_tile_super_blur");
            if (tileBlur != null) {
                tileBlur.setSummary(R.string.system_ui_control_center_tile_super_blur_os4_summary);
            }
        }
        mFiveG = findPreference("prefs_key_system_control_center_5g_new_tile");
        mRoundedRect = findPreference("prefs_key_system_ui_control_center_rounded_rect");
        mRoundedRectRadius = findPreference("prefs_key_system_ui_control_center_rounded_rect_radius");
        mTaplus = findPreference("prefs_key_security_center_taplus");
        mSunshineMode = findPreference("prefs_key_system_control_center_sunshine_new_mode");
        mSunshineModeHigh = findPreference("prefs_key_system_control_center_sunshine_new_mode_high");
        mSunshineModeHighBrightness = findPreference("prefs_key_system_control_center_sunshine_mode_brightness");
        handler = new Handler(Looper.getMainLooper());

        boolean useSystemBrightness = android.os.Build.VERSION.SDK_INT >= 37
            && com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.System.isHyperOSVersion(4f);
        int maxBrightness = 0;
        if (!useSystemBrightness) {
            try {
                maxBrightness = Integer.parseInt(rootExecCmd("cat /sys/class/backlight/panel0-backlight/max_brightness"));
            } catch (NumberFormatException ignored) {
                // 旧系统读取不到量程时仅显示基础模式。
            }
        }

        if (!isMoreHyperOSVersion(3f) || (com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.System.isHyperOSVersion(4f)
            && android.os.Build.VERSION.SDK_INT >= 36)) {
            mTaplus.setOnPreferenceChangeListener(
                (preference, o) -> {
                    killTaplus();
                    return true;
                }
            );
        } else {
            setFuncHint(mTaplus, 1);
        }

        if (useSystemBrightness || (maxBrightness > 2048 && "root".equals(getWhoAmI()))) {
            mSunshineModeHigh.setVisible(true);
            mSunshineMode.setVisible(false);
            mSunshineModeHigh.setOnPreferenceChangeListener(this);
            if (useSystemBrightness) {
                // 系统界面与设置页权限不同。澎湃 OS 4 使用系统亮度值，不再要求背光节点权限。
                CharSequence[] entries = mSunshineModeHigh.getEntries().clone();
                entries[3] = mSunshineModeHighBrightness.getTitle();
                mSunshineModeHigh.setEntries(entries);
                int saved = getSharedPreferences().getInt(mSunshineModeHighBrightness.getKey(), 128);
                // 打开页面不能覆盖旧版的面板档位。仅在用户调节后保存新值。
                mSunshineModeHighBrightness.setPersistent(false);
                mSunshineModeHighBrightness.setMinValue(1);
                mSunshineModeHighBrightness.setMaxValue(255);
                mSunshineModeHighBrightness.setCurrentValue(saved >= 1 && saved <= 255 ? saved : 128);
                mSunshineModeHighBrightness.setPersistent(true);
            } else {
                mSunshineModeHighBrightness.setMaxValue(maxBrightness);
            }
            setSunshineBrightnessVisible(mSunshineModeHigh.getValue());
        } else {
            mSunshineMode.setVisible(true);
            mSunshineModeHigh.setVisible(false);
            mSunshineModeHighBrightness.setVisible(false);
        }

        mRoundedRectRadius.setVisible(getSharedPreferences().getBoolean("prefs_key_system_ui_control_center_rounded_rect", false));
        mFiveG.setVisible(TelephonyManager.getDefault().isFiveGCapable());

        mRoundedRect.setOnPreferenceChangeListener(this);

    }

    @Override
    public boolean onPreferenceChange(@NonNull Preference preference, Object o) {
        if (preference == mRoundedRect) {
            setCanBeVisibleRoundedRect((Boolean) o);
        } else if (preference == mSunshineModeHigh) {
            setSunshineBrightnessVisible(o);
        }
        return true;
    }

    public void killTaplus() {
        ThreadPoolManager.getInstance().submit(() -> handler.post(() ->
                AppsTool.killApps("com.miui.contentextension")));
    }

    private void setCanBeVisibleRoundedRect(boolean mode) {
        mRoundedRectRadius.setVisible(mode);
    }

    private void setSunshineBrightnessVisible(Object mode) {
        // 换机后旧的自定义档可能仍在。高级入口不可用时不能单独显示滑杆。
        mSunshineModeHighBrightness.setVisible(mSunshineModeHigh.isVisible() && "3".equals(mode));
    }

}
