# SPDX-License-Identifier: AGPL-3.0-or-later
"""核对文件夹原生模糊与旧桌面类缺失的独立判断、异常回退和缓存时效。"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / 'app/src/main/java/com/sevtinge/hyperceiler/Os4AppCapabilities.java').read_text('utf8')
assert 'case LEGACY_HOME, NATIVE_HOME_BLUR, NATIVE_HOME_NO_WORD, HIDDEN_NATIVE_HOME -> homeCapability(pm, state);' in source


def method(signature):
    assert source.count(signature) == 1
    start = source.index(signature)
    return source[start:source.index('\n    }', start) + 6]


methods = '\n'.join(method(signature) for signature in (
    'public synchronized boolean test(', 'private boolean homeCapability(',
    'private static boolean pureNativeHome(', 'private static boolean active(',
    'private static boolean availableBase('))
expiry = next(line for line in source.splitlines() if 'private final long[] expiry =' in line)

# 仅读取生产方法。替身记录每个查询次数，避免把系统属性或设置读取失败当作开启。
test = '''import java.util.function.Consumer;
class Check {
    static final int GALLERY_NATIVE=6, LEGACY_HOME=15, NATIVE_HOME_BLUR=22,
        NATIVE_HOME_NO_WORD=23, HIDDEN_NATIVE_HOME=24, CAPABILITY_LIMIT=HIDDEN_NATIVE_HOME+1;
    static class SystemClock {
        static long now=1;
        static long elapsedRealtime() { return now; }
    }
    static class Meta {
        boolean nativePackage=true;
        String library="libapp_launcher.so";
        boolean getBoolean(String key) {
            assert key.equals("hyperos_package");
            return nativePackage;
        }
        String getString(String key) {
            assert key.equals("hyperos_app_lib_name");
            return library;
        }
    }
    static class ApplicationInfo {
        static final int FLAG_SYSTEM=1, FLAG_UPDATED_SYSTEM_APP=2, FLAG_SUSPENDED=4, FLAG_HAS_CODE=8;
        int flags=FLAG_SYSTEM;
        boolean enabled=true;
        String[] splitSourceDirs;
        String sourceDir="home.apk";
        Meta metaData=new Meta();
    }
    record File(String path) {
        static int reads;
        long length() {
            reads++;
            return switch (path) {
                case "home.apk" -> 61_506_900L;
                case "home344.apk" -> 61_519_188L;
                case "other.apk" -> 61_506_901L;
                case "denied.apk" -> throw new SecurityException();
                default -> 0L;
            };
        }
    }
    record ComponentName(String pkg, String cls) {}
    static class Page {
        boolean enabled=true, exported=true;
    }
    static class PackageManager {
        static final int GET_META_DATA=128;
        static class NameNotFoundException extends Exception {}
        ApplicationInfo applicationInfo=new ApplicationInfo();
        long version=801030343L;
        String versionName="RELEASE-8.01.03.343-261102-12071722-R";
        Page page=new Page();
        int queries, pages;
        boolean pageMissing, pageDenied;
        Page getActivityInfo(ComponentName name,int flags) throws NameNotFoundException {
            assert name.pkg().equals("com.miui.home") && flags==0;
            assert name.cls().equals("com.miui.home.settings.MiuiHomeSettingActivity");
            pages++;
            if (pageMissing) throw new NameNotFoundException();
            if (pageDenied) throw new SecurityException();
            return page;
        }
        boolean missing, denied, linkage;
        long getLongVersionCode() { return version; }
        PackageManager getPackageInfo(String name, int flags) throws NameNotFoundException {
            assert name.equals("com.miui.home") && flags==GET_META_DATA;
            queries++;
            if (missing) throw new NameNotFoundException();
            if (denied) throw new SecurityException();
            if (linkage) throw new NoSuchMethodError();
            return this;
        }
    }
    static class PropUtils {
        static int reads;
        static boolean supported, denied;
        static boolean getProp(String key, boolean fallback) {
            assert key.equals("persist.sys.background_blur_supported") && !fallback;
            reads++;
            if (denied) throw new SecurityException();
            return supported;
        }
    }
    static class Settings {
        static class Secure {
            static int reads;
            static Integer enabled;
            static boolean denied;
            static int getInt(Check resolver, String key, int fallback) {
                assert resolver!=null && key.equals("background_blur_enable") && fallback==0;
                reads++;
                if (denied) throw new SecurityException();
                return enabled==null ? fallback : enabled;
            }
        }
    }
    final PackageManager pm=new PackageManager();
    final Check app=this;
    Check getContentResolver() { return this; }
    int available;
    boolean query(int state) throws ReflectiveOperationException, PackageManager.NameNotFoundException {
        assert state==NATIVE_HOME_BLUR || state==LEGACY_HOME || state==NATIVE_HOME_NO_WORD || state==HIDDEN_NATIVE_HOME;
        return homeCapability(pm,state);
    }
''' + expiry + '\n' + methods + '''
    static int cases;
    static Check verify(boolean blur, boolean legacy, Consumer<PackageManager> setup) {
        Check instance=new Check();
        File.reads=PropUtils.reads=Settings.Secure.reads=0;
        PropUtils.supported=true;
        PropUtils.denied=Settings.Secure.denied=false;
        Settings.Secure.enabled=1;
        setup.accept(instance.pm);
        cases++;
        assert !instance.test(CAPABILITY_LIMIT) && instance.pm.queries==0;
        for (int i=0;i<100;i++) assert instance.test(NATIVE_HOME_BLUR)==blur : cases;
        assert instance.pm.queries==1 && File.reads<=1 && PropUtils.reads<=1 && Settings.Secure.reads<=1;
        if (blur) assert File.reads==1 && PropUtils.reads==1 && Settings.Secure.reads==1;
        if (instance.pm.version!=801030343L || !legacy) assert File.reads==0;
        if (!PropUtils.supported || PropUtils.denied) assert Settings.Secure.reads==0;
        int reads=File.reads+PropUtils.reads+Settings.Secure.reads;
        for (int i=0;i<100;i++) assert instance.test(LEGACY_HOME)==legacy : cases;
        assert instance.pm.queries==2 && reads==File.reads+PropUtils.reads+Settings.Secure.reads;
        assert instance.test(NATIVE_HOME_BLUR)==blur;
        return instance;
    }
    static Check verifyNoWord(boolean expected, int pages, Consumer<PackageManager> setup) {
        Check instance=new Check();
        File.reads=PropUtils.reads=Settings.Secure.reads=0;
        setup.accept(instance.pm);
        for(int i=0;i<100;i++) assert instance.test(NATIVE_HOME_NO_WORD)==expected;
        assert instance.pm.queries==1 && instance.pm.pages==pages && File.reads<=1;
        assert PropUtils.reads==0 && Settings.Secure.reads==0;
        return instance;
    }
    static void noWordCases() {
        verifyNoWord(false,0,p->p.version=801027719L);
        verifyNoWord(false,0,p->p.version++);
        verifyNoWord(false,0,p->p.versionName=null);
        verifyNoWord(false,0,p->p.versionName="其他渠道");
        verifyNoWord(false,0,p->p.applicationInfo.sourceDir="other.apk");
        verifyNoWord(false,0,p->p.applicationInfo.sourceDir="denied.apk");
        verifyNoWord(false,0,p->p.applicationInfo.metaData=null);
        verifyNoWord(false,0,p->p.applicationInfo.enabled=false);
        verifyNoWord(false,0,p->p.applicationInfo.flags|=ApplicationInfo.FLAG_HAS_CODE);
        verifyNoWord(false,0,p->p.applicationInfo.splitSourceDirs=new String[]{"分包"});
        verifyNoWord(false,1,p->p.page=null);
        verifyNoWord(false,1,p->p.page.exported=false);
        verifyNoWord(false,1,p->p.page.enabled=false);
        verifyNoWord(false,1,p->p.pageDenied=true);
        verifyNoWord(false,1,p->p.pageMissing=true);
        verifyNoWord(true,1,p->p.applicationInfo.flags=ApplicationInfo.FLAG_UPDATED_SYSTEM_APP);
        Check instance=verifyNoWord(true,1,p->{});
        instance.pm.page.enabled=false;
        SystemClock.now+=9999;
        assert instance.test(NATIVE_HOME_NO_WORD) && instance.pm.pages==1;
        SystemClock.now++;
        assert !instance.test(NATIVE_HOME_NO_WORD) && instance.pm.pages==2;
        instance.pm.page.enabled=true;
        SystemClock.now+=10000;
        assert instance.test(NATIVE_HOME_NO_WORD) && instance.pm.pages==3;
        assert PropUtils.reads==0 && Settings.Secure.reads==0;
        System.out.println("原厂无字模式能力与十秒缓存测试通过，百次查询仅读一次设置页，不读取开关。");
    }
    static void legacy344Cases() {
        Consumer<PackageManager> original=p->{
            p.version=801030344L;
            p.versionName="RELEASE-8.01.03.344-261102-12221729-R";
            p.applicationInfo.sourceDir="home344.apk";
        };
        Check instance=new Check();
        original.accept(instance.pm);
        File.reads=PropUtils.reads=Settings.Secure.reads=0;
        for(int i=0;i<100;i++) assert instance.test(LEGACY_HOME);
        assert instance.pm.queries==1 && File.reads==1;
        assert !instance.test(NATIVE_HOME_BLUR) && !instance.test(NATIVE_HOME_NO_WORD);
        assert !instance.test(HIDDEN_NATIVE_HOME) && instance.pm.pages==0;
        assert PropUtils.reads==0 && Settings.Secure.reads==0;
        instance.pm.applicationInfo.flags|=ApplicationInfo.FLAG_HAS_CODE;
        SystemClock.now+=9999;
        assert instance.test(LEGACY_HOME) && instance.pm.queries==4;
        SystemClock.now++;
        assert !instance.test(LEGACY_HOME) && instance.pm.queries==5;
        for (Consumer<PackageManager> setup:java.util.List.<Consumer<PackageManager>>of(
                p->p.version++,p->p.versionName=null,p->p.versionName="其他渠道",p->p.applicationInfo.sourceDir=null,
                p->p.applicationInfo.sourceDir="other.apk",p->p.applicationInfo.sourceDir="denied.apk",
                p->p.applicationInfo.splitSourceDirs=new String[]{"分包"},p->p.applicationInfo.enabled=false,
                p->p.applicationInfo.flags=0,p->p.applicationInfo.flags|=ApplicationInfo.FLAG_SUSPENDED,
                p->p.applicationInfo.metaData=null,p->p.applicationInfo.metaData.library="其他",
                p->p.applicationInfo.metaData.nativePackage=false,p->p.denied=true)) {
            Check other=new Check();
            original.andThen(setup).accept(other.pm);
            assert !other.test(LEGACY_HOME);
        }
        System.out.println("344 旧类判断、十秒缓存、独立效果隔离及混合包回退通过。");
    }
    static void homeFailureCases() {
        Check instance=new Check();
        instance.pm.pageDenied=true;
        PropUtils.denied=Settings.Secure.denied=true;
        File.reads=PropUtils.reads=Settings.Secure.reads=0;
        for (int i=0;i<100;i++) assert instance.test(HIDDEN_NATIVE_HOME);
        assert instance.pm.queries==1 && File.reads==1 && instance.pm.pages==0;
        assert PropUtils.reads==0 && Settings.Secure.reads==0;
        assert !instance.test(NATIVE_HOME_NO_WORD) && !instance.test(NATIVE_HOME_BLUR);
        assert instance.test(LEGACY_HOME);
        instance.pm.versionName="其他渠道";
        SystemClock.now+=9999;
        assert instance.test(HIDDEN_NATIVE_HOME) && instance.pm.queries==4;
        SystemClock.now++;
        assert !instance.test(HIDDEN_NATIVE_HOME) && instance.pm.queries==5;
        instance.pm.versionName="RELEASE-8.01.03.343-261102-12071722-R";
        SystemClock.now+=10000;
        assert instance.test(HIDDEN_NATIVE_HOME) && instance.pm.queries==6;
        for (Consumer<PackageManager> setup:java.util.List.<Consumer<PackageManager>>of(
                p->p.version=801027719L, p->p.version++, p->p.versionName=null, p->p.denied=true,
                p->p.applicationInfo.sourceDir="other.apk", p->p.applicationInfo.sourceDir="denied.apk",
                p->p.applicationInfo.flags|=ApplicationInfo.FLAG_HAS_CODE, p->p.applicationInfo.metaData=null,
                p->p.applicationInfo.splitSourceDirs=new String[]{"分包"}, p->p.applicationInfo.enabled=false)) {
            Check other=new Check();
            setup.accept(other.pm);
            assert !other.test(HIDDEN_NATIVE_HOME);
        }
        System.out.println("桌面失败项的版本限定、十秒缓存与异常回退测试通过。");
    }
    public static void main(String[] args) {
        noWordCases();
        legacy344Cases();
        homeFailureCases();
        verify(true,true,p->p.applicationInfo.flags=ApplicationInfo.FLAG_UPDATED_SYSTEM_APP);
        verify(true,true,p->p.applicationInfo.splitSourceDirs=new String[0]);
        verify(false,true,p->p.version=801027719L);
        verify(false,false,p->p.version++);
        verify(false,false,p->p.applicationInfo=null);
        verify(false,false,p->p.applicationInfo.enabled=false);
        verify(false,false,p->p.applicationInfo.flags=0);
        verify(false,false,p->p.applicationInfo.flags|=ApplicationInfo.FLAG_SUSPENDED);
        verify(false,false,p->p.applicationInfo.flags|=ApplicationInfo.FLAG_HAS_CODE);
        verify(false,false,p->p.applicationInfo.splitSourceDirs=new String[]{"分包"});
        verify(false,false,p->p.applicationInfo.metaData=null);
        verify(false,false,p->p.applicationInfo.metaData.nativePackage=false);
        verify(false,false,p->p.applicationInfo.metaData.library=null);
        verify(false,false,p->p.applicationInfo.metaData.library="其他库");
        verify(false,false,p->p.missing=true);
        verify(false,false,p->p.denied=true);
        verify(false,false,p->p.linkage=true);
        verify(false,true,p->p.applicationInfo.sourceDir=null);
        verify(false,true,p->p.applicationInfo.sourceDir="");
        verify(false,true,p->p.applicationInfo.sourceDir="other.apk");
        verify(false,true,p->p.applicationInfo.sourceDir="denied.apk");
        verify(false,true,p->PropUtils.supported=false);
        verify(false,true,p->PropUtils.denied=true);
        verify(false,true,p->Settings.Secure.enabled=null);
        verify(false,true,p->Settings.Secure.enabled=0);
        verify(false,true,p->Settings.Secure.enabled=2);
        verify(false,true,p->Settings.Secure.denied=true);

        Check instance=verify(true,true,p->{});
        Settings.Secure.enabled=0;
        SystemClock.now+=9999;
        assert instance.test(NATIVE_HOME_BLUR) && Settings.Secure.reads==1;
        SystemClock.now++;
        assert !instance.test(NATIVE_HOME_BLUR) && Settings.Secure.reads==2;
        Settings.Secure.enabled=1;
        SystemClock.now+=9999;
        assert !instance.test(NATIVE_HOME_BLUR) && Settings.Secure.reads==2;
        SystemClock.now++;
        assert instance.test(NATIVE_HOME_BLUR) && Settings.Secure.reads==3;
        assert instance.pm.queries==4 && File.reads==3 && PropUtils.reads==3;
        System.out.println("文件夹模糊与旧桌面判断 " + cases + " 组通过。每项百次调用至多查包一次，十秒后重新核对开关。");
    }
}'''

with tempfile.TemporaryDirectory() as tmp:
    Path(tmp, 'Check.java').write_text(test, encoding='utf8')
    subprocess.run(['java', '-ea', '--source', '17', 'Check.java'], cwd=tmp, check=True)
