// SPDX-License-Identifier: AGPL-3.0-or-later
package org.hyperceiler.tests.launcher;

/** Estimate opposing straight edges inside one item. Never return pixel data. */
final class EdgeSpan {
    private EdgeSpan() {}

    // Look for long, coherent transitions starting at the outside. On a folder,
    // internal preview icons can have stronger edges than the background.
    // Clip each sample before summing to limit the influence of isolated pixels.
    static int[] measure(int[] pixels, int width, int height, boolean vertical) {
        return measure(pixels, width, height, vertical, 0, 0);
    }

    // The launcher's hotseat can expose overlapping touch targets. Split
    // each shared strip in half so a neighbour's edge cannot win the search.
    // Keep the reported positions relative to the original touch rectangle.
    static int[] measure(int[] pixels, int width, int height, boolean vertical,
                         int leftOverlap, int rightOverlap) {
        if (width < 32 || height < 32 || (long) width * height > pixels.length)
            return new int[] {-1, -1, 0, 0};
        int length = vertical ? height : width;
        int across = vertical ? width : height;
        int step = vertical ? width : 1;
        int stride = vertical ? 1 : width;
        int from = across * 30 / 100;
        int to = across * 60 / 100;
        int[] peak = {-1, -1, 0, 0};
        for (int half = 0; half < 2; ++half) {
            int limit = length * 2 / 5;
            int overlap = half == 0 ? leftOverlap : rightOverlap;
            int inset = vertical ? 0 : Math.max(0, Math.min(width, overlap)) / 2;
            for (int distance = 2 + inset; distance <= limit; ++distance) {
                int pos = half == 0 ? distance : length - distance;
                int sum = score(pixels, pos, step, stride, from, to);
                if (sum > peak[half + 2]) {
                    peak[half] = pos;
                    peak[half + 2] = sum;
                }
                if (sum >= 14 * (to - from)) limit = Math.min(limit, distance + 5);
            }
            peak[half + 2] /= to - from;
            if (peak[half + 2] < 8) peak[half] = -1;
        }
        return peak;
    }

    private static int score(int[] pixels, int pos, int step, int stride, int from, int to) {
        int sum = 0;
        for (int row = from; row < to; ++row) {
            int offset = row * stride + pos * step;
            int a = pixels[offset - 2 * step];
            int b = pixels[offset + step];
            int red = Math.abs(((a >> 16) & 255) - ((b >> 16) & 255));
            int green = Math.abs(((a >> 8) & 255) - ((b >> 8) & 255));
            int blue = Math.abs((a & 255) - (b & 255));
            sum += Math.min(64, Math.max(red, Math.max(green, blue)));
        }
        return sum;
    }
}
