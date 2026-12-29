# SPDX-License-Identifier: AGPL-3.0-or-later
"""直接核对音量条模糊的原厂组件识别、系统能力与缓存过期后的入口恢复。"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / 'app/src/main/java/com/sevtinge/hyperceiler/Os4AppCapabilities.java').read_text('utf8')
assert 'case NATIVE_VOLUME_BLUR -> nativeVolumeBlur(pm);' in source


def method(signature):
    assert source.count(signature) == 1
    start = source.index(signature)
    return source[start:source.index('\n    }', start) + 6]


methods = '\n'.join(method(signature) for signature in (
    'public synchronized boolean test(', 'private boolean nativeVolumeBlur(',
    'private static boolean active(', 'private static boolean availableBase('))

# 用临时稀疏文件代替原厂包，仅检查长度。原厂代码与真实系统服务均不在主机执行。
test = '''import java.io.File;
import java.io.RandomAccessFile;
import java.util.function.Consumer;

class Check {
    static final int GALLERY_NATIVE=6, NATIVE_VOLUME_BLUR=19;
    static class SystemClock {
        static long now;
        static long elapsedRealtime() { return now; }
    }
    static class ApplicationInfo {
        static final int FLAG_SYSTEM=1, FLAG_UPDATED_SYSTEM_APP=2, FLAG_SUSPENDED=4, FLAG_HAS_CODE=8;
        int flags=FLAG_SYSTEM | FLAG_HAS_CODE;
        boolean enabled=true;
        String[] splitSourceDirs;
        String sourceDir="plugin.apk";
    }
    static class PackageManager {
        static class NameNotFoundException extends Exception {}
        ApplicationInfo applicationInfo=new ApplicationInfo();
        String versionName="18.3.2.91.0";
        long version=183029100L;
        int calls;
        boolean missing, denied;
        long getLongVersionCode() { return version; }
        PackageManager getPackageInfo(String name, int flags) throws NameNotFoundException {
            assert name.equals("miui.systemui.plugin") && flags==0;
            calls++;
            if (missing) throw new NameNotFoundException();
            if (denied) throw new SecurityException();
            return this;
        }
    }
    static class PropUtils {
        static boolean supported;
        static boolean getProp(String key, boolean fallback) {
            assert key.equals("ro.surface_flinger.supports_background_blur") && !fallback;
            return supported;
        }
    }
    static class WindowManager {
        boolean enabled=true, denied;
        boolean isCrossWindowBlurEnabled() {
            if (denied) throw new SecurityException();
            return enabled;
        }
    }
    final PackageManager pm=new PackageManager();
    final Check app=this;
    WindowManager windows=new WindowManager();
    WindowManager getSystemService(Class<?> type) {
        assert type==WindowManager.class;
        return windows;
    }
    final long[] expiry=new long[NATIVE_VOLUME_BLUR+1];
    int available;
    boolean query(int state) throws ReflectiveOperationException, PackageManager.NameNotFoundException {
        assert state==NATIVE_VOLUME_BLUR;
        return nativeVolumeBlur(pm);
    }
''' + methods + '''
    static void run(boolean expected, Consumer<Check> setup) {
        Check x=new Check();
        PropUtils.supported=true;
        setup.accept(x);
        for (int i=0;i<100;i++) assert x.test(NATIVE_VOLUME_BLUR)==expected;
        assert x.pm.calls==1;
    }
    public static void main(String[] args) throws Exception {
        try (RandomAccessFile file=new RandomAccessFile("plugin.apk", "rw")) {
            run(false,x->{});
            file.setLength(25_310_922L);
            run(true,x->{});
            run(true,x->x.pm.applicationInfo.flags=2|8);
            run(false,x->x.pm.version++);
            run(false,x->x.pm.versionName="18.3.2.91.1");
            run(false,x->x.pm.versionName=null);
            run(false,x->x.pm.applicationInfo=null);
            run(false,x->x.pm.applicationInfo.flags=8);
            run(false,x->x.pm.applicationInfo.flags=1);
            run(false,x->x.pm.applicationInfo.flags|=4);
            run(false,x->x.pm.applicationInfo.enabled=false);
            run(false,x->x.pm.applicationInfo.splitSourceDirs=new String[]{"其他分包"});
            run(false,x->x.pm.applicationInfo.sourceDir=null);
            run(false,x->x.pm.applicationInfo.sourceDir="missing.apk");
            run(false,x->x.pm.missing=true);
            run(false,x->x.pm.denied=true);
            run(false,x->PropUtils.supported=false);
            run(false,x->x.windows=null);
            run(false,x->x.windows.enabled=false);
            run(false,x->x.windows.denied=true);
            Check x=new Check();
            assert x.test(NATIVE_VOLUME_BLUR);
            x.windows.enabled=false;
            SystemClock.now+=10000;
            assert !x.test(NATIVE_VOLUME_BLUR) && x.pm.calls==2;
            x.windows.enabled=true;
            SystemClock.now+=10000;
            assert x.test(NATIVE_VOLUME_BLUR) && x.pm.calls==3;
            x.pm.version++;
            SystemClock.now+=10000;
            assert !x.test(NATIVE_VOLUME_BLUR) && x.pm.calls==4;
        }
    }
}'''

with tempfile.TemporaryDirectory() as tmp:
    Path(tmp, 'Check.java').write_text(test, encoding='utf8')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', 'Check.java'], cwd=tmp, check=True)
    subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], cwd=tmp, check=True)
print('音量条模糊二十组组件与系统能力对照通过。每组一百次读取只查询一次组件，缓存过期后重新核对。')
