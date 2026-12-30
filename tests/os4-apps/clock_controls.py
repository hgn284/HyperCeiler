# SPDX-License-Identifier: AGPL-3.0-or-later
"""用手机、平板与宽度偏好桩验证时钟设置联动。"""
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

lib = Path(__file__).resolve().parents[2] / "library"
core = lib / "core/src/main"
pages = core / "java/com/sevtinge/hyperceiler/hooker/systemui/statusbar"
clock = lib / "libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules/systemui/statusbar/clock"
layout = ET.parse(core / "res/xml/system_ui_status_bar_new_clock_indicator_1.xml")
android = "{http://schemas.android.com/apk/res/android}"
app = "{http://schemas.android.com/apk/res-auto}"
width = next(n for n in layout.iter() if n.get(android + "key", "").endswith("_fixedcontent_width_1"))
assert width.get(app + "minValue") == width.get(app + "defaultValue") == "30"
assert "avoidIsland && fixedWidth <= 30" in (clock / "StatusBarClockNew.kt").read_text("utf8")

stubs = """
import java.util.HashMap;

class R {
    static class xml {
        static final int system_ui_status_bar_new_clock_indicator = 1;
        static final int system_ui_status_bar_new_clock_indicator_1 = 2;
        static final int system_ui_status_bar_new_clock_indicator_4 = 4;
    }
}
class Preference {
    interface Listener { boolean change(Preference p, Object value); }
    Listener listener;
    boolean visible = true, enabled = true;
    void setOnPreferenceChangeListener(Listener l) { listener = l; }
    void setVisible(boolean v) { visible = v; }
    void setEnabled(boolean e) { enabled = e; }
    void propose(Object v) { if (listener != null && !listener.change(this, v)) throw new AssertionError(); }
}
class SwitchPreference extends Preference {
    boolean checked;
    boolean isChecked() { return checked; }
}
class XmlPreference extends Preference {
    String title = "布局", dependency = "日期时钟";
    int getInflatedXml() { return R.xml.system_ui_status_bar_new_clock_indicator_4; }
    void setDependency(String key) { dependency = key; }
    String getTitle() { return title; }
    void setTitle(String value) { title = value; }
}
class PreferenceCategory extends Preference {
    final XmlPreference link = new XmlPreference();
    int getPreferenceCount() { return 1; }
    Preference getPreference(int i) { assert i == 0; return link; }
}
class Os4FeatureStatus {
    static boolean unavailable;
    static boolean isUnavailable(String key) {
        assert key.equals("prefs_key_system_ui_statusbar_clock_pad_hide");
        return unavailable;
    }
    static String label(String key, String title) {
        assert isUnavailable(key);
        return title + "（OS4不适用）";
    }
}
class SeekBarPreferenceCompat extends Preference {
    int width;
    int getCurrentValue() { return width; }
    int getMinValue() { return 30; }
}
abstract class DashboardFragment {
    boolean tablet, islands;
    HashMap<String, Preference> prefs = new HashMap<>();
    boolean isPad() { return tablet; }
    boolean isMoreHyperOSVersion(float level) { return islands && level == 3f; }
    void setPreVisible(Preference p, boolean v) { p.setVisible(v); }
    @SuppressWarnings("unchecked")
    <T extends Preference> T findPreference(String key) { return (T) prefs.get(key); }
    abstract int getPreferenceScreenResId();
    abstract void initPrefs();
}
"""
checks = """
class Check {
    static final String PREFIX = "prefs_key_system_ui_statusbar_clock_";
    public static void main(String[] args) {
        for (boolean tablet : new boolean[]{false, true}) {
            for (boolean checked : new boolean[]{false, true}) {
                var page = new NewClockIndicatorSettings();
                var pad = new PreferenceCategory();
                var master = new SwitchPreference();
                page.tablet = tablet;
                page.prefs.put(PREFIX + "pad_show", pad);
                page.prefs.put(PREFIX + "all_status_enable", master);
                master.checked = checked;
                page.initPrefs();
                assert pad.visible == (tablet && checked);
                for (boolean next : new boolean[]{false, true, false}) {
                    master.propose(next);
                    master.checked = next;
                    assert pad.visible == (tablet && next);
                }
            }
        }
        // 手机只读入口仍能进入布局页。平板沿用总开关，不套用手机的限制。
        for (boolean tablet : new boolean[]{false, true}) {
            Os4FeatureStatus.unavailable = !tablet;
            var page = new NewClockIndicatorSettings();
            var pad = new PreferenceCategory();
            var master = new SwitchPreference();
            page.tablet = tablet;
            page.prefs.put(PREFIX + "pad_show", pad);
            page.prefs.put(PREFIX + "all_status_enable", master);
            page.initPrefs();
            assert pad.visible == !tablet;
            assert (pad.link.dependency == null) == !tablet;
            assert pad.link.title.equals(tablet ? "布局" : "布局（OS4不适用）");
            master.propose(true);
            assert pad.visible && pad.link.enabled;
            master.propose(false);
            assert pad.visible == !tablet;
        }

        for (boolean supported : new boolean[]{false, true}) {
            for (boolean checked : new boolean[]{false, true}) {
                // 覆盖滑杆的全部整数档位及低于当前下限的旧值。
                for (int size = 29; size <= 120; size++) {
                    checkWidth(supported, checked, size);
                }
            }
        }
        var missing = new NewClockIndicatorLayoutSettings();
        missing.islands = true;
        missing.initPrefs();
        var avoid = new SwitchPreference();
        missing.prefs.put(PREFIX + "avoid_island", avoid);
        missing.initPrefs();
        assert avoid.enabled && !avoid.checked;
        System.out.println("手机、平板、缺失控件、全部宽度档位及避让开关原值保留测试通过");
    }

    static void checkWidth(boolean supported, boolean checked, int size) {
        var page = new NewClockIndicatorLayoutSettings();
        var avoid = new SwitchPreference();
        var width = new SeekBarPreferenceCompat();
        page.islands = supported;
        page.prefs.put(PREFIX + "avoid_island", avoid);
        page.prefs.put(PREFIX + "fixedcontent_width_1", width);
        width.width = size;
        avoid.checked = checked;
        page.initPrefs();
        assert avoid.visible == supported && avoid.checked == checked;
        if (!supported) {
            assert width.listener == null;
            return;
        }
        assert avoid.enabled == (size <= 30);
        // 只有整数档位可改变联动状态，调节宽度时不得修改开关的存储值。
        width.propose(null);
        width.propose("30");
        assert avoid.enabled == (size <= 30) && avoid.checked == checked;
        for (int next : new int[]{31, 120, 30, 29, 56, 30}) {
            width.propose(next);
            width.width = next;
            assert avoid.enabled == (next <= 30) && avoid.checked == checked;
        }
    }
}
"""

with tempfile.TemporaryDirectory() as temp:
    path = Path(temp) / "Check.java"
    sources = []
    for name in ["NewClockIndicatorSettings", "NewClockIndicatorLayoutSettings"]:
        fragment = (pages / (name + ".java")).read_text("utf8")
        sources.append(fragment[fragment.index("public class "):].replace("public class ", "class ", 1))
    path.write_text(stubs + "\n".join(sources) + checks, encoding="utf8")
    subprocess.run(["javac", "-encoding", "UTF-8", "Check.java"], check=True, cwd=temp)
    subprocess.run(["java", "-ea", "Check"], check=True, cwd=temp)
