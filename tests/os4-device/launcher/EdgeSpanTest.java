// SPDX-License-Identifier: AGPL-3.0-or-later
package org.hyperceiler.tests.launcher;

public final class EdgeSpanTest {
    public static void main(String[] args) {
        int w = 320, h = 360;
        for (int percent : new int[]{60, 80, 100, 120, 140}) {
            int[] pixels = new int[w * h];
            int radius = percent;
            for (int y = h/2 - radius; y < h/2 + radius; ++y) {
                for (int x = w/2 - radius; x < w/2 + radius; ++x)
                    pixels[y * w + x] = Math.abs(x-w/2)<radius-16 && Math.abs(y-h/2)<radius-16
                        ? 0xffffffff : 0xff202010;
            }
            pixels[w * 140 + 5] = 0xffffffff;
            for (boolean vertical : new boolean[]{false, true}) {
                int[] result = EdgeSpan.measure(pixels, w, h, vertical);
                int center = (vertical ? h : w) / 2;
                if (Math.abs(result[0] + radius - center) > 1 || Math.abs(result[1] - result[0] - 2 * radius) > 2)
                    throw new AssertionError("Wrong edge estimate at " + percent);
            }
        }
        for (int n : new int[]{0, 31, 32, 640}) {
            int[] empty = EdgeSpan.measure(new int[n * n], n, n, false);
            if (empty[0] != -1 || empty[1] != -1) throw new AssertionError("Unexpected blank edge");
        }
        System.out.println("PASS horizontal and vertical edge spans, isolated noise, blank controls");
    }
}
