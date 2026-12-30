# SPDX-License-Identifier: AGPL-3.0-or-later
"""核对外显样式下单独隐藏图标、百分比或百分号后的布局及恢复情况。"""
import argparse
import json
from math import isfinite
from pathlib import Path

ICON = "battery_icon_container"
IMAGE = "battery_image"
PERCENT = "battery_percentage_container"
DIGITS = "battery_percentage_view"
MARK = "battery_percentage_mark_view"
TARGETS = {"icon": ICON, "percent": PERCENT, "mark": MARK}
PRESERVED = {ICON: (DIGITS, MARK), PERCENT: (ICON, IMAGE), MARK: (ICON, IMAGE, DIGITS)}
VISIBLE, GONE = 0, 8


def _box(sample, name, hidden=False):
    try:
        view = sample[name]
        values = [view[key] for key in ("misc:visibility", "layout:left", "layout:width",
                                        "layout:height")]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"{name} 缺少布局数据") from exc
    if any(type(v) is not int for v in values):
        raise ValueError(f"{name} 的布局数据必须为整数")
    flag, _, width, height = values
    if hidden:
        if flag != GONE or width or height:
            raise ValueError(f"{name} 仍可见或保留了测量尺寸")
    elif flag != VISIBLE or width <= 0 or height <= 0:
        raise ValueError(f"{name} 应显示且具有实际尺寸")
    if not hidden and name in (DIGITS, MARK):
        size = view.get("text:textSize")
        if type(size) not in (int, float) or not isfinite(size) or size <= 0:
            raise ValueError(f"{name} 未取得有效字号")
        values.append(size)
    return tuple(values)


def verify(target, before, enabled, restored):
    """仅比较同电量、默认排列、图标在左的三份独立样本。"""
    if target not in TARGETS:
        raise ValueError("无法识别测试项")
    name = TARGETS[target]
    base = {}
    for key in (ICON, IMAGE, PERCENT, DIGITS, MARK):
        base[key] = _box(before, key)
        if _box(restored, key) != base[key]:
            raise ValueError(f"{key} 还原后与初始布局不同")
    if base[ICON][1] + base[ICON][2] > base[PERCENT][1]:
        raise ValueError("需要图标在左、数字外显且两组无重叠的初始样本")

    # 被隐藏的父容器内，子控件可能保留旧的测量值和可见标志。
    _box(enabled, name, hidden=True)
    if name == ICON:
        box = _box(enabled, PERCENT)
        if box[1] != base[ICON][1] or box[2:] != base[PERCENT][2:]:
            raise ValueError("图标收起后百分比没有补位或尺寸发生变化")
    if name == MARK:
        box = _box(enabled, PERCENT)
        if (box[1] != base[PERCENT][1] or box[3] != base[PERCENT][3]
                or base[PERCENT][2] - box[2] != base[MARK][2]):
            raise ValueError("百分比容器未恰好收回百分号占位")
    for key in PRESERVED[name]:
        if _box(enabled, key) != base[key]:
            raise ValueError(f"独立隐藏时影响了 {key}")
    return base[name][2]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=TARGETS)
    parser.add_argument("files", type=Path, nargs=3, help="依次提供关闭、开启、还原时的测量文件")
    args = parser.parse_args()
    try:
        width = verify(args.target, *(json.loads(f.read_text("utf-8-sig")) for f in args.files))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"外显布局核对通过，目标宽度 {width} → 0 → {width} 像素")
