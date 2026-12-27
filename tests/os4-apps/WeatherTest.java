// SPDX-License-Identifier: AGPL-3.0-or-later
package com.sevtinge.hyperceiler.libhook.rules.weather;

import android.content.ContentResolver;
import android.content.AttributionSource;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Bundle;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import java.lang.reflect.Method;

public final class WeatherTest {
    public static void main(String[] args) throws Exception {
        checkDisplayLevel();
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

    private static void checkDisplayLevel() {
        var endpoint = new WeatherNativeEndpointOS4((uid, pid) -> uid == 10123 && pid == 81);
        var source = new AttributionSource();
        var args = new Object[] { source, "settings", "GET_system", "deviceLevelList", null };
        var original = new Bundle();
        original.putString("value", "v:1,c:3,g:3");
        original.putString("other", "unchanged");
        var prefs = PrefsBridge.prefs;
        String key = "prefs_key_weather_device_level";
        prefs.put(key, "0");
        check(WeatherDisplayLevelOS4.forWeather(args, original, endpoint) == null);
        prefs.put("prefs_key_allow_hook", true);
        for (int i = 0; i <= 1; i++) {
            prefs.put(key, Integer.toString(i));
            Bundle copy = WeatherDisplayLevelOS4.forWeather(args, original, endpoint);
            check(copy != original && ("v:1,c:" + (i+1) + ",g:" + (i+1)).equals(copy.getString("value")));
            check("unchanged".equals(copy.getString("other")));
            check("v:1,c:3,g:3".equals(original.getString("value")));
        }
        for (Object option : new Object[] {"2", "3", "-1", "unknown", true}) {
            prefs.put(key, option);
            check(WeatherDisplayLevelOS4.forWeather(args, original, endpoint) == null);
        }
        prefs.put(key, "2");
        original.putString("value", "v:1,c:2,g:1");
        check("v:1,c:3,g:3".equals(WeatherDisplayLevelOS4.forWeather(args, original, endpoint).getString("value")));
        for (String raw : new String[] {null, "", "v:2,c:3,g:3", "v:1,c:2,g:1;v:2,c:1,g:2"}) {
            original.putString("value", raw);
            check(WeatherDisplayLevelOS4.forWeather(args, original, endpoint) == null);
        }
        original.putString("value", "v:1,c:1,g:1");
        for (int index = 0; index < 4; index++) {
            Object[] bad = args.clone();
            bad[index] = "unrelated";
            check(WeatherDisplayLevelOS4.forWeather(bad, original, endpoint) == null);
        }
        source.uid++;
        check(WeatherDisplayLevelOS4.forWeather(args, original, endpoint) == null);
        source.uid--;
        source.name = "other";
        check(WeatherDisplayLevelOS4.forWeather(args, original, endpoint) == null);
        source.name = "com.miui.weather2";
        check(WeatherDisplayLevelOS4.forWeather(args, original, new WeatherNativeEndpointOS4((uid,pid) -> false)) == null);
        PackageInfo.version = 180000250L;
        check(WeatherDisplayLevelOS4.forWeather(args, original, endpoint) == null);
        PackageInfo.version = 180001050L;
        PackageInfo.uid++;
        check(WeatherDisplayLevelOS4.forWeather(args, original, endpoint) == null);
        PackageInfo.uid--;
        prefs.put("prefs_key_framework_api_allow_hook", false);
        check(WeatherDisplayLevelOS4.forWeather(args, original, endpoint) == null);
        prefs.put("prefs_key_framework_api_allow_hook", true);
        endpoint.retire();
        check(WeatherDisplayLevelOS4.forWeather(args, original, endpoint) == null);
        System.out.println("PASS: weather-only grade, preserved source, caller, version, authorization and retirement");
    }

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }
}
