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
package com.sevtinge.hyperceiler.hooker.home;

import static com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.Miui.isPad;

import androidx.preference.Preference;

import com.sevtinge.hyperceiler.common.utils.Os4FeatureStatus;
import com.sevtinge.hyperceiler.core.R;
import com.sevtinge.hyperceiler.dashboard.DashboardFragment;

import fan.preference.DropDownPreference;
import fan.preference.SeekBarPreferenceCompat;

public class HomeFolderSettings extends DashboardFragment {
    private static final String SHADE = "prefs_key_home_folder_shade";
    private static final String BIG_BACKGROUND = "prefs_key_home_big_folder_icon_bg";

    @Override
    public int getPreferenceScreenResId() {
        return R.xml.home_folder;
    }

    @Override
    public void initPrefs() {
        if (isPad()) {
            setTabletTitle("prefs_key_home_big_folder_icon_bg_2x1", R.string.home_big_folder_icon_bg_2x1_n);
            setTabletTitle("prefs_key_home_big_folder_icon_bg_1x2", R.string.home_big_folder_icon_bg_1x2_n);
            if (!Os4FeatureStatus.isHidden(BIG_BACKGROUND)) {
                setTabletTitle(BIG_BACKGROUND, R.string.home_big_folder_icon_bg_n);
            }
        }

        // 颜色覆盖不可用时不读取旧配置，也不注册联动监听。保留原值供其他版本使用。
        if (Os4FeatureStatus.isHidden(SHADE)) return;
        DropDownPreference shade = findPreference(SHADE);
        SeekBarPreferenceCompat level = findPreference("prefs_key_home_folder_shade_level");
        if (shade == null || level == null) return;
        updateShadeLevel(level, getSharedPreferences().getString(SHADE, "0"));
        shade.setOnPreferenceChangeListener((preference, value) -> {
            updateShadeLevel(level, value);
            return true;
        });
    }

    private void setTabletTitle(String key, int title) {
        Preference item = findPreference(key);
        if (item != null) item.setTitle(title);
    }

    private static void updateShadeLevel(SeekBarPreferenceCompat level, Object value) {
        // 仅纯色与渐变使用强度值，旧备份中的未知选项按默认状态显示。
        boolean enabled = "1".equals(value) || "2".equals(value);
        level.setVisible(enabled);
        level.setEnabled(enabled);
    }
}
