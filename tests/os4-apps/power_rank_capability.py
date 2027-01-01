# SPDX-License-Identifier: AGPL-3.0-or-later
"""核实手机管家和系统设置的版本、组件、入口及十秒缓存。可选参数为项目根目录。"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
source = (root / 'app/src/main/java/com/sevtinge/hyperceiler/Os4AppCapabilities.java').read_text('utf8')
assert 'case NATIVE_MEMC -> nativeMemc(pm);' in source
assert 'case NATIVE_SETTINGS_ENTRIES -> nativeSettingsEntries(pm);' in source
assert 'case NATIVE_POWER_RANK -> nativePowerRank(pm);' in source
assert 'case NATIVE_VIDEO_BEAUTY -> nativeVideoBeauty(pm);' in source
assert 'new long[CAPABILITY_LIMIT]' in source
assert 'case HIDDEN_OPEN_CONFIRMATION -> failedOpenConfirmation(pm);' in source


def method(signature):
    assert source.count(signature) == 1
    start = source.index(signature)
    return source[start:source.index('\n    }', start) + 6]


methods = '\n'.join(method(signature) for signature in (
    'private static boolean matchesSecurityCenter(', 'private static boolean failedOpenConfirmation(',
    'public synchronized boolean test(', 'private static boolean nativePowerRank(', 'private static boolean nativeVideoBeauty(',
    'private static boolean matchesSettings(', 'private static boolean nativeMemc(',
    'private static boolean nativeSettingsEntries(', 'private static boolean active(', 'private static boolean availableBase('))

# 模拟包管理器、文件长度和设备属性，不创建安装包，也不启动手机管家。
test = '''import java.util.function.Consumer;
class Check {
    static final int GALLERY_NATIVE=6, NATIVE_POWER_RANK=20, NATIVE_SETTINGS_ENTRIES=21, HIDDEN_OPEN_CONFIRMATION=25, NATIVE_VIDEO_BEAUTY=27, NATIVE_MEMC=28, CAPABILITY_LIMIT=NATIVE_MEMC+1;
    static class SystemClock {
        static long now=1;
        static long elapsedRealtime() { return now; }
    }
    static class Build {
        static String DEVICE;
        static class VERSION { static int SDK_INT=37; static String INCREMENTAL="OS4.0.2.0.XNBCNXM"; }
    }
    static boolean enhance;
    static boolean feature(String name) {
        assert name.equals("support_screen_enhance_engine");
        return enhance;
    }
    static class PropUtils {
        static String frc, debugFrc;
        static String region;
        static boolean ability;
        static String getProp(String key,String fallback) {
            if (key.equals("ro.vendor.media.video.frc.support")) return frc;
            if (key.equals("debug.config.media.video.frc.support")) return debugFrc;
            assert key.equals("ro.miui.region") && fallback.isEmpty() : key;
            return region;
        }
        static boolean getProp(String key,boolean fallback) {
            // 只判断设备能力，禁止读取用户当前启用状态。
            assert key.equals("persist.vendor.vcb.ability") && !fallback : key;
            return ability;
        }
    }
    static class ApplicationInfo {
        static final int FLAG_SYSTEM=1, FLAG_UPDATED_SYSTEM_APP=2, FLAG_SUSPENDED=4, FLAG_HAS_CODE=8;
        int flags=FLAG_SYSTEM | FLAG_HAS_CODE;
        boolean enabled=true;
        String[] splitSourceDirs;
        String sourceDir="base.apk";
    }
    record File(String path) {
        static int reads;
        long length() {
            reads++;
            return switch (path) {
                case "settings.apk" -> 118_401_818L;
                case "base.apk" -> 66_791_459L;
                case "other.apk" -> 66_791_460L;
                case "denied.apk" -> throw new SecurityException();
                default -> 0L;
            };
        }
    }
    record ComponentName(String pkg, String name) {}
    static class ActivityInfo { boolean enabled=true, exported=true; }
    static class PackageManager {
        static class NameNotFoundException extends Exception {}
        ApplicationInfo applicationInfo=new ApplicationInfo();
        ActivityInfo engine=new ActivityInfo(), memc=new ActivityInfo();
        ActivityInfo page=new ActivityInfo(), developer=new ActivityInfo();
        String packageName="com.miui.securitycenter";
        String expectedPage="com.miui.powercenter.PowerMainActivity";
        String versionName="13.8.1-261023.0.1";
        long version=40001381L;
        int packages, pages;
        boolean missing, denied, pageMissing, pageDenied, linkage;
        long getLongVersionCode() { return version; }
        PackageManager getPackageInfo(String pkg, int flags) throws NameNotFoundException {
            assert pkg.equals(packageName) && flags==0;
            packages++;
            if (missing) throw new NameNotFoundException();
            if (denied) throw new SecurityException();
            if (linkage) throw new NoSuchMethodError();
            return this;
        }
        ActivityInfo getActivityInfo(ComponentName target, int flags) throws NameNotFoundException {
            assert target.pkg().equals(packageName) && flags==0;
            pages++;
            if (pageMissing) throw new NameNotFoundException();
            if (pageDenied) throw new SecurityException();
            if (packageName.equals("com.android.settings")) {
                if (target.name().equals(packageName+".display.ScreenEnhanceEngineActivity")) return engine;
                if (target.name().equals(packageName+".display.ScreenEnhanceEngineMemcActivity")) return memc;
                if (target.name().equals(packageName+".Settings$DevelopmentSettingsActivity")) return developer;
                assert target.name().equals(packageName+".SubSettings");
            } else assert target.name().equals(expectedPage) : target;
            return page;
        }
    }
    final PackageManager pm=new PackageManager();
    final long[] expiry=new long[CAPABILITY_LIMIT];
    int available;
    boolean query(int state) throws ReflectiveOperationException, PackageManager.NameNotFoundException {
        if (state==NATIVE_MEMC) return nativeMemc(pm);
        if (state==NATIVE_SETTINGS_ENTRIES) return nativeSettingsEntries(pm);
        if (state==HIDDEN_OPEN_CONFIRMATION) return failedOpenConfirmation(pm);
        if (state==NATIVE_VIDEO_BEAUTY) return nativeVideoBeauty(pm);
        assert state==NATIVE_POWER_RANK;
        return nativePowerRank(pm);
    }
''' + methods + '''
    static int cases;
    static void run(boolean expected, Consumer<PackageManager> setup) {
        // 两项共用同一个原厂包，复用版本、分包、停用和访问异常的全部反例。
        run(NATIVE_POWER_RANK,expected,setup);
        run(NATIVE_VIDEO_BEAUTY,expected,setup);
    }
    static void run(int state, boolean expected, Consumer<PackageManager> setup) {
        Check app=new Check();
        Build.VERSION.SDK_INT=37;
        File.reads=0;
        Build.DEVICE="shennong";
        PropUtils.region="CN";
        PropUtils.ability=true;
        if (state==NATIVE_VIDEO_BEAUTY)
            app.pm.expectedPage="com.miui.gamebooster.beauty.BeautySettingsActivity";
        setup.accept(app.pm);
        cases++;
        for (int i=0;i<100;i++) assert app.test(state)==expected : cases;
        assert app.pm.packages==(Build.VERSION.SDK_INT==37 ? 1 : 0) : cases;
        assert File.reads<=1 && app.pm.pages<=1 : cases;
        if (expected) assert File.reads==1 && app.pm.pages==1 : cases;
    }
    static void checkConfirmation(boolean expected, Consumer<PackageManager> setup) {
        Check app=new Check();
        Build.VERSION.SDK_INT=37;
        Build.VERSION.INCREMENTAL="OS4.0.2.0.XNBCNXM";
        File.reads=0;
        setup.accept(app.pm);
        for (int i=0;i<100;i++) assert app.test(HIDDEN_OPEN_CONFIRMATION)==expected;
        assert app.pm.packages<=1 && File.reads<=1 && app.pm.pages==0;
        if (expected) {
            app.pm.version++;
            SystemClock.now+=9999;
            assert app.test(HIDDEN_OPEN_CONFIRMATION);
            SystemClock.now++;
            assert !app.test(HIDDEN_OPEN_CONFIRMATION);
        }
    }
    static void checkSettings(boolean expected, Consumer<PackageManager> setup) {
        checkSettings(NATIVE_SETTINGS_ENTRIES,expected,setup);
        checkSettings(NATIVE_MEMC,expected,setup);
    }
    static void checkSettings(int state, boolean expected, Consumer<PackageManager> setup) {
        enhance=true;
        PropUtils.frc="true";
        PropUtils.debugFrc="";
        Check app=new Check();
        PackageManager pm=app.pm;
        pm.packageName="com.android.settings";
        pm.versionName="17";
        pm.version=37;
        pm.applicationInfo.sourceDir="settings.apk";
        Build.VERSION.SDK_INT=37;
        Build.VERSION.INCREMENTAL="OS4.0.2.0.XNBCNXM";
        File.reads=0;
        setup.accept(pm);
        for (int i=0;i<100;i++) assert app.test(state)==expected;
        assert pm.packages<=1 && File.reads<=1 && pm.pages<=2;
        if (expected) {
            assert pm.pages==2;
            (state==NATIVE_MEMC ? pm.memc : pm.developer).enabled=false;
            SystemClock.now+=9999;
            assert app.test(state) && pm.pages==2;
            SystemClock.now++;
            assert !app.test(state) && pm.pages==4;
        }
    }
    public static void main(String[] args) {
        checkSettings(true,p->{});
        checkSettings(false,p->Build.VERSION.INCREMENTAL="其他版本");
        checkSettings(false,p->Build.VERSION.SDK_INT=36);
        checkSettings(false,p->p.version++);
        checkSettings(false,p->p.versionName=null);
        checkSettings(false,p->p.applicationInfo=null);
        checkSettings(false,p->p.applicationInfo.enabled=false);
        checkSettings(false,p->p.applicationInfo.flags=8);
        checkSettings(false,p->p.applicationInfo.flags|=4);
        checkSettings(false,p->p.applicationInfo.splitSourceDirs=new String[]{"分包"});
        checkSettings(false,p->p.applicationInfo.sourceDir=null);
        checkSettings(false,p->p.applicationInfo.sourceDir="other.apk");
        checkSettings(false,p->p.applicationInfo.sourceDir="denied.apk");
        checkSettings(NATIVE_SETTINGS_ENTRIES,false,p->p.page.enabled=false);
        checkSettings(NATIVE_SETTINGS_ENTRIES,false,p->p.developer.enabled=false);
        checkSettings(NATIVE_SETTINGS_ENTRIES,true,p->p.memc.enabled=false);
        checkSettings(NATIVE_MEMC,true,p->p.developer.enabled=false);
        checkSettings(NATIVE_MEMC,false,p->p.engine.enabled=false);
        checkSettings(NATIVE_MEMC,false,p->p.memc.enabled=false);
        checkSettings(NATIVE_MEMC,false,p->enhance=false);
        // 实机只有第二个属性为 true。属性不能代替画质引擎本身的支持标记。
        checkSettings(NATIVE_MEMC,true,p->{PropUtils.frc=""; PropUtils.debugFrc="true";});
        checkSettings(NATIVE_MEMC,false,p->{PropUtils.frc=""; PropUtils.debugFrc="true"; enhance=false;});
        checkSettings(NATIVE_MEMC,false,p->{PropUtils.frc=""; PropUtils.debugFrc="false";});
        for (String value : new String[]{null,"","false","1"}) checkSettings(NATIVE_MEMC,false,p->PropUtils.frc=value);
        checkSettings(false,p->p.missing=true);
        checkSettings(false,p->p.pageMissing=true);
        checkSettings(false,p->p.pageDenied=true);
        System.out.println("原生设置入口正反例通过。动态画面补偿独立判断，每组百次读取仅查一次安装包，各核对一次页面。");
        checkConfirmation(true,p->{});
        checkConfirmation(true,p->p.pageMissing=true);
        checkConfirmation(false,p->Build.VERSION.INCREMENTAL="OS4.0.3.0.XNBCNXM");
        checkConfirmation(false,p->Build.VERSION.SDK_INT=36);
        checkConfirmation(false,p->p.version++);
        checkConfirmation(false,p->p.versionName=null);
        checkConfirmation(false,p->p.applicationInfo.enabled=false);
        checkConfirmation(false,p->p.applicationInfo.splitSourceDirs=new String[]{"分包"});
        checkConfirmation(false,p->p.applicationInfo.sourceDir="other.apk");
        checkConfirmation(false,p->p.applicationInfo.sourceDir="denied.apk");
        checkConfirmation(false,p->p.missing=true);
        System.out.println("链式启动弹窗版本、回退及缓存更新校验通过。");
        run(true,p->{});
        run(true,p->p.applicationInfo.flags=2|8);
        run(true,p->p.applicationInfo.splitSourceDirs=new String[0]);
        run(false,p->Build.VERSION.SDK_INT=36);
        run(false,p->Build.VERSION.SDK_INT=38);
        run(false,p->p.version++);
        run(false,p->p.version+=1L<<32);
        run(false,p->p.versionName="13.8.1-261023.0.2");
        run(false,p->p.versionName=null);
        run(false,p->p.applicationInfo=null);
        run(false,p->p.applicationInfo.enabled=false);
        run(false,p->p.applicationInfo.flags=8);
        run(false,p->p.applicationInfo.flags|=4);
        run(false,p->p.applicationInfo.splitSourceDirs=new String[]{"分包"});
        run(false,p->p.applicationInfo.sourceDir=null);
        run(false,p->p.applicationInfo.sourceDir="");
        run(false,p->p.applicationInfo.sourceDir="other.apk");
        run(false,p->p.applicationInfo.sourceDir="denied.apk");
        run(false,p->p.missing=true);
        run(false,p->p.denied=true);
        run(false,p->p.linkage=true);
        run(false,p->p.page=null);
        run(false,p->p.page.enabled=false);
        // 美颜页仅供手机管家内部使用，耗电排行则要求对外开放。
        run(NATIVE_POWER_RANK,false,p->p.page.exported=false);
        run(NATIVE_VIDEO_BEAUTY,true,p->p.page.exported=false);
        for (String value:new String[]{null,"","  ","unknown"}) {
            run(NATIVE_VIDEO_BEAUTY,false,p->Build.DEVICE=value);
            run(NATIVE_VIDEO_BEAUTY,false,p->PropUtils.region=value);
        }
        run(NATIVE_VIDEO_BEAUTY,false,p->Build.DEVICE="taoyao");
        run(NATIVE_VIDEO_BEAUTY,false,p->PropUtils.region="IN");
        run(NATIVE_VIDEO_BEAUTY,false,p->PropUtils.region="in");
        run(NATIVE_VIDEO_BEAUTY,false,p->PropUtils.ability=false);
        run(NATIVE_VIDEO_BEAUTY,true,p->{Build.DEVICE="other";PropUtils.region="ID";});
        run(false,p->p.pageMissing=true);
        run(false,p->p.pageDenied=true);

        // 正、负结果都缓存，入口权限恢复后必须重新识别。
        Check app=new Check();
        assert app.test(NATIVE_POWER_RANK);
        app.pm.pageDenied=true;
        SystemClock.now+=9999;
        assert app.test(NATIVE_POWER_RANK) && app.pm.packages==1;
        SystemClock.now++;
        assert !app.test(NATIVE_POWER_RANK) && app.pm.pages==2;
        app.pm.pageDenied=false;
        SystemClock.now+=9999;
        assert !app.test(NATIVE_POWER_RANK) && app.pm.packages==2;
        SystemClock.now++;
        assert app.test(NATIVE_POWER_RANK) && app.pm.pages==3;
        app.pm.version++;
        SystemClock.now+=10000;
        assert !app.test(NATIVE_POWER_RANK) && app.pm.packages==4 && app.pm.pages==3;
        System.out.println("耗电排行与视频通话美颜 " + cases + " 组通过，每组一百次读取至多查询一次包和入口，缓存到期后重新核对。");
    }
}'''

with tempfile.TemporaryDirectory() as tmp:
    Path(tmp, 'Check.java').write_text(test, encoding='utf8')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', 'Check.java'], cwd=tmp, check=True)
    subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], cwd=tmp, check=True)
