// SPDX-License-Identifier: AGPL-3.0-or-later
package org.hyperceiler.tests.voice;

import android.app.Instrumentation;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;
import dalvik.system.PathClassLoader;
import java.io.FileInputStream;
import java.lang.reflect.*;
import java.security.MessageDigest;
import java.util.*;

/** Android runtime check with both APKs, running as the unprivileged test UID.
 * Never starts either service or WeChat. Only the foreground package is simulated.
 */
public final class VoiceCheck extends Instrumentation {
    private static final String ASSISTANT = "com.miui.voiceassist";
    private static final String SERVICE = "com.xiaomi.voiceassist.ScreenTranslationService";
    private static final String LEGACY_SHA256 = "64a1c6bd9bfd71c941168a598bac48e4fa6ccacc61d5d76e76c3382fb2d36f82";
    private static final String CURRENT_SHA256 = "68e9a98a30d9926d3f289d02f43762732c9d2f1ccf3f9319e53b2c28a810aff1";
    private static final String APP = "com.sevtinge.hyperceiler";
    private static final String WECHAT = "com.tencent.mm";
    private String expected;
    private long versionCode;
    private String versionName;
    private String phase = "start";

    @Override public void onCreate(Bundle options) {
        super.onCreate(options);
        expected = options == null ? null : options.getString("hcSha256");
        start();
    }

    static void check(boolean ok) { if (!ok) throw new AssertionError(); }

    private ClassLoader verified(String name, String hash) throws Exception {
        PackageManager pm = getContext().getPackageManager();
        PackageInfo pkg = pm.getPackageInfo(name, 0);
        if (ASSISTANT.equals(name)) {
            versionCode = pkg.getLongVersionCode();
            versionName = pkg.versionName;
            if (versionCode == 508002100L && "8.2.100.12415".equals(versionName)) {
                hash = LEGACY_SHA256;
            } else if (versionCode == 508004031L && "8.4.31.1515".equals(versionName)) {
                hash = CURRENT_SHA256;
            } else {
                throw new AssertionError("小爱版本未核实");
            }
        }
        check(hash != null && hash.length() == 64);
        String path = pkg.applicationInfo.sourceDir;
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        byte[] buf = new byte[65536];
        try (FileInputStream file = new FileInputStream(path)) {
            for (int n; (n = file.read(buf)) != -1; ) sha.update(buf, 0, n);
        }
        check(java.util.HexFormat.of().formatHex(sha.digest()).equalsIgnoreCase(hash));
        return new PathClassLoader(path, getClass().getClassLoader());
    }

    private void probe() throws Exception {
        phase = "核对小爱安装包";
        ClassLoader xiaoai = verified(ASSISTANT, null);
        phase = "核对模块安装包";
        ClassLoader hc = verified(APP, expected);
        phase = "核对实际组件与模块中的版本声明";
        Class<?> service = xiaoai.loadClass(SERVICE);
        Class<?> bottom = xiaoai.loadClass(SERVICE + "$d");
        Class<?> side = xiaoai.loadClass(SERVICE + "$j");
        Class<?> api = hc.loadClass(APP + ".libhook.rules.voiceassist.WeChatTranslationApi");
        Method accepts = api.getMethod("accepts", long.class, String.class);
        Method verify = api.getMethod("verify", Class.class, Class.class, Class.class, Class.class);
        Field field = null;
        for (Object entry : api.getEnumConstants()) {
            if (!Boolean.TRUE.equals(accepts.invoke(entry, versionCode, versionName))) continue;
            check(field == null);
            String language = (String) api.getMethod("getLanguage").invoke(entry);
            field = (Field) verify.invoke(entry, service, bottom, side, xiaoai.loadClass(language));
            check(field != null && field.getDeclaringClass() == service);
        }
        check(field != null && (versionCode == 508002100L ? "O1" : "V").equals(field.getName()));
        Method start = service.getDeclaredMethod("onStartCommand", android.content.Intent.class, int.class, int.class);
        check(start.getReturnType() == int.class && !Modifier.isStatic(start.getModifiers()));
        Set<?> stock = (Set<?>) field.get(null);
        check(stock.equals(Collections.singleton(WECHAT)) &&
                stock.getClass() == Collections.singleton(WECHAT).getClass());
        phase = "模拟微信前台并校验原有策略";
        Class<?> type = hc.loadClass(APP + ".libhook.rules.voiceassist.WeChatTranslationPolicy");
        Object policy = type.getDeclaredConstructor().newInstance();
        Class<?> fn = hc.loadClass("kotlin.jvm.functions.Function0");
        Method check = type.getMethod("check", Set.class, fn);
        Method action = type.getMethod("duringAction", boolean.class, fn);
        // 只模拟应用名称判断，不启动小爱服务或微信，也不处理屏幕内容。
        Object gateForWx = Proxy.newProxyInstance(hc, new Class<?>[]{fn}, (p,m,a) -> stock.contains(WECHAT));
        Object eval = Proxy.newProxyInstance(hc, new Class<?>[]{fn}, (p,m,a) -> check.invoke(policy, stock, gateForWx));
        check(Boolean.TRUE.equals(check.invoke(policy, stock, gateForWx)));
        check(Boolean.TRUE.equals(action.invoke(policy, false, eval)));
        check(Boolean.FALSE.equals(action.invoke(policy, true, eval)));
        check(Boolean.TRUE.equals(check.invoke(policy, stock, gateForWx)));
        type.getMethod("retire").invoke(policy);
        check(Boolean.TRUE.equals(action.invoke(policy, true, eval)));
        check(field.get(null) == stock && stock.equals(Collections.singleton(WECHAT)));
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            probe();
            result.putString("stream", "PASS 小爱 " + versionName + " 的组件声明、模拟前台、手动与自动请求、还原和停用核对通过。未验证真实译文。\n");
            finish(-1, result);
        } catch (Throwable error) {
            result.putString("stream", "FAIL " + phase + " " + error.getClass().getSimpleName() + "\n");
            finish(0, result);
        }
    }
}
