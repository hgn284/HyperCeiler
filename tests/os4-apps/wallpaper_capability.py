# SPDX-License-Identifier: AGPL-3.0-or-later
"""用生产代码核对原厂壁纸资源、系统入口、查询失败回退和缓存到期行为。"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root/'app/src/main/java/com/sevtinge/hyperceiler/Os4AppCapabilities.java').read_text('utf8')
assert 'case NATIVE_WALLPAPER -> nativeWallpaper(pm);' in source
assert 'new long[CAPABILITY_LIMIT]' in source

def method(name):
    assert source.count(name) == 1
    start = source.index(name)
    return source[start:source.index('\n    }', start) + 6]

methods = '\n'.join(method(name) for name in [
    'public synchronized boolean test(', 'private static boolean nativeWallpaper(',
    'private static boolean availableBase(', 'private static boolean active('])

# 仅模拟包管理器返回的数据。测试不装载任何应用代码，不运行系统服务。
test = '''class Check {
    static final int GALLERY_NATIVE=6, NATIVE_WALLPAPER=18, CAPABILITY_LIMIT=NATIVE_WALLPAPER+1;
    static class SystemClock { static long now=1; static long elapsedRealtime(){return now;} }
    static class Build { static String DEVICE="设备甲"; }
    static class ApplicationInfo {
        static final int FLAG_SYSTEM=1, FLAG_UPDATED_SYSTEM_APP=2, FLAG_SUSPENDED=4;
        boolean enabled=true; int flags=FLAG_SYSTEM; String[] splitSourceDirs;
    }
    record ComponentName(String pkg,String name) {String getClassName(){return name;}}
    static class Intent {ComponentName page; Intent setComponent(ComponentName p){page=p;return this;}}
    static class PackageManager {
        static class NameNotFoundException extends Exception {}
        static class Entry {
            String packageName="com.android.thememanager", name=packageName+".settings.ThemeAndWallpaperSettingActivity";
            boolean enabled=true, exported=true;
            ApplicationInfo applicationInfo=new ApplicationInfo();
        }
        Entry activityInfo=new Entry();
        ApplicationInfo applicationInfo=new ApplicationInfo();
        long version=500722000L;
        int queries, arrays;
        boolean overlay=true,missing,denied,hidden;
        String[] devices={"设备乙"};
        PackageManager getPackageInfo(String pkg,int flags)throws NameNotFoundException {
            queries++;
            assert pkg.equals("com.miui.miwallpaper") && flags==0;
            if(hidden)throw new NameNotFoundException();
            return this;
        }
        long getLongVersionCode(){return version;}
        PackageManager getResourcesForApplication(ApplicationInfo info){
            assert info==applicationInfo;
            if(denied)throw new SecurityException();
            return this;
        }
        int getIdentifier(String name,String type,String pkg){
            assert pkg.equals("com.miui.miwallpaper");
            if(missing)return 0;
            return switch(type+"/"+name){
                case "bool/enable_super_wallpaper" -> 1;
                case "array/enable_super_wallpaper_device" -> 2;
                default -> throw new AssertionError(name);
            };
        }
        boolean getBoolean(int id){assert id==1;return overlay;}
        String[] getStringArray(int id){assert id==2;arrays++;return devices;}
        PackageManager resolveActivity(Intent i,int flags){
            assert i.page.pkg().equals("com.android.thememanager") && flags==0;
            assert i.page.name().equals("com.android.thememanager.settings.ThemeAndWallpaperSettingActivity");
            return activityInfo==null?null:this;
        }
    }
    final PackageManager pm=new PackageManager();
    final long[] expiry=new long[CAPABILITY_LIMIT];
    int available;
    boolean query(int state)throws ReflectiveOperationException,PackageManager.NameNotFoundException {
        assert state==NATIVE_WALLPAPER;
        return nativeWallpaper(pm);
    }
''' + methods + '''
    static void run(boolean expected,java.util.function.Consumer<PackageManager> setup){
        Check app=new Check();setup.accept(app.pm);
        for(int i=0;i<100;i++)assert app.test(NATIVE_WALLPAPER)==expected;
        assert app.pm.queries==1;
    }
    public static void main(String[] args){
        run(true,p->p.applicationInfo.flags=2);
        run(true,p->{p.overlay=false;p.devices=new String[]{"设备甲"};});
        run(false,p->p.overlay=false);
        run(false,p->p.version++);
        run(false,p->p.hidden=true);
        run(false,p->p.missing=true);
        run(false,p->p.denied=true);
        run(false,p->p.applicationInfo.flags=0);
        run(false,p->p.applicationInfo.flags|=4);
        run(false,p->p.applicationInfo.enabled=false);
        run(false,p->p.applicationInfo.splitSourceDirs=new String[]{"其他组件"});
        run(false,p->p.activityInfo=null);
        run(false,p->p.activityInfo.enabled=false);
        run(false,p->p.activityInfo.exported=false);
        run(false,p->p.activityInfo.applicationInfo.flags=0);
        run(false,p->p.activityInfo.applicationInfo.flags|=4);
        run(false,p->p.activityInfo.name="其他入口");
        run(false,p->p.activityInfo.packageName="其他应用");
        Check app=new Check();
        assert app.test(18) && app.pm.arrays==0;
        app.pm.overlay=false;SystemClock.now+=9999;
        assert app.test(18) && app.pm.queries==1;
        SystemClock.now++;
        assert !app.test(18) && app.pm.queries==2 && app.pm.arrays==1;
        app.pm.overlay=true;SystemClock.now+=10000;
        assert app.test(18) && app.pm.queries==3 && app.pm.arrays==1;
    }
}'''
with tempfile.TemporaryDirectory() as tmp:
    Path(tmp,'Check.java').write_text(test,encoding='utf8')
    subprocess.run(['javac','--release','17','-encoding','UTF-8','Check.java'],cwd=tmp,check=True)
    subprocess.run(['java','-ea','-cp',tmp,'Check'],cwd=tmp,check=True)
print('超级壁纸十八组能力判据及缓存到期复查通过。每组一百次读取只查询一次包信息。')
