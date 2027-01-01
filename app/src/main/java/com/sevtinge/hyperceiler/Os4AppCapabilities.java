/* SPDX-License-Identifier: AGPL-3.0-or-later */
package com.sevtinge.hyperceiler;

import static com.sevtinge.hyperceiler.common.utils.Os4FeatureStatus.*;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.res.Resources;
import android.os.Build;
import android.os.SystemClock;
import android.provider.Settings;
import android.view.WindowManager;

import com.sevtinge.hyperceiler.libhook.utils.api.PropUtils;

import java.io.File;
import java.util.function.IntPredicate;

/** 只读当前用户能访问的原厂能力。仅在对应入口需要时查询，查询失败时保留旧入口。 */
public final class Os4AppCapabilities implements IntPredicate {
    private final Context app;
    private final long[] expiry = new long[CAPABILITY_LIMIT];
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
                yield availableBase(info) && (info.flags & ApplicationInfo.FLAG_HAS_CODE) == 0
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
            case NATIVE_RECORDER -> {
                var recorder = pm.getPackageInfo("com.miui.screenrecorder", 0);
                // 录屏组件可经应用商店安装。属性未声明时沿用原厂缺省值，读取受限时保留入口。
                yield Build.VERSION.SDK_INT > 33 && recorder.getLongVersionCode() == 41603041L
                    && availableBase(recorder.applicationInfo)
                    && (boolean) Class.forName("android.os.SystemProperties", false, Build.class.getClassLoader())
                        .getMethod("getBoolean", String.class, boolean.class)
                        .invoke(null, "ro.vendor.audio.playbackcapture.screen", true);
            }
            case NATIVE_FILE_PARSE -> nativeFileParse(pm);
            case NATIVE_THEME_IMPORT -> nativeThemeImport(pm);
            case NATIVE_WALLPAPER -> nativeWallpaper(pm);
            case NATIVE_VOLUME_BLUR -> nativeVolumeBlur(pm);
            case NATIVE_POWER_RANK -> nativePowerRank(pm);
            case NATIVE_VIDEO_BEAUTY -> nativeVideoBeauty(pm);
            case HIDDEN_OPEN_CONFIRMATION -> failedOpenConfirmation(pm);
            case NATIVE_SETTINGS_ENTRIES -> nativeSettingsEntries(pm);
            case NATIVE_MEMC -> nativeMemc(pm);
            case NATIVE_QUICK_SCREENSHOT -> nativeQuickScreenshot();
            case LEGACY_USB -> missingUsbChooser(pm);
            case LEGACY_RESIZE -> missingResizeClasses(pm);
            case LEGACY_HOME, NATIVE_HOME_BLUR, NATIVE_HOME_NO_WORD, HIDDEN_NATIVE_HOME -> homeCapability(pm, state);
            case LEGACY_CAMERA, LEGACY_RECORDER -> missingMediaTarget(pm, state == LEGACY_CAMERA);
            default -> false;
        };
    }

    private static boolean nativeQuickScreenshot() throws ReflectiveOperationException {
        if (Build.VERSION.SDK_INT != 37) return false;
        Resources system = Resources.getSystem();
        int id = system.getIdentifier("config_screenshotChordKeyTimeout", "integer", "android");
        if (id == 0 || system.getInteger(id) != 0) return false;

        // 组合键等待时间可被系统配置覆盖。仅使用系统默认值或明确的零值，读取异常时保留入口。
        Object delay = Class.forName("android.provider.DeviceConfig")
            .getMethod("getProperty", String.class, String.class)
            .invoke(null, "systemui", "screenshot_keychord_delay");
        return delay == null || "0".equals(delay);
    }

    private static boolean availableBase(ApplicationInfo info) {
        return info != null && info.enabled && (info.flags & ApplicationInfo.FLAG_SUSPENDED) == 0
            && (info.splitSourceDirs == null || info.splitSourceDirs.length == 0);
    }

    private static boolean nativeFileParse(PackageManager pm)
            throws ReflectiveOperationException, PackageManager.NameNotFoundException {
        String pkg = "com.android.fileexplorer";
        var explorer = pm.getPackageInfo(pkg, 0);
        var info = explorer.applicationInfo;
        if (explorer.getLongVersionCode() != 9310L || !"9.3.1.0".equals(explorer.versionName)
            || !active(info) || !availableBase(info) || (info.flags & ApplicationInfo.FLAG_HAS_CODE) == 0
            || info.sourceDir == null
            || new File(info.sourceDir).length() != 22_522_561L) return false;

        String device = PropUtils.getProp("ro.product.mod_device", "");
        if (device == null || device.isBlank() || device.contains("_global")
            || !pm.getActivityInfo(new ComponentName(pkg, pkg + ".activity.SettingActivity"), 0).enabled
            || !pm.getActivityInfo(new ComponentName(pkg, pkg + ".activity.fileparse.FileParsePreviewActivity"), 0).enabled) {
            return false;
        }
        // 原厂文件管理能读取的系统标记，普通应用未必可读。缺失时只认实测的预装组合。
        try {
            return Boolean.FALSE.equals(Class.forName("miui.os.Build").getField("IS_MIUI_LITE_VERSION").get(null))
                && Boolean.FALSE.equals(android.app.ActivityManager.class.getMethod("isNativeAndroidStatic").invoke(null));
        } catch (ReflectiveOperationException | LinkageError | SecurityException ignored) {
            return Build.VERSION.SDK_INT == 37 && "OS4.0.2.0.XNBCNXM".equals(Build.VERSION.INCREMENTAL)
                && "/product/app/MIUIFileExplorer/MIUIFileExplorer.apk".equals(info.sourceDir)
                && (info.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) == 0;
        }
    }

    private static boolean matchesSettings(PackageManager pm) throws PackageManager.NameNotFoundException {
        // 系统定制可能裁剪入口。只匹配已验证的固件和原厂设置包，再分别核对各自的组件。
        if (Build.VERSION.SDK_INT != 37 || !"OS4.0.2.0.XNBCNXM".equals(Build.VERSION.INCREMENTAL)) return false;
        String pkg = "com.android.settings";
        var settings = pm.getPackageInfo(pkg, 0);
        var info = settings.applicationInfo;
        return settings.getLongVersionCode() == 37L && "17".equals(settings.versionName)
            && active(info) && availableBase(info) && info.sourceDir != null
            && new File(info.sourceDir).length() == 118_401_818L;
    }

    private static boolean nativeMemc(PackageManager pm)
            throws PackageManager.NameNotFoundException, ReflectiveOperationException {
        // 关闭三项解锁后仍可切换并在重启设置后保留状态。与原厂设置一致，两种能力属性任一为真即可。
        if (!matchesSettings(pm) || !feature("support_screen_enhance_engine")) return false;
        if (!"true".equals(PropUtils.getProp("ro.vendor.media.video.frc.support", ""))
            && !"true".equals(PropUtils.getProp("debug.config.media.video.frc.support", ""))) return false;
        String pkg = "com.android.settings";
        String base = pkg + ".display.ScreenEnhanceEngine";
        return pm.getActivityInfo(new ComponentName(pkg, base + "Activity"), 0).enabled
            && pm.getActivityInfo(new ComponentName(pkg, base + "MemcActivity"), 0).enabled;
    }

    private static boolean nativeSettingsEntries(PackageManager pm) throws PackageManager.NameNotFoundException {
        if (!matchesSettings(pm)) return false;
        String pkg = "com.android.settings";
        // 两项共用十秒缓存。若任一目标页已被禁用或不可查询，保留两个开关供用户选择。
        return pm.getActivityInfo(new ComponentName(pkg, pkg + ".SubSettings"), 0).enabled
            && pm.getActivityInfo(new ComponentName(pkg, pkg + ".Settings$DevelopmentSettingsActivity"), 0).enabled;
    }

    private static boolean matchesSecurityCenter(PackageManager pm) throws PackageManager.NameNotFoundException {
        if (Build.VERSION.SDK_INT != 37) return false;
        String pkg = "com.miui.securitycenter";
        var center = pm.getPackageInfo(pkg, 0);
        var info = center.applicationInfo;
        // 只匹配本机实测的原厂单包。版本、渠道或分包变化时保留入口。
        return center.getLongVersionCode() == 40001381L && "13.8.1-261023.0.1".equals(center.versionName)
            && active(info) && availableBase(info) && info.sourceDir != null
            && new File(info.sourceDir).length() == 66_791_459L;
    }

    private static boolean failedOpenConfirmation(PackageManager pm) throws PackageManager.NameNotFoundException {
        // 本版系统开启后仍要求手动确认，其他固件不沿用这一结论。
        return "OS4.0.2.0.XNBCNXM".equals(Build.VERSION.INCREMENTAL) && matchesSecurityCenter(pm);
    }

    private static boolean nativeVideoBeauty(PackageManager pm) throws PackageManager.NameNotFoundException {
        // 美颜能力由手机管家读取，出厂支持与用户当前是否开启美颜无关。
        if (!matchesSecurityCenter(pm) || !PropUtils.getProp("persist.vendor.vcb.ability", false)) return false;
        String device = Build.DEVICE;
        String region = PropUtils.getProp("ro.miui.region", "");
        if (device == null || device.isBlank() || "unknown".equalsIgnoreCase(device) || "taoyao".equalsIgnoreCase(device)
            || region == null || region.isBlank() || "unknown".equalsIgnoreCase(region) || "IN".equalsIgnoreCase(region)) {
            return false;
        }
        var page = pm.getActivityInfo(new ComponentName(
            "com.miui.securitycenter", "com.miui.gamebooster.beauty.BeautySettingsActivity"), 0);
        return page != null && page.enabled;
    }

    private static boolean nativePowerRank(PackageManager pm) throws PackageManager.NameNotFoundException {
        if (!matchesSecurityCenter(pm)) return false;
        var page = pm.getActivityInfo(new ComponentName(
            "com.miui.securitycenter", "com.miui.powercenter.PowerMainActivity"), 0);
        return page != null && page.enabled && page.exported;
    }

    private boolean homeCapability(PackageManager pm, int state) throws PackageManager.NameNotFoundException {
        var home = pm.getPackageInfo("com.miui.home", PackageManager.GET_META_DATA);
        long version = home.getLongVersionCode();
        var info = home.applicationInfo;
        // 旧类缺失和原厂功能是独立判断。仅新版单包核实过无字模式、文件夹和长按菜单的背景模糊。
        if (!pureNativeHome(info)) return false;
        if (state == LEGACY_HOME) {
            // 344 原厂单包仍无旧桌面字节码。仅沿用旧类缺失判断，独立界面和原生效果分开核验。
            if (version == 801030343L || version == 801027719L) return true;
            return version == 801030344L && "RELEASE-8.01.03.344-261102-12221729-R".equals(home.versionName)
                && info.sourceDir != null && new File(info.sourceDir).length() == 61_519_188L;
        }
        if (version != 801030343L || info.sourceDir == null
            || new File(info.sourceDir).length() != 61_506_900L) return false;

        // 仅对实测的原厂单包隐藏失败项，不依赖当前模糊、无字开关或设置页状态。
        if (state == HIDDEN_NATIVE_HOME || state == NATIVE_HOME_NO_WORD) {
            if (!"RELEASE-8.01.03.343-261102-12071722-R".equals(home.versionName)) return false;
            if (state == HIDDEN_NATIVE_HOME) return true;
            var page = pm.getActivityInfo(new ComponentName("com.miui.home",
                "com.miui.home.settings.MiuiHomeSettingActivity"), 0);
            return page != null && page.enabled && page.exported;
        }
        // 原厂打开文件夹或长按菜单时均会模糊背景。系统不支持、用户关闭或查询失败时保留入口。
        return PropUtils.getProp("persist.sys.background_blur_supported", false)
            && Settings.Secure.getInt(app.getContentResolver(), "background_blur_enable", 0) == 1;
    }

    private static boolean pureNativeHome(ApplicationInfo info) {
        return active(info) && availableBase(info) && (info.flags & ApplicationInfo.FLAG_HAS_CODE) == 0
            && info.metaData != null && info.metaData.getBoolean("hyperos_package")
            && "libapp_launcher.so".equals(info.metaData.getString("hyperos_app_lib_name"));
    }

    private static boolean missingMediaTarget(PackageManager pm, boolean camera)
            throws PackageManager.NameNotFoundException {
        var pkg = pm.getPackageInfo(camera ? "com.android.camera" : "com.android.soundrecorder", 0);
        var info = pkg.applicationInfo;
        // 录音机可独立更新。仅匹配已核对的单包，不在列表绑定时扫描字节码或加载厂商类。
        if (!availableBase(info) || info.sourceDir == null || (camera && !active(info))) return false;
        long code = pkg.getLongVersionCode();
        long expected;
        if (!camera && code == 802000L && "8.2.0-99d630057".equals(pkg.versionName)) {
            expected = 23_799_502L;
        } else if (camera && code == 670006204L && "6.7.000620.4".equals(pkg.versionName)) {
            expected = 202_256_832L;
        } else if (camera && code == 660005705L && "6.6.000570.5".equals(pkg.versionName)) {
            expected = 194_104_651L;
        } else {
            return false;
        }
        return new File(info.sourceDir).length() == expected;
    }

    private static boolean missingResizeClasses(PackageManager pm) throws PackageManager.NameNotFoundException {
        if (Build.VERSION.SDK_INT != 37) return false;
        var ui = pm.getPackageInfo("com.android.systemui", PackageManager.GET_SHARED_LIBRARY_FILES);
        var info = ui.applicationInfo;
        if (ui.getLongVersionCode() != 202602260L || !active(info) || !availableBase(info)
            || info.sourceDir == null || info.sharedLibraryFiles == null) return false;
        for (String library : info.sharedLibraryFiles) {
            if ("/system_ext/framework/Miui-WindowManager-Shell.jar".equals(library)) {
                // 同版本系统界面有不同的窗口库。只读两个文件的长度，不扫描内容，也不加载外部代码。
                return knownResizePair(new File(info.sourceDir).length(), new File(library).length());
            }
        }
        return false;
    }

    static boolean knownResizePair(long ui, long shell) {
        return (ui == 52_432_573L && shell == 8_779_959L) || (ui == 52_321_431L && shell == 8_670_751L);
    }

    private static boolean nativeThemeImport(PackageManager pm) throws PackageManager.NameNotFoundException {
        String pkg = "com.android.thememanager";
        var theme = pm.getPackageInfo(pkg, 0);
        long version = theme.getLongVersionCode();
        if ((version != 11671L && version != 11622L && version != 11170L)
            || !active(theme.applicationInfo) || !availableBase(theme.applicationInfo)) return false;
        // 原厂本地主题页已提供导入按钮。11671 沿用 11622 的布局，按钮编号已变，须按版本同时匹配两项。
        var res = pm.getResourcesForApplication(theme.applicationInfo);
        int layout = res.getIdentifier("me_theme_import_btn_layout", "layout", pkg);
        int button = res.getIdentifier("import_btn", "id", pkg);
        if (version == 11170L) return layout == 0x7f0e0207 && button == 0x7f0b04e7;
        return layout == 0x7f0e0233 && button == (version == 11671L ? 0x7f0b0526 : 0x7f0b0525);
    }

    private boolean nativeVolumeBlur(PackageManager pm) throws PackageManager.NameNotFoundException {
        var plugin = pm.getPackageInfo("miui.systemui.plugin", 0);
        var info = plugin.applicationInfo;
        // 仅认已验证的原厂单包。其他构建即使版本名相同，也不能假定使用相同的模糊判定。
        if (plugin.getLongVersionCode() != 183029100L || !"18.3.2.91.0".equals(plugin.versionName)
            || !active(info) || !availableBase(info) || (info.flags & ApplicationInfo.FLAG_HAS_CODE) == 0
            || info.sourceDir == null || new File(info.sourceDir).length() != 25_310_922L) return false;
        // 硬件声明支持时仍可能被系统临时停用。无法确认当前窗口模糊可用时保留原入口。
        if (!PropUtils.getProp("ro.surface_flinger.supports_background_blur", false)) return false;
        var windows = app.getSystemService(WindowManager.class);
        return windows != null && windows.isCrossWindowBlurEnabled();
    }

    private static boolean nativeWallpaper(PackageManager pm) throws PackageManager.NameNotFoundException {
        String pkg = "com.miui.miwallpaper";
        var wallpaper = pm.getPackageInfo(pkg, 0);
        var info = wallpaper.applicationInfo;
        if (wallpaper.getLongVersionCode() != 500722000L || !active(info) || !availableBase(info)) return false;

        // 这版原厂先读覆盖后的布尔资源，关闭时再查设备数组。直接读取安装包会漏掉系统资源覆盖。
        var res = pm.getResourcesForApplication(info);
        int enabled = res.getIdentifier("enable_super_wallpaper", "bool", pkg);
        if (enabled == 0) return false;
        if (!res.getBoolean(enabled)) {
            int devices = res.getIdentifier("enable_super_wallpaper_device", "array", pkg);
            if (devices == 0 || !java.util.Arrays.asList(res.getStringArray(devices)).contains(Build.DEVICE)) return false;
        }

        // 原厂搜索给出主题壁纸的显式设置页。无需启动页面、调用壁纸服务或加载外部代码。
        String theme = "com.android.thememanager";
        var page = new ComponentName(theme, theme + ".settings.ThemeAndWallpaperSettingActivity");
        var target = pm.resolveActivity(new Intent().setComponent(page), 0);
        var activity = target == null ? null : target.activityInfo;
        return activity != null && activity.enabled && activity.exported && active(activity.applicationInfo)
            && theme.equals(activity.packageName) && page.getClassName().equals(activity.name);
    }

    private static boolean missingUsbChooser(PackageManager pm) throws PackageManager.NameNotFoundException {
        if (Build.VERSION.SDK_INT != 37) return false;
        String pkg = "com.android.settings";
        var settings = pm.getPackageInfo(pkg, 0);
        if (settings.getLongVersionCode() != 37L || !active(settings.applicationInfo)
            || !availableBase(settings.applicationInfo)) return false;
        // 清单仍声明旧类。核对详情页和两套已确认缺少旧实现的资源组合，未知版本保留入口。
        var alias = pm.getActivityInfo(new ComponentName(pkg, pkg + ".Settings$UsbDetailsActivity"), 0);
        if (!"com.android.settings.connecteddevice.usb.UsbPreferenceActivity".equals(alias.targetActivity)) return false;
        var res = pm.getResourcesForApplication(settings.applicationInfo);
        if (res.getIdentifier("development_settings", "xml", pkg) != 0x7f1800c2) return false;
        int defaults = res.getIdentifier("usb_default_fragment", "xml", pkg);
        int details = res.getIdentifier("usb_details_fragment", "xml", pkg);
        int webcam = res.getIdentifier("usb_use_uvc_webcam", "string", pkg);
        return (defaults == 0x7f180292 && details == 0x7f180293 && webcam == 0x7f1536ea)
            || (defaults == 0x7f180291 && details == 0x7f180292 && webcam == 0x7f1536dc);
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
