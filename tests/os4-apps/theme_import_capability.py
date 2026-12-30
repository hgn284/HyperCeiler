# SPDX-License-Identifier: AGPL-3.0-or-later
"""核对原生主题导入按钮的版本、布局、按钮编号及缓存刷新。"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / 'app/src/main/java/com/sevtinge/hyperceiler/Os4AppCapabilities.java').read_text('utf8')
assert 'case NATIVE_THEME_IMPORT -> nativeThemeImport(pm);' in source


def method(name):
    assert source.count(name) == 1
    start = source.index(name)
    return source[start:source.index('\n    }', start) + 6]


methods = '\n'.join(method(name) for name in (
    'public synchronized boolean test(', 'private static boolean nativeThemeImport(',
    'private static boolean availableBase(', 'private static boolean active('))

# 在主机执行生产判定。仅模拟包管理器和时钟，不装载外部应用代码。
test = '''class Check {
    static final int GALLERY_NATIVE=6, NATIVE_THEME_IMPORT=12, CAPABILITY_LIMIT=13;
    static class SystemClock {
        static long now=1;
        static long elapsedRealtime(){return now;}
    }
    static class ApplicationInfo {
        static final int FLAG_SYSTEM=1, FLAG_UPDATED_SYSTEM_APP=2, FLAG_SUSPENDED=4;
        boolean enabled=true;
        int flags=FLAG_SYSTEM;
        String[] splitSourceDirs;
    }
    static class PackageManager {
        static class NameNotFoundException extends Exception {}
        ApplicationInfo applicationInfo=new ApplicationInfo();
        long version=11671L;
        int layout=0x7f0e0233, button=0x7f0b0526, queries, lookups;
        boolean denied, missing;
        PackageManager getPackageInfo(String pkg,int flags) throws NameNotFoundException {
            queries++;
            assert pkg.equals("com.android.thememanager") && flags==0;
            if(missing) throw new NameNotFoundException();
            return this;
        }
        long getLongVersionCode(){return version;}
        PackageManager getResourcesForApplication(ApplicationInfo info){
            assert info==applicationInfo;
            lookups++;
            if(denied) throw new SecurityException();
            return this;
        }
        int getIdentifier(String name,String type,String pkg){
            assert pkg.equals("com.android.thememanager");
            return switch(type+"/"+name){
                case "layout/me_theme_import_btn_layout" -> layout;
                case "id/import_btn" -> button;
                default -> throw new AssertionError(name);
            };
        }
    }
    final PackageManager pm=new PackageManager();
    final long[] expiry=new long[CAPABILITY_LIMIT];
    int available;
    boolean query(int state) throws ReflectiveOperationException,PackageManager.NameNotFoundException {
        assert state==NATIVE_THEME_IMPORT;
        return nativeThemeImport(pm);
    }
''' + methods + '''
    static void run(boolean expected, int lookups, java.util.function.Consumer<PackageManager> setup){
        Check app=new Check();
        setup.accept(app.pm);
        for(int i=0;i<100;i++) assert app.test(NATIVE_THEME_IMPORT)==expected;
        assert app.pm.queries==1 && app.pm.lookups==lookups;
    }
    public static void main(String[] args){
        run(true,1,p->p.applicationInfo.flags=ApplicationInfo.FLAG_UPDATED_SYSTEM_APP);
        run(true,1,p->{p.version=11622L;p.button=0x7f0b0525;});
        run(true,1,p->{p.version=11170L;p.layout=0x7f0e0207;p.button=0x7f0b04e7;});
        run(false,1,p->p.button=0x7f0b0525);
        run(false,1,p->p.version=11622L);
        run(false,1,p->p.layout=0x7f0e0207);
        run(false,1,p->{p.version=11170L;p.button=0x7f0b04e7;});
        run(false,1,p->p.button=0);
        run(false,1,p->p.layout=0);
        run(false,1,p->p.denied=true);
        run(false,0,p->p.version++);
        run(false,0,p->p.version+=1L<<32);
        run(false,0,p->p.missing=true);
        run(false,0,p->p.applicationInfo=null);
        run(false,0,p->p.applicationInfo.flags=0);
        run(false,0,p->p.applicationInfo.flags|=ApplicationInfo.FLAG_SUSPENDED);
        run(false,0,p->p.applicationInfo.enabled=false);
        run(false,0,p->p.applicationInfo.splitSourceDirs=new String[]{"分包"});
        Check app=new Check();
        assert app.test(NATIVE_THEME_IMPORT);
        app.pm.button=0x7f0b0525;
        SystemClock.now+=9999L;
        assert app.test(NATIVE_THEME_IMPORT) && app.pm.queries==1;
        SystemClock.now++;
        assert !app.test(NATIVE_THEME_IMPORT) && app.pm.queries==2;
        app.pm.version=11622L;
        SystemClock.now+=10000L;
        assert app.test(NATIVE_THEME_IMPORT) && app.pm.queries==3;
    }
}'''
with tempfile.TemporaryDirectory() as tmp:
    Path(tmp, 'Check.java').write_text(test, encoding='utf8')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', 'Check.java'], cwd=tmp, check=True)
    subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], cwd=tmp, check=True)
print('原生主题导入 18 组判据及缓存复查通过。每组 100 次读取仅查询一次包信息。')
