// SPDX-License-Identifier: AGPL-3.0-or-later
package com.sevtinge.hyperceiler.libhook.rules.weather;

import android.content.ContentResolver;
import android.net.Uri;
import java.lang.reflect.Method;

public final class WeatherTest {
    public static void main(String[] args) throws Exception {
        WeatherNativeEndpointOS4 endpoint = new WeatherNativeEndpointOS4();
        Method register = WeatherNativeEndpointOS4.class.getDeclaredMethod(
            "registerPrefObserver", WeatherNativeEndpointOS4.class);
        register.setAccessible(true);
        check(register.invoke(null, endpoint) != null);
        check(endpoint.refreshFromProvider(81));
        check(endpoint.readSnapshot(81).deviceLevel() == 2);
        check(endpoint.readSnapshot(82).available() == 0);

        String prefix = "content://com.sevtinge.hyperceiler.provider.sharedprefs/pref/string/";
        ContentResolver.observer.onChange(false, Uri.parse(prefix + "prefs_key_home_layout"));
        check(endpoint.readSnapshot(81).deviceLevel() == 2);

        // Simulate a pref change after obtaining the cursor but before publication.
        ContentResolver.duringQuery = () -> {
            ContentResolver.level = 1;
            ContentResolver.observer.onChange(false, Uri.parse(prefix + "prefs_key_weather_device_level"));
        };
        check(!endpoint.refreshFromProvider(81));
        check(endpoint.readSnapshot(81).available() == 0);
        ContentResolver.duringQuery = null;
        check(endpoint.refreshFromProvider(81));
        check(endpoint.readSnapshot(81).deviceLevel() == 1);

        ContentResolver.observer.onChange(false, Uri.parse(prefix + "prefs_key_allow_hook"));
        check(endpoint.readSnapshot(81).flags() == 0);
        ContentResolver.allow = false;
        check(endpoint.refreshFromProvider(81));
        check(endpoint.readSnapshot(81).available() == 1);
        check(endpoint.readSnapshot(81).flags() == 0);
        ContentResolver.observer.onChange(false, null);
        check(endpoint.readSnapshot(81).available() == 0);
        endpoint.retire();
        check(!endpoint.refreshFromProvider(81));
        System.out.println("PASS: weather observer, interleaved provider read, invalidation, recovery and retirement");
    }

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }
}
