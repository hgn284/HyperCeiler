// SPDX-License-Identifier: AGPL-3.0-or-later
// JVM-only registration test with synthetic settings and the repo's OS4 API stubs.
package com.sevtinge.hyperceiler.libhook.rules.weather;

import android.content.AttributionSource;
import android.os.Bundle;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;

public class WeatherBridgeTest {
    static final String LEVEL = "prefs_key_weather_device_level";
    static final String ALLOW = "prefs_key_allow_hook";
    static final String HWS = "android.view.IWindowManager$Stub.onTransact";
    static final String HINT = "android.content.ContentProvider$Transport.call";
    static final String ORIGINAL = "v:1,c:3,g:3";
    static final String LOW = "v:1,c:1,g:1";

    static void register() {
        var bridge = new WeatherNativeBridgeOS4(new WeatherNativeEndpointOS4(
            (uid,pid) -> uid == 10123 && pid == 81));
        bridge.init();
        assert BaseHook.slots.containsKey(HWS);
    }

    static boolean probe(String stage, String name, String key, String expected) {
        var source = new AttributionSource();
        source.name = name;
        var args = new Object[]{source,"settings","GET_system",key,null};
        var original = new Bundle();
        original.putString("value", ORIGINAL);
        var call = new HookParam(args,original);
        var hook = BaseHook.slots.get(HINT);
        if (hook != null) hook.after(call);
        var result = (Bundle)call.getResult();
        assert ORIGINAL.equals(original.getString("value"));
        assert expected == null || expected.equals(result.getString("value"));
        System.out.printf("%s HWS_registered=%b hint_registered=%b copied=%b%n",
            stage,BaseHook.slots.containsKey(HWS),hook!=null,original!=result);
        return LOW.equals(result.getString("value"));
    }

    public static void main(String[] args) {
        var endpoint = new WeatherNativeEndpointOS4();
        var count = android.util.Log.count;
        for (int i=0; i<100; i++) endpoint.trace("display hint applied");
        assert count.get()==16;
        endpoint.trace("pending");
        endpoint.trace("published");
        endpoint.trace("available");
        assert count.get()==19;
        java.util.stream.IntStream.range(0,256).parallel().forEach(i -> {
            endpoint.trace("pending");
            endpoint.trace("published");
            endpoint.trace("available");
            endpoint.trace("route registered");
            endpoint.trace("refresh failed");
        });
        assert count.get()==80;
        System.out.println("PASS separate display and weather response diagnostics within 80 messages");

        final String name = "com.miui.weather2", key = "deviceLevelList";
        var prefs = PrefsBridge.prefs;
        prefs.put(ALLOW,true);
        prefs.put(LEVEL,"3");
        register();
        probe("initial_default",name,key,ORIGINAL);
        var remote = PrefsBridge.remote;
        remote.changed("unrelated");
        assert android.os.Handler.count()==0;
        prefs.put(LEVEL,"0");
        remote.changed(LEVEL);
        remote.changed(LEVEL);
        assert !BaseHook.slots.containsKey(HINT) && android.os.Handler.count()<=1;
        android.os.Handler.drain();
        boolean enabled = probe("first_low_after_default",name,key,null);
        BaseHook.clear();
        assert remote.callbacks.isEmpty();
        register();
        probe("fresh_bridge_low",name,key,LOW);
        probe("wrong_source","unrelated",key,ORIGINAL);
        probe("wrong_key",name,"unrelated",ORIGINAL);
        prefs.put(ALLOW,false);
        probe("permission_off",name,key,ORIGINAL);
        prefs.put(ALLOW,true);
        prefs.put(LEVEL,"3");
        probe("default_again",name,key,ORIGINAL);
        prefs.put(LEVEL,"0");
        remote.changed(LEVEL);
        android.os.Handler.drain();
        probe("second_low",name,key,LOW);
        BaseHook.clear();
        assert remote.callbacks.isEmpty();
        prefs.put(LEVEL,"3");
        register();
        prefs.put(LEVEL,"0");
        remote.changed(LEVEL);
        BaseHook.clear();
        android.os.Handler.drain();
        assert BaseHook.slots.isEmpty() && remote.callbacks.isEmpty();
        remote.fail=true;
        prefs.put(LEVEL,"3");
        register();
        prefs.put(LEVEL,"0");
        remote.changed(LEVEL);
        android.os.Handler.drain();
        probe("listener_unavailable_initial_default",name,key,ORIGINAL);
        BaseHook.clear();
        register();
        probe("listener_unavailable_start_low",name,key,LOW);
        BaseHook.clear();
        assert remote.callbacks.isEmpty();
        remote.fail=false;
        PrefsBridge.current=null;
        register();
        probe("missing_handle",name,key,ORIGINAL);
        BaseHook.clear();
        PrefsBridge.current=remote;
        if (enabled) checkLifecycle(name,key);
        System.out.println("synthetic_checks=PASS no_stale_install=true no_duplicate=true");
        System.out.println("first_low_without_framework_reload=" + enabled);
        if (!enabled)
            throw new AssertionError("first low selection missing after initial default");
    }

    static void checkLifecycle(String name,String key) {
        var prefs=PrefsBridge.prefs;
        var remote=PrefsBridge.remote;
        prefs.put(LEVEL,"3");
        register();
        assert remote.callbacks.size()==1;
        var stale=remote.callbacks.get(0);
        prefs.put(LEVEL,"0");
        remote.changed(LEVEL);
        prefs.put(LEVEL,"3");
        remote.changed(LEVEL);
        assert android.os.Handler.count()==1;
        android.os.Handler.drain();
        assert !BaseHook.slots.containsKey(HINT);
        prefs.put(LEVEL,"0");
        probe("no_notification",name,key,ORIGINAL);
        PrefsBridge.failRead=true;
        remote.changed(LEVEL);
        android.os.Handler.drain();
        assert !BaseHook.slots.containsKey(HINT);
        PrefsBridge.failRead=false;
        prefs.put(ALLOW,false);
        remote.changed(null);
        android.os.Handler.drain();
        assert !BaseHook.slots.containsKey(HINT);
        prefs.put(ALLOW,true);
        remote.changed(ALLOW);
        android.os.Handler.drain();
        probe("notification_retry",name,key,LOW);
        PrefsBridge.failRead=true;
        probe("failed_read",name,key,ORIGINAL);
        PrefsBridge.failRead=false;
        PrefsBridge.current=null;
        probe("lost_handle",name,key,ORIGINAL);
        PrefsBridge.current=new android.content.SharedPreferences();
        probe("replaced_handle",name,key,ORIGINAL);
        BaseHook.clear();
        assert remote.callbacks.isEmpty();
        stale.onSharedPreferenceChanged(remote,LEVEL);
        assert android.os.Handler.count()==0 && BaseHook.slots.isEmpty();
        PrefsBridge.current=remote;
        prefs.put(LEVEL,"3");
        register();
        stale=remote.callbacks.get(0);
        prefs.put(LEVEL,"0");
        remote.changed(LEVEL);
        assert android.os.Handler.count()==1;
        BaseHook.clear();
        stale.onSharedPreferenceChanged(remote,LEVEL);
        assert android.os.Handler.count()==0 && remote.callbacks.isEmpty();
    }
}
