# SPDX-License-Identifier: AGPL-3.0-or-later
"""检查从子设置打开诊断页时，概览文字在两种配色下均不依赖日志页主题。"""
from pathlib import Path
from xml.etree import ElementTree

res = Path(__file__).resolve().parents[2] / "app/src/main/res"
android = "{http://schemas.android.com/apk/res/android}"
layout = ElementTree.parse(res / "layout/preference_diagnostics_overview.xml")
styles = ElementTree.parse(res / "values/styles_diagnostics.xml")
style_colors = {
    "@style/" + style.attrib["name"]: style.findtext("item[@name='android:textColor']")
    for style in styles.findall("style")
}

for directory, mode in (("values", "light"), ("values-night", "dark")):
    palette = ElementTree.parse(res / directory / "colors_diagnostics.xml")
    colors = {"@color/" + item.attrib["name"]: item.text for item in palette.findall("color")}
    seen = set()
    for view in layout.iter("TextView"):
        view_id = view.get(android + "id")
        ref = view.get(android + "textColor") or style_colors.get(view.get("style"))
        assert ref in colors, (directory, view_id, ref)
        # 标题、说明及各组标签须保持原有明暗配色，状态数值沿用各自的强调色。
        if view_id == "@android:id/title":
            role = "title"
        elif view_id in (None, "@android:id/summary"):
            role = "summary"
        else:
            continue
        assert colors[ref] == f"@color/item_view_{role}_color_{mode}", (directory, view_id, ref)
        seen.add(role)
    assert seen == {"title", "summary"}

print("诊断概览文字的浅色和深色资源均可独立解析")
