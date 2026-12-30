# SPDX-License-Identifier: AGPL-3.0-or-later
"""复用生产读写方法，核对旧真值、未设置键、可写设备与相邻开关。"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / 'library/common/src/main/java/com/sevtinge/hyperceiler/common/utils/PrefsDataStore.java').read_text('utf8')


def method(prefix):
    start = source.index('    public ' + prefix)
    return source[start:source.index('\n    }', start) + 6]


test = """class Check {
    @interface NonNull {}
    static final String OTHER = "prefs_key_security_center_hide_sidebar";
    static class Os4FeatureStatus {
        static boolean blocked;
        static boolean isUnavailable(String key) {
            return blocked && !OTHER.equals(key);
        }
    }
    static class PrefsBridge {
        static int writes;
        static Boolean saved;
        static boolean getBoolean(String key, boolean fallback) {
            return saved == null ? fallback : saved;
        }
        static void putByApp(String key, boolean value) {
            saved = value;
            writes++;
        }
    }
""" + method('void putBoolean(') + method('boolean getBoolean(') + """
    public static void main(String[] args) {
        var store = new Check();
        for (String key : new String[]{"prefs_key_security_center_unlock_pad_sidebar",
                                       "prefs_key_gallery_enable_pdf", "prefs_key_home_other_mi_pad_enable_more_setting"}) {
            for (var prior : new Boolean[]{null, true, false}) {
                PrefsBridge.saved = prior;
                PrefsBridge.writes = 0;
                Os4FeatureStatus.blocked = true;
                assert !store.getBoolean(key, true);
                store.putBoolean(key, false);
                store.putBoolean(key, true);
                assert PrefsBridge.writes == (Boolean.TRUE.equals(prior) ? 1 : 0);
                assert PrefsBridge.saved == (prior == null ? null : Boolean.FALSE);
                assert !store.getBoolean(key, true);
                store.putBoolean(OTHER, true);
                assert store.getBoolean(OTHER, false);
                Os4FeatureStatus.blocked = false;
                assert store.getBoolean(key, false);
                store.putBoolean(key, false);
                assert !store.getBoolean(key, true);
                store.putBoolean(key, true);
                assert store.getBoolean(key, false);
            }
        }
    }
}"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp, 'Check.java')
    path.write_text(test, encoding='utf8')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', '-d', tmp, path], check=True)
    subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], check=True)
print('不适用开关旧值关闭、缺省值不写入、可写设备和相邻项验证通过。')
