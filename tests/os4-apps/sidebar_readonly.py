# SPDX-License-Identifier: AGPL-3.0-or-later
"""验证侧边栏只读开关初始化不会新增偏好，其他设备和选项仍可写入。"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / 'library/common/src/main/java/com/sevtinge/hyperceiler/common/utils/PrefsDataStore.java').read_text('utf8')
start = source.index('    public void putBoolean(')
method = source[start:source.index('\n    }', start) + 6]
test = '''class Check {
    @interface NonNull {}
    static final String KEY = "prefs_key_security_center_unlock_pad_sidebar";
    static class Os4FeatureStatus {
        static boolean blocked;
        static int calls;
        static boolean isUnavailable(String key) {
            assert KEY.equals(key);
            calls++;
            return blocked;
        }
    }
    static class PrefsBridge {
        static int writes;
        static Boolean saved;
        static void putByApp(String key, boolean value) {
            if (KEY.equals(key)) saved = value;
            writes++;
        }
    }
''' + method + '''
    public static void main(String[] args) {
        var store = new Check();
        for (var prior : new Boolean[]{null, true, false}) {
            PrefsBridge.saved = prior;
            PrefsBridge.writes = 0;
            Os4FeatureStatus.blocked = true;
            store.putBoolean(KEY, false);
            store.putBoolean(KEY, true);
            assert PrefsBridge.saved == prior && PrefsBridge.writes == 0;
            int calls = Os4FeatureStatus.calls;
            store.putBoolean("prefs_key_security_center_hide_sidebar", true);
            assert PrefsBridge.writes == 1 && Os4FeatureStatus.calls == calls;
            Os4FeatureStatus.blocked = false;
            store.putBoolean(KEY, true);
            assert PrefsBridge.saved && PrefsBridge.writes == 2;
            store.putBoolean(KEY, false);
            assert !PrefsBridge.saved && PrefsBridge.writes == 3;
        }
    }
}'''
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp, 'Check.java')
    path.write_text(test, encoding='utf8')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', '-d', tmp, path], check=True)
    subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], check=True)
print('侧边栏只读、原配置保留、可写设备及相邻开关验证通过。')
