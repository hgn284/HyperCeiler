# SPDX-License-Identifier: AGPL-3.0-or-later
"""核实原生耗电排行的系统版本、组件、入口及十秒缓存。可选参数为项目根目录。"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
source = (root / 'app/src/main/java/com/sevtinge/hyperceiler/Os4AppCapabilities.java').read_text('utf8')
assert 'case NATIVE_POWER_RANK -> nativePowerRank(pm);' in source
assert 'new long[NATIVE_POWER_RANK + 1]' in source


def method(signature):
    assert source.count(signature) == 1
    start = source.index(signature)
    return source[start:source.index('\n    }', start) + 6]


methods = '\n'.join(method(signature) for signature in (
    'public synchronized boolean test(', 'private static boolean nativePowerRank(',
    'private static boolean active(', 'private static boolean availableBase('))

# 只模拟包管理器和文件长度，不创建安装包，也不启动手机管家。
test = '''import java.util.function.Consumer;
class Check {
    static final int GALLERY_NATIVE=6, NATIVE_POWER_RANK=20;
    static class SystemClock {
        static long now=1;
        static long elapsedRealtime() { return now; }
    }
    static class Build { static class VERSION { static int SDK_INT=37; } }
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
        ActivityInfo page=new ActivityInfo();
        String versionName="13.8.1-261023.0.1";
        long version=40001381L;
        int packages, pages;
        boolean missing, denied, pageMissing, pageDenied, linkage;
        long getLongVersionCode() { return version; }
        PackageManager getPackageInfo(String pkg, int flags) throws NameNotFoundException {
            assert pkg.equals("com.miui.securitycenter") && flags==0;
            packages++;
            if (missing) throw new NameNotFoundException();
            if (denied) throw new SecurityException();
            if (linkage) throw new NoSuchMethodError();
            return this;
        }
        ActivityInfo getActivityInfo(ComponentName target, int flags) throws NameNotFoundException {
            assert target.pkg().equals("com.miui.securitycenter") && flags==0;
            assert target.name().equals("com.miui.powercenter.PowerMainActivity");
            pages++;
            if (pageMissing) throw new NameNotFoundException();
            if (pageDenied) throw new SecurityException();
            return page;
        }
    }
    final PackageManager pm=new PackageManager();
    final long[] expiry=new long[NATIVE_POWER_RANK+1];
    int available;
    boolean query(int state) throws ReflectiveOperationException, PackageManager.NameNotFoundException {
        assert state==NATIVE_POWER_RANK;
        return nativePowerRank(pm);
    }
''' + methods + '''
    static int cases;
    static void run(boolean expected, Consumer<PackageManager> setup) {
        Check app=new Check();
        Build.VERSION.SDK_INT=37;
        File.reads=0;
        setup.accept(app.pm);
        cases++;
        for (int i=0;i<100;i++) assert app.test(NATIVE_POWER_RANK)==expected : cases;
        assert app.pm.packages==(Build.VERSION.SDK_INT==37 ? 1 : 0) : cases;
        assert File.reads<=1 && app.pm.pages<=1 : cases;
        if (expected) assert File.reads==1 && app.pm.pages==1 : cases;
    }
    public static void main(String[] args) {
        run(true,p->{});
        run(true,p->p.applicationInfo.flags=2|8);
        run(true,p->p.applicationInfo.splitSourceDirs=new String[0]);
        run(false,p->Build.VERSION.SDK_INT=36);
        run(false,p->Build.VERSION.SDK_INT=38);
        run(false,p->p.version++);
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
        run(false,p->p.page.exported=false);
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
        System.out.println("原生耗电排行 " + cases + " 组通过，每组一百次读取至多查询一次包和入口，缓存到期后重新核对。");
    }
}'''

with tempfile.TemporaryDirectory() as tmp:
    Path(tmp, 'Check.java').write_text(test, encoding='utf8')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', 'Check.java'], cwd=tmp, check=True)
    subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], cwd=tmp, check=True)
