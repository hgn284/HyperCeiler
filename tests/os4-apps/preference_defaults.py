# SPDX-License-Identifier: AGPL-3.0-or-later
"""Keep labels, initial values and saved choices consistent for Fan sliders."""
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2] / "library/core/src/main/res/xml"
ANDROID = "{http://schemas.android.com/apk/res/android}"
APP = "{http://schemas.android.com/apk/res-auto}"


def check(page):
    seen = set()
    for node in page.iter():
        if node.tag not in ("SeekBarPreferenceCompat", "com.sevtinge.hyperceiler.prefs.SeekBarPreferenceNoTitle"):
            continue
        key = node.get(ANDROID + "key")
        raw = node.get(ANDROID + "defaultValue")
        if raw is None or node.get(APP + "defaultValueTitle") != "@string/array_default":
            continue
        # AndroidX reads the initial value. Fan decides where to show the default label
        # from its own attribute, falling back to zero clamped to the slider bounds.
        low, high = int(node.get(APP + "minValue", "0")), int(node.get(APP + "maxValue", "10"))
        label = min(high, max(low, int(node.get(APP + "defaultValue", "0"))))
        assert label == int(raw), (key, label, raw)
        seen.add(key)
    return seen


if __name__ == "__main__":
    for layout, key in (
        ("gallery", "gallery_enable_un_privacy_watermark_value"),
        ("barrage", "barrage_custom_barrage_length"),
        ("home_layout", "home_layout_workspace_padding_top"),
        ("home_title_new", "home_layout_widget_scale"),
    ):
        assert "prefs_key_" + key in check(ElementTree.parse(ROOT / (layout + ".xml")))

    # 小部件与文件夹不共用重启说明。四代控件仅在专用页面开启，保留原有缩放值与依赖。
    home = ElementTree.parse(ROOT / "home_title_new.xml")
    assert home.getroot().get(APP + "quick_restart") == "com.miui.home"
    items = {item.get(ANDROID + "key"): item for item in home.iter()}
    widget = "prefs_key_home_layout_widget_scale"
    toggle = items[widget + "_enable"]
    assert toggle.get(APP + "isPreferenceVisible") == "false"
    assert toggle.get(ANDROID + "summary") == "@string/home_layout_widget_scale_desc"
    assert items[widget].get(ANDROID + "dependency") == widget + "_enable"
    for folder in ("small_folder", "big_folder"):
        control = items[f"prefs_key_home_layout_{folder}_scale_enable"]
        assert control.get(ANDROID + "summary") == "@string/home_layout_independent_scale_desc"
    strings = ElementTree.parse(ROOT.parent / "values-zh-rCN/strings_app.xml")
    summary = strings.findtext("string[@name='home_layout_widget_scale_desc']")
    assert "重启桌面" in summary and "100%" in summary
    print("PASS Fan slider labels match the initial values")
