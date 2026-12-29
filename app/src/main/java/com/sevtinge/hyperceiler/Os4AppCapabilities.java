/* SPDX-License-Identifier: AGPL-3.0-or-later */
package com.sevtinge.hyperceiler;

import static com.sevtinge.hyperceiler.common.utils.Os4FeatureStatus.*;

import android.content.Context;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.SystemClock;
import android.provider.Settings;

import com.sevtinge.hyperceiler.libhook.utils.api.PropUtils;

import java.util.function.IntPredicate;

/** 只读当前用户能访问的原厂能力。仅在对应入口需要时查询，查询失败时保留旧入口。 */
public final class Os4AppCapabilities implements IntPredicate {
    private final Context app;
    private final long[] expiry = new long[NATIVE_TAPLUS + 1];
    private int available;

    public Os4AppCapabilities(Context context) {
        app = context.getApplicationContext();
    }

    @Override
    public synchronized boolean test(int state) {
        if (state < GALLERY_NATIVE || state >= expiry.length) return false;
        long now = SystemClock.elapsedRealtime();
        int bit = 1 << state;
        if (now >= expiry[state]) {
            boolean supported;
            try {
                supported = query(state);
            } catch (ReflectiveOperationException | PackageManager.NameNotFoundException
                     | RuntimeException | LinkageError ignored) {
                supported = false;
            }
            available = supported ? available | bit : available & ~bit;
            // 同一轮列表绑定、搜索和推荐共用结果。更新组件后再进入页面会重新核对。
            expiry[state] = now + 10_000L;
        }
        return (available & bit) != 0;
    }

    private boolean query(int state)
            throws ReflectiveOperationException, PackageManager.NameNotFoundException {
        PackageManager pm = app.getPackageManager();
        return switch (state) {
            case GALLERY_NATIVE -> {
                ApplicationInfo info = pm.getApplicationInfo("com.miui.gallery", PackageManager.GET_META_DATA);
                // 仅匹配已确认没有旧版代码和分包的新图库，混合包仍走原有路径。
                yield info.enabled && (info.flags & (ApplicationInfo.FLAG_HAS_CODE | ApplicationInfo.FLAG_SUSPENDED)) == 0
                    && (info.splitSourceDirs == null || info.splitSourceDirs.length == 0)
                    && info.metaData != null && info.metaData.getBoolean("hyperos_package")
                    && "libapp_gallery.so".equals(info.metaData.getString("hyperos_app_lib_name"));
            }
            case NATIVE_DOUBLE_PRESS -> Settings.System.getInt(
                app.getContentResolver(), "support_double_press_mode", 0) == 1 && hasPortal(pm);
            case NATIVE_TAPLUS -> {
                // 原厂系统设置在电脑模式下会移除传送门，不能只凭应用已安装判断。
                int mode = app.getResources().getConfiguration().uiMode;
                yield (mode & 0x2000) == 0 && hasPortal(pm);
            }
            // 原厂对部分屏幕和特殊机型有单独判断，未声明仅轻触特性时按原厂默认值读取。
            case NATIVE_AOD_TIME -> knownAod(pm)
                && feature("support_aod") && !feature("is_only_support_keycode_goto")
                && !"dijun".equals(Build.DEVICE) && !PropUtils.getProp("ro.vendor.mi_sf.ltps.support", false);
            case NATIVE_AOD_AON -> feature("support_aod_aon")
                && knownAod(pm)
                && active(pm.getApplicationInfo("com.xiaomi.aon", 0));
            default -> false;
        };
    }

    private static boolean active(ApplicationInfo info) {
        return info != null && info.enabled && (info.flags & ApplicationInfo.FLAG_SUSPENDED) == 0
            && (info.flags & (ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP)) != 0;
    }

    private static boolean knownAod(PackageManager pm) throws PackageManager.NameNotFoundException {
        // 两版原厂组件均直接读取下方特性位。其他组件需先核实读取方式。
        var aod = pm.getPackageInfo("com.miui.aod", 0);
        long version = aod.getLongVersionCode();
        return active(aod.applicationInfo) && (version == 22461101L || version == 22446301L);
    }

    private static boolean feature(String name) throws ReflectiveOperationException {
        return (boolean) Class.forName("miui.util.FeatureParser", false, Build.class.getClassLoader())
            .getMethod("getBoolean", String.class, boolean.class).invoke(null, name, false);
    }

    private static boolean hasPortal(PackageManager pm) {
        Intent intent = new Intent("com.miui.contentextension.action.TAPLUS_SETTINGS")
            .setPackage("com.miui.contentextension");
        var entry = pm.resolveActivity(intent, PackageManager.MATCH_DEFAULT_ONLY);
        return entry != null && entry.activityInfo != null && entry.activityInfo.exported
            && "com.miui.contentextension".equals(entry.activityInfo.packageName);
    }
}
