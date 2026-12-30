# SPDX-License-Identifier: AGPL-3.0-or-later
"""编译完整生产 PrefsBridge，核验不适用开关的存量清理、导入和通知。无需 Android 设备。"""
from pathlib import Path
import argparse
import subprocess
import tempfile


stubs = {
    'NonNull.java': 'package androidx.annotation; public @interface NonNull {}',
    'Nullable.java': 'package androidx.annotation; public @interface Nullable {}',
    'TextUtils.java': '''package android.text;
public class TextUtils {
    public static boolean isEmpty(CharSequence s) { return s == null || s.length() == 0; }
}''',
    'AndroidLog.java': '''package com.sevtinge.hyperceiler.common.log;
public class AndroidLog {
    public static void w(String tag, String message, Throwable... error) {}
}''',
    'PrefsChangeObserver.java': '''package com.sevtinge.hyperceiler.common.utils.prefs;
public class PrefsChangeObserver {
    public static class PrefToUri {
        public static String prefToUri(PrefType t, String k) { return t + "/" + k; }
        public static String anyPrefToUri(PrefType t, String k) { return "any/" + t + "/" + k; }
    }
}''',
    'Context.java': '''package android.content;
import java.util.*;
public class Context {
    public static final int MODE_PRIVATE = 0;
    public final SharedPreferences local = new SharedPreferences();
    public final List<String> events = new ArrayList<>();
    public Context createDeviceProtectedStorageContext() { return this; }
    public SharedPreferences getSharedPreferences(String name, int mode) { return local; }
    public Context getContentResolver() { return this; }
    public void notifyChange(String uri, Object observer) { events.add(uri); }
}''',
    'SharedPreferences.java': '''package android.content;
import java.util.*;
public class SharedPreferences {
    public final Map<String, Object> data = new LinkedHashMap<>();
    public int scans, edits, writes, commits;
    public String fault = "";
    public Map<String, ?> getAll() {
        scans++;
        if (fault.equals("scan")) throw new IllegalStateException();
        return new LinkedHashMap<>(data);
    }
    public boolean getBoolean(String key, boolean d) { return (boolean)data.getOrDefault(key, d); }
    public String getString(String k, String d) { throw new AssertionError(); }
    public int getInt(String k, int d) { throw new AssertionError(); }
    public float getFloat(String k, float d) { throw new AssertionError(); }
    public long getLong(String k, long d) { throw new AssertionError(); }
    public Set<String> getStringSet(String k, Set<String> d) { throw new AssertionError(); }
    public Editor edit() {
        edits++;
        if (fault.equals("readonly")) throw new UnsupportedOperationException();
        if (fault.equals("edit")) throw new IllegalStateException();
        return new Editor();
    }
    public final class Editor {
        private final Map<String, Object> pending = new LinkedHashMap<>();
        private Editor put(String k, Object v) {
            writes++;
            if (fault.equals("put")) throw new IllegalStateException();
            pending.put(k, v);
            return this;
        }
        public Editor putBoolean(String k, boolean v) { return put(k, v); }
        public Editor putString(String k, String v) { return put(k, v); }
        public Editor putInt(String k, int v) { return put(k, v); }
        public Editor putFloat(String k, float v) { return put(k, v); }
        public Editor putLong(String k, long v) { return put(k, v); }
        public Editor putStringSet(String k, Set<String> v) { return put(k, v); }
        public Editor remove(String k) { return put(k, null); }
        public Editor clear() { throw new AssertionError(); }
        public boolean commit() {
            commits++;
            if (fault.equals("throw")) throw new IllegalStateException();
            if (fault.equals("reject")) return false;
            pending.forEach((k, v) -> {
                if (v == null) data.remove(k);
                else data.put(k, v);
            });
            return true;
        }
    }
}''',
}

suite = '''import android.content.Context;
import android.content.SharedPreferences;
import java.util.*;
import static com.sevtinge.hyperceiler.common.utils.PrefsBridge.*;

class Check {
    static final String A = "prefs_key_gallery_enable_ocr";
    static final String B = "prefs_key_gallery_enable_pdf";
    static final String OTHER = "prefs_key_gallery_enable_id_photo";
    static final String OFF = "prefs_key_gallery_longer_trashbin_time";
    static final Set<String> BLOCKED = Set.of(A, B, OFF);
    static Context app;
    static SharedPreferences local, remote;

    static void init() {
        app = new Context();
        local = app.local;
        remote = new SharedPreferences();
        initForApp(app);
        setRemotePrefs(null);
    }

    static void pair(Map<String, ?> values) {
        init();
        local.data.putAll(values);
        remote.data.putAll(values);
        setRemotePrefs(remote);
        local.scans = remote.scans = remote.edits = 0;
        assert app.events.isEmpty();
    }

    static void notices(String... keys) {
        List<String> expected = new ArrayList<>();
        for (String key : keys) {
            expected.add("Boolean/" + key);
            expected.add("any/Boolean/" + key);
        }
        Collections.sort(expected);
        Collections.sort(app.events);
        assert app.events.equals(expected) : app.events;
        app.events.clear();
    }

    static void batch() {
        pair(Map.of(A, true, B, true, OTHER, true, OFF, false, "count", 9, "enabled", "true"));
        List<String> tested = new ArrayList<>();
        setUnavailableSwitchRule(k -> { tested.add(k); return BLOCKED.contains(k); });
        turnOffUnavailableSwitches();
        assert tested.size() == 3 && Set.copyOf(tested).equals(Set.of(A, B, OTHER));
        assert local.scans == 1 && remote.scans == 0;
        var expected = Map.of(A, false, B, false, OTHER, true, OFF, false, "count", 9, "enabled", "true");
        for (var store : List.of(local, remote)) {
            assert store.data.equals(expected) : store.data;
            assert store.writes == 2 && store.edits == 1 && store.commits == 1;
        }
        notices(A, B);
        turnOffUnavailableSwitches();
        assert local.edits == 1 && remote.edits == 1;
        notices();

        // 规则判定期间其他写入已删除或关闭该键，不能把旧值重新写回。
        init();
        local.data.put(A, true);
        local.data.put(B, true);
        setUnavailableSwitchRule(k -> {
            if (k.equals(A)) local.data.remove(k);
            else local.data.put(k, false);
            return true;
        });
        turnOffUnavailableSwitches();
        assert local.data.equals(Map.of(B, false)) && local.edits == 0;
        notices();
    }

    static void imports() {
        pair(Map.of());
        setUnavailableSwitchRule(BLOCKED::contains);
        putByApp("gallery_enable_ocr", true);
        putByApp(B, true);
        putByApp(OTHER, true);
        putByApp(OFF, false);
        var expected = Map.of(A, false, B, false, OTHER, true, OFF, false);
        assert local.data.equals(expected) && remote.data.equals(expected);
        notices(A, B, OTHER, OFF);
        for (Object v : List.of(7, 8L, "true", 0.3f, Set.of("a", "b"))) {
            putByApp(A, v);
            assert v.equals(local.data.get(A)) && v.equals(remote.data.get(A));
        }
        putByApp(A, null);
        assert !local.data.containsKey(A) && !remote.data.containsKey(A);

        // 启动时服务尚未绑定，绑定后才能修复远端旧值。
        init();
        local.data.put(A, true);
        remote.data.put(A, true);
        turnOffUnavailableSwitches();
        notices(A);
        assert local.data.equals(Map.of(A, false)) && remote.edits == 0;
        setRemotePrefs(remote);
        assert remote.data.equals(local.data);
        notices(A);
    }

    static void readFailures() {
        pair(Map.of(A, true));
        local.fault = "scan";
        turnOffUnavailableSwitches();
        assert local.scans == 1 && local.edits == 0 && remote.edits == 0;
        assert local.data.equals(Map.of(A, true)) && local.data.equals(remote.data);
        notices();

        // 单键判断失败或重读时类型发生变化，保留该键，其他已确认的布尔开关仍能批量关闭。
        for (boolean typeChanged : new boolean[]{false, true}) {
            pair(Map.of(A, true, B, true));
            setUnavailableSwitchRule(k -> {
                if (A.equals(k)) {
                    if (!typeChanged) throw new IllegalStateException();
                    local.data.put(k, "1");
                }
                return true;
            });
            turnOffUnavailableSwitches();
            assert local.data.equals(Map.of(A, typeChanged ? "1" : true, B, false));
            assert remote.data.equals(Map.of(A, true, B, false));
            assert local.writes == 1 && remote.writes == 1;
            notices(B);
            if (!typeChanged) {
                putByApp(A, true);
                assert local.data.get(A).equals(true) && remote.data.get(A).equals(true);
            }
        }
        setUnavailableSwitchRule(BLOCKED::contains);
    }

    static void failures(boolean bulk, String... faults) {
        for (String fault : faults) {
            for (boolean localFailure : new boolean[]{true, false}) {
                pair(Map.of(A, true));
                (localFailure ? local : remote).fault = fault;
                if (bulk) turnOffUnavailableSwitches();
                else putByApp(A, true);
                assert local.data.equals(Map.of(A, localFailure)) : fault;
                assert remote.data.equals(Map.of(A, true)) : fault;
                if (localFailure) {
                    assert remote.edits == 0;
                    notices();
                } else {
                    notices(A);
                }
            }
        }
    }

    public static void main(String[] args) {
        // 未注册规则的旧版系统必须走原写入逻辑。
        turnOffUnavailableSwitches();
        pair(Map.of());
        putByApp(A, true);
        turnOffUnavailableSwitches();
        assert local.data.equals(Map.of(A, true)) && remote.data.equals(local.data);
        assert local.scans == 0;
        notices(A);
        batch();
        imports();
        readFailures();
        for (boolean bulk : new boolean[]{true, false}) {
            failures(bulk, "readonly", "edit", "put", "reject", "throw");
        }

        pair(Map.of(A, true));
        initForHook(remote);
        setUnavailableSwitchRule(k -> { throw new AssertionError(); });
        putByApp(A, true);
        turnOffUnavailableSwitches();
        assert local.scans == 0 && local.edits == 0 && remote.edits == 0;
        notices();
    }
}
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-root', type=Path, default=Path(__file__).resolve().parents[2])
    root = parser.parse_args().source_root
    common = root / 'library/common/src/main/java/com/sevtinge/hyperceiler/common/utils'
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        for name, text in {**stubs, 'Check.java': suite}.items():
            (path / name).write_text(text, encoding='utf8')
        subprocess.run(['javac', '-proc:none', '--release', '17', '-encoding', 'UTF-8', '-d', tmp,
                        common / 'PrefsBridge.java', common / 'prefs/PrefType.java', *path.glob('*.java')], check=True)
        subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], check=True)
    print('不适用开关批量关闭、导入拦截、本地与远端异常、通知和只读进程验证通过。')


if __name__ == '__main__':
    main()
