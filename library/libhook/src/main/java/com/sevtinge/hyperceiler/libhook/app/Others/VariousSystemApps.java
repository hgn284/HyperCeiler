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

package com.sevtinge.hyperceiler.libhook.app.Others;

import com.hchen.database.HookBase;
import com.sevtinge.hyperceiler.libhook.base.BaseLoad;
import com.sevtinge.hyperceiler.libhook.rules.various.dialog.DialogCustom;
import com.sevtinge.hyperceiler.libhook.rules.various.system.CollapseMiuiTitle;
import com.sevtinge.hyperceiler.libhook.rules.various.system.MiuiAppNoOverScroll;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;

@HookBase(targetPackage = "VariousSystemApps")
public class VariousSystemApps extends BaseLoad {
    @Override
    public void onPackageLoaded() {
        String name = getPackageName();
        // 三个通用功能共用这一组系统应用，仅弹窗还覆盖小米应用前缀。
        boolean shared = switch (name) {
            case "com.android.fileexplorer", "com.android.providers.downloads.ui", "com.android.settings" -> true;
            default -> false;
        };
        boolean dialog = shared || name.startsWith("com.miui") || name.startsWith("com.xiaomi");
        initHook(new DialogCustom(), dialog && isMiuiDialogCustom());
        initHook(new MiuiAppNoOverScroll(), shared && PrefsBridge.getBoolean("various_no_overscroll"));
        initHook(new CollapseMiuiTitle(), shared && PrefsBridge.getStringAsInt("various_collapse_miui_title", 0) != 0);
    }

    private static boolean isMiuiDialogCustom() {
        return PrefsBridge.getStringAsInt("various_dialog_gravity", 0) != 0
            || PrefsBridge.getBoolean("various_dialog_window_blur")
            || DialogCustom.hasCustomBackground();
    }
}
