"""Compare actual launcher XML with the production search visibility function on a JVM."""
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree

CORE = Path(__file__).resolve().parents[2] / "library/core/src/main"
SOURCE = CORE / "java/com/sevtinge/hyperceiler/hooker/home/HomeOS4EntryVisibility.java"
KEY = "{http://schemas.android.com/apk/res/android}key"
VISIBLE = "{http://schemas.android.com/apk/res-auto}isPreferenceVisible"

# OS4 substitutes these controls or removes their containing category.
REMOVED = {
    "home_layout": ["layout_searchbar_title", "layout_searchbar_width_enable",
                    "layout_searchbar_width", "layout_searchbar_margin_bottom_enable",
                    "layout_searchbar_margin_bottom"],
    "home_dock": ["dock_bg_custom"],
}
# 只读说明要能进入索引，查询结果再根据当前能力过滤。
READ_ONLY = {
    "home_dock": ["dock_bg_all_app", "dock_hide_dock", "dock_slide_up_only_show_dock"],
    "home_drawer": ["drawer_blur"],
    "home_recent": ["recent_unlock_pin"],
}
OS4_ONLY = {
    "home_layout": ["layout_hotseats_margin_horizontal_enable", "layout_hotseats_margin_horizontal"],
    "home_dock": [],
    "home_drawer": ["drawer_hide_search"],
    "home_recent": ["recent_hide_text", "recent_card_haptic", "recent_card_close_haptic",
                    "recent_card_haptic_strength", "home_recent_haptic_effects"],
    "home_title_new": ["title_title_color_enable"],
}
COMMON = {
    "home_layout": ["layout_workspace_padding_horizontal_enable", "layout_workspace_padding_horizontal"],
    "home_dock": ["dock_bg_custom_enable", "dock_bg_margin_horizontal", "dock_bg_color"],
}

with tempfile.TemporaryDirectory() as temp:
    scratch = Path(temp)
    xml_ids, tests = [], []
    for index, xml in enumerate(OS4_ONLY, 1):
        xml_ids.append(f"public static final int {xml} = {index};")
        root = ElementTree.parse(CORE / "res/xml" / (xml + ".xml"))
        for group in (REMOVED, OS4_ONLY, COMMON, READ_ONLY):
            for suffix in group.get(xml, []):
                key = suffix if suffix.startswith("home_") else "prefs_key_home_" + suffix
                matches = [node for node in root.iter() if node.get(KEY) == key]
                assert len(matches) == 1, (xml, key)
                hidden = matches[0].get(VISIBLE) == "false"
                for os4 in (False, True):
                    expected = (group is REMOVED if os4 else group is OS4_ONLY) or hidden
                    if group is READ_ONLY and os4:
                        expected = False
                        tests.append(f'if (HomeOS4EntryVisibility.readOnlyPage("{key}") != R.xml.{xml}) throw new AssertionError("{key}");')
                    tests.append(f'check(R.xml.{xml}, "{key}", {str(hidden).lower()}, '
                                 f'{str(os4).lower()}, {str(expected).lower()});')
    res = scratch / "R.java"
    res.write_text("package com.sevtinge.hyperceiler.core; public class R { public static class xml {"
                   + "\n".join(xml_ids) + "}}", encoding="utf-8")
    probe = scratch / "Routes.java"
    probe.write_text("""
import com.sevtinge.hyperceiler.core.R;
import com.sevtinge.hyperceiler.hooker.home.HomeOS4EntryVisibility;
public class Routes {
    static void check(int xml, String key, boolean hidden, boolean os4, boolean expected) {
        if (HomeOS4EntryVisibility.isHidden(xml, key, hidden, os4) != expected)
            throw new AssertionError(key + " OS4=" + os4);
    }
    public static void main(String[] args) {
        check(R.xml.home_layout, null, true, true, true);
        check(R.xml.home_layout, "prefs_key_home_drawer_blur", false, true, false);
        check(R.xml.home_dock, "prefs_key_home_dock_bg_custom_enable", true, true, true);
""" + "\n".join(tests) + "}}", encoding="utf-8")
    subprocess.run(["javac", "-encoding", "UTF-8", "-d", scratch, res, SOURCE, probe], check=True)
    subprocess.run(["java", "-cp", scratch, "Routes"], check=True)
    print(f"PASS {len(tests)} XML search routes, 3 isolation checks")
