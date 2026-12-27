/* SPDX-License-Identifier: AGPL-3.0-or-later */
package com.sevtinge.hyperceiler.libhook.rules.home.dock;

import android.net.Uri;
import com.sevtinge.hyperceiler.libhook.provider.HomeLayoutPrefsSnapshot;
import java.util.Arrays;
import java.util.Map;

public final class MediumFolderRefreshTest {
    private static final String BASE = "content://com.sevtinge.hyperceiler.provider.sharedprefs/pref/";
    private static final String H = "home_layout_medium_folder_horizontal_scale";
    private static final String V = "home_layout_medium_folder_vertical_scale";

    private static boolean matches(String suffix) throws Exception {
        var method = HomeLayoutNativeEndpointOS4.class.getDeclaredMethod("isLayoutChange", Uri.class);
        method.setAccessible(true);
        return (boolean) method.invoke(null, Uri.parse(BASE + suffix));
    }

    private static void checkScale(Map<String, ?> prefs, int... expected) {
        try (var cursor = HomeLayoutPrefsSnapshot.cursorValues(prefs)) {
            var snapshot = HomeLayoutNativeEndpointOS4.readLocalSnapshot(null, cursor);
            if (snapshot == null || !Arrays.equals(snapshot.layout().objectScales(), expected))
                throw new AssertionError("Unexpected folder scales after provider round trip");
        }
    }

    public static void main(String[] args) throws Exception {
        for (String key : new String[]{H, V}) {
            for (String prefix : new String[]{"", "prefs_key_"}) {
                if (!matches("integer/" + prefix + key)
                    || !matches("boolean/" + prefix + key + "_enable"))
                    throw new AssertionError("Missed change to " + prefix + key);
            }
            if (matches("integer/prefs_key_" + key + "_other"))
                throw new AssertionError("Invalidated on unrelated key");
        }
        if (!matches("boolean/prefs_key_home_layout_icon_scale_enable"))
            throw new AssertionError("Legacy invalidation lost");
        checkScale(Map.of("prefs_key_" + H + "_enable", true, "prefs_key_" + H, 125,
            "prefs_key_" + V + "_enable", true, "prefs_key_" + V, 85),
            0,100,0,100,0,100,1,125,1,85);
        checkScale(Map.of("prefs_key_" + H, 125, "prefs_key_" + V + "_enable", true),
            0,100,0,100,0,100,0,125,1,100);
        checkScale(Map.of(), 0,100,0,100,0,100,0,100,0,100);
        System.out.println("PASS 8 observer routes, 2 exclusions, legacy key, 3 provider snapshots");
    }
}
