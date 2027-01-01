# SPDX-License-Identifier: AGPL-3.0-or-later
"""用原有缓存和超级文档判定检查原厂单包、入口、系统标记及未知情况回退。"""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
source = (root / 'app/src/main/java/com/sevtinge/hyperceiler/Os4AppCapabilities.java').read_text('utf8')
assert 'case NATIVE_FILE_PARSE -> nativeFileParse(pm);' in source
methods = re.findall(
    r'^    (?:public synchronized|private static) boolean (?:nativeFileParse|active|availableBase|test)\(.*?^    }',
    source, re.S | re.M)
assert len(methods) == 4

# 保留反射使用的真实类名。缺少任意一个类时另起虚拟机，避免已加载的类掩盖异常。
files = {
    'miui/os/Build.java': '''package miui.os;
public class Build { public static boolean IS_MIUI_LITE_VERSION; }''',
    'android/app/ActivityManager.java': '''package android.app;
public class ActivityManager {
    public static boolean nativeOnly, denied;
    public static boolean isNativeAndroidStatic() {
        if (denied) throw new SecurityException();
        return nativeOnly;
    }
}''',
    'Check.java': '''import android.app.ActivityManager;
class Check {
    static final int GALLERY_NATIVE=6, NATIVE_FILE_PARSE=26;
    static final String PKG="com.android.fileexplorer";
    static class SystemClock { static long now; static long elapsedRealtime(){return now;} }
    static class Build { static class VERSION { static int SDK_INT=37; static String INCREMENTAL="unknown"; } }
    static class PropUtils {
        static String mod="shennong";
        static String getProp(String key,String fallback) {
            assert key.equals("ro.product.mod_device") && fallback.isEmpty();
            return mod;
        }
    }
    static class ApplicationInfo {
        static final int FLAG_SYSTEM=1, FLAG_UPDATED_SYSTEM_APP=2, FLAG_SUSPENDED=4, FLAG_HAS_CODE=8;
        int flags=FLAG_SYSTEM|FLAG_HAS_CODE;
        boolean enabled=true;
        String[] splitSourceDirs;
        String sourceDir="base.apk";
    }
    static final String FACTORY="/product/app/MIUIFileExplorer/MIUIFileExplorer.apk";
    record File(String path) { long length(){return "base.apk".equals(path) || FACTORY.equals(path) ? 22522561L : 22522560L;} }
    record ComponentName(String pkg,String name) {}
    static class Page { boolean enabled=true; }
    static class PackageManager {
        static class NameNotFoundException extends Exception {}
        ApplicationInfo applicationInfo=new ApplicationInfo();
        Page settings=new Page(), preview=new Page();
        long version=9310;
        String versionName="9.3.1.0";
        int reads, pages;
        boolean missing, denied;
        long getLongVersionCode(){return version;}
        PackageManager getPackageInfo(String pkg,int flags) throws NameNotFoundException {
            assert pkg.equals(PKG) && flags==0;
            reads++;
            if (missing) throw new NameNotFoundException();
            return this;
        }
        Page getActivityInfo(ComponentName page,int flags) throws NameNotFoundException {
            assert page.pkg.equals(PKG) && flags==0;
            pages++;
            if (denied) throw new SecurityException();
            Page result=switch(page.name) {
                case PKG+".activity.SettingActivity" -> settings;
                case PKG+".activity.fileparse.FileParsePreviewActivity" -> preview;
                default -> throw new AssertionError(page);
            };
            if (result==null) throw new NameNotFoundException();
            return result;
        }
    }
    final PackageManager pm=new PackageManager();
    final long[] expiry=new long[NATIVE_FILE_PARSE+1];
    int available;
    boolean query(int state) throws ReflectiveOperationException, PackageManager.NameNotFoundException {
        assert state==NATIVE_FILE_PARSE;
        return nativeFileParse(pm);
    }
''' + '\n'.join(methods) + '''
    static int cases;
    static void run(boolean expected,java.util.function.Consumer<PackageManager> setup) {
        Check app=new Check();
        setup.accept(app.pm);
        cases++;
        for (int i=0;i<100;i++) assert app.test(NATIVE_FILE_PARSE)==expected : cases;
        assert app.pm.reads<=1 && app.pm.pages<=2;
        if (expected) assert app.pm.reads==1 && app.pm.pages==2;
    }
    public static void main(String[] args) {
        if (args.length!=0) {
            assert !new Check().test(NATIVE_FILE_PARSE) : args[0];
            run(false,p->p.applicationInfo.sourceDir=FACTORY);
            Build.VERSION.INCREMENTAL="OS4.0.2.0.XNBCNXM";
            run(false,p->{});
            run(true,p->p.applicationInfo.sourceDir=FACTORY);
            run(false,p->{p.applicationInfo.sourceDir=FACTORY;p.preview.enabled=false;});
            run(false,p->{p.applicationInfo.sourceDir=FACTORY;p.applicationInfo.flags|=ApplicationInfo.FLAG_UPDATED_SYSTEM_APP;});
            Build.VERSION.SDK_INT=36;
            run(false,p->p.applicationInfo.sourceDir=FACTORY);
            return;
        }
        run(true,p->{});
        run(true,p->p.applicationInfo.flags=ApplicationInfo.FLAG_UPDATED_SYSTEM_APP|ApplicationInfo.FLAG_HAS_CODE);
        run(true,p->p.applicationInfo.splitSourceDirs=new String[0]);
        run(false,p->p.missing=true);
        run(false,p->p.version++);
        run(false,p->p.version+=1L<<32);
        run(false,p->p.versionName="9.3.1.1");
        run(false,p->p.versionName=null);
        run(false,p->p.applicationInfo=null);
        run(false,p->p.applicationInfo.flags=ApplicationInfo.FLAG_HAS_CODE);
        run(false,p->p.applicationInfo.flags=ApplicationInfo.FLAG_SYSTEM);
        run(false,p->p.applicationInfo.enabled=false);
        run(false,p->p.applicationInfo.flags|=ApplicationInfo.FLAG_SUSPENDED);
        run(false,p->p.applicationInfo.splitSourceDirs=new String[]{"split.apk"});
        run(false,p->p.applicationInfo.sourceDir=null);
        run(false,p->p.applicationInfo.sourceDir="other.apk");
        run(false,p->p.settings=null);
        run(false,p->p.preview=null);
        run(false,p->p.settings.enabled=false);
        run(false,p->p.preview.enabled=false);
        run(false,p->p.denied=true);
        for (String value:new String[]{"","  ","shennong_global","a_global_in",null})
            run(false,p->PropUtils.mod=value);
        PropUtils.mod="other";
        run(true,p->{});
        run(false,p->miui.os.Build.IS_MIUI_LITE_VERSION=true);
        miui.os.Build.IS_MIUI_LITE_VERSION=false;
        run(false,p->ActivityManager.nativeOnly=true);
        ActivityManager.nativeOnly=false;
        run(false,p->ActivityManager.denied=true);
        ActivityManager.denied=false;

        // 组件停用或恢复后，正反两种缓存都必须按时失效。
        Check app=new Check();
        assert app.test(NATIVE_FILE_PARSE);
        for (boolean enabled:new boolean[]{false,true}) {
            app.pm.preview.enabled=enabled;
            SystemClock.now+=9999;
            assert app.test(NATIVE_FILE_PARSE)!=enabled;
            SystemClock.now++;
            assert app.test(NATIVE_FILE_PARSE)==enabled;
        }
        assert app.pm.reads==3;
        System.out.println(cases);
    }
}'''
}

with tempfile.TemporaryDirectory() as tmp:
    for filename, text in files.items():
        path = Path(tmp, filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf8')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', *files], cwd=tmp, check=True)
    command = ['java', '-ea', '-cp', tmp, 'Check']
    cases = subprocess.check_output(command, cwd=tmp, text=True).strip()
    for filename in ('miui/os/Build.class', 'android/app/ActivityManager.class'):
        path = Path(tmp, filename)
        hidden = path.rename(path.with_suffix('.absent'))
        try:
            subprocess.run([*command, filename], cwd=tmp, check=True)
        finally:
            hidden.rename(path)
print(f'超级文档 {cases} 组判定及缓存刷新通过。系统标记缺失时仅匹配实测预装组合。')
