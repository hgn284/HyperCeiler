# SPDX-License-Identifier: AGPL-3.0-or-later
import unittest
from copy import deepcopy

from verify_visibility import DIGITS, ICON, IMAGE, MARK, PERCENT, verify


def box(left, width, height=60):
    return {"misc:visibility": 0, "layout:left": left, "layout:width": width,
            "layout:height": height, "text:textSize": 30}


class VisibilityTest(unittest.TestCase):
    def setUp(self):
        self.base = {ICON: box(0, 56), IMAGE: box(0, 56, 42), PERCENT: box(56, 64),
                     DIGITS: box(0, 48), MARK: box(48, 16)}
        gone = {**box(0, 0, 0), "misc:visibility": 8}
        self.icon = {**self.base, ICON: gone, PERCENT: box(0, 64)}
        self.percent = {**self.base, PERCENT: gone}
        self.mark = {**self.base, MARK: gone, PERCENT: box(56, 48)}

    def test_parent_owns_space(self):
        for target, width in (("icon", 56), ("percent", 64), ("mark", 16)):
            with self.subTest(target=target):
                self.assertEqual(verify(target, self.base, getattr(self, target), self.base), width)

    def test_gone_parent_needs_no_child_measurements(self):
        enabled = {ICON: self.base[ICON], IMAGE: self.base[IMAGE], PERCENT: self.percent[PERCENT]}
        self.assertEqual(verify("percent", self.base, enabled, self.base), 64)

    def test_no_false_positive(self):
        for target, key, metric, value in (
            ("percent", PERCENT, "misc:visibility", 4),
            ("percent", PERCENT, "layout:width", 64),
            ("percent", ICON, "layout:width", 0),
            ("icon", PERCENT, "layout:left", 56),
            ("icon", DIGITS, "text:textSize", 0),
            ("icon", MARK, "text:textSize", float("nan")),
            ("mark", MARK, "misc:visibility", 0),
            ("mark", PERCENT, "layout:width", 64),
            ("mark", DIGITS, "layout:width", True),
        ):
            with self.subTest(target=target, key=key, metric=metric):
                enabled = deepcopy(getattr(self, target))
                enabled[key][metric] = value
                with self.assertRaises(ValueError):
                    verify(target, self.base, enabled, self.base)

    def test_incomplete_or_different_baseline(self):
        for changed in ({}, {**self.base, PERCENT: box(5, 64)},
                        {**self.base, MARK: box(48, 10)}):
            with self.assertRaises(ValueError):
                verify("percent", self.base, self.percent, changed)


if __name__ == "__main__":
    unittest.main()
