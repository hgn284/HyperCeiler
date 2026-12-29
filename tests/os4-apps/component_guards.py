# SPDX-License-Identifier: AGPL-3.0-or-later
"""编译原始规则，在主机核对方法签名、字段类型、嵌套调用与异常恢复。"""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / 'library/libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules'


def body(path, start, end):
    source = (RULES / path).read_text(encoding='utf8')
    a = source.index(start)
    return source[a:source.index(end, a)]


browser = body('browser/DebugMode.java', 'static Method debugGetter', '    @Override')
power = body('powerkeeper/CustomRefreshRate.java', 'static IMethodHook switchHook',
             '    @Override\n    public void init()')
assert 'setAccessible(' not in power and 'setStaticObjectField(' in power
game = 'securityadd/DisableGameBoosterAds.java'
region = body(game, 'private static final String REGION_KEY', '    private Method')
write = body(game, 'static Object writeFlag', '    @Override\n    public void init()')

fixtures = """
import java.lang.reflect.*;
import java.util.*;
import java.util.concurrent.*;

class Check {
    interface IMethodHook { void before(HookParam p); }
    static class HookParam {}
    interface XposedInterface {
        interface Chain {
            Object getArg(int i);
            Object proceed() throws Throwable;
            Object proceed(Object[] args) throws Throwable;
        }
    }
    static class Call implements XposedInterface.Chain {
        final List<Object> args;
        int reads, calls;
        Call(String key, boolean value) { args = List.of(key, value); }
        public Object getArg(int i) { reads++; return args.get(i); }
        public Object proceed() throws Throwable { calls++; return args.get(1); }
        public Object proceed(Object[] a) { calls++; assert args.get(0).equals(a[0]); return a[1]; }
    }
    static boolean flag(String key, boolean input) throws Throwable {
        Call c = new Call(key, input);
        Object result = writeFlag(c);
        assert c.calls == 1 && c.args.equals(List.of(key, input));
        if (!REGION_KEY.equals(key)) assert c.reads == 1;
        return (boolean) result;
    }
    static class Scope extends Call {
        Scope() { super("scope", false); }
        public Object proceed() throws Throwable {
            assert flag(REGION_KEY, false);
            for (int i = 0; i < 100; i++) {
                assert !flag("gpu_enable", false);
                assert flag("gpu_enable", true);
                assert !flag("is_international_extra", false);
            }
            assert withConfig(new Call("inner", false)).equals(false);
            assert flag(REGION_KEY, false);
            try {
                withConfig(new Call("inner", false) {
                    public Object proceed() { throw new IllegalStateException(); }
                });
                throw new AssertionError();
            } catch (IllegalStateException expected) {
                assert flag(REGION_KEY, false);
            }
            var task = new FutureTask<Boolean>(() -> {
                try { return flag(REGION_KEY, false); }
                catch (Throwable e) { throw new AssertionError(e); }
            });
            new Thread(task).start();
            assert !task.get(5, TimeUnit.SECONDS);
            return "ok";
        }
    }

    static class Browser {
        private boolean getDebugMode() { return false; }
        boolean getDebugMode(int i) { return false; }
    }
    static class Listener { boolean getDebugMode(Object o) { return false; } }
    static class Other { int getDebugMode() { return 1; } }
    abstract static class Missing { abstract boolean getDebugMode(); }
    static class Rate {
        private static String mIsCustomFpsSwitch = "false";
        void parse(String s) { if (!s.isEmpty()) mIsCustomFpsSwitch = s; }
        int bad(String s) { return 1; }
        void bad(int i) {}
    }
    static class Frozen { static final String mIsCustomFpsSwitch = "false"; void parse(String s) {} }
    static class Instance { String mIsCustomFpsSwitch; void parse(String s) {} }
    static class Changed { static boolean mIsCustomFpsSwitch; void parse(String s) {} }
    static class Gone { void parse(String s) {} }
    static int writes;
    static boolean reject;
    static void setStaticObjectField(Class<?> owner, String key, Object value) {
        assert owner == Rate.class && key.equals("mIsCustomFpsSwitch");
        if (reject) throw new IllegalStateException();
        Rate.mIsCustomFpsSwitch = (String) value;
        writes++;
    }
    public static void main(String[] args) throws Throwable {
        assert debugGetter(Browser.class).equals(Browser.class.getDeclaredMethod("getDebugMode"));
        for (Class<?> c : new Class<?>[]{null, Listener.class, Other.class, Missing.class, String.class}) {
            assert debugGetter(c) == null;
        }
        for (Class<?> c : List.of(Frozen.class, Instance.class, Changed.class, Gone.class)) {
            assert switchHook(c.getDeclaredMethod("parse", String.class)) == null;
        }
        assert switchHook(null) == null;
        assert switchHook(Rate.class.getDeclaredMethod("bad", int.class)) == null;
        assert switchHook(Rate.class.getDeclaredMethod("bad", String.class)) == null;
        var callback = switchHook(Rate.class.getDeclaredMethod("parse", String.class));
        Rate config = new Rate();
        for (int i = 0; i < 100; i++) {
            callback.before(null);
            config.parse("");
            assert Rate.mIsCustomFpsSwitch.equals("true");
            config.parse("false");
            assert Rate.mIsCustomFpsSwitch.equals("false");
        }
        assert writes == 100;
        reject = true;
        callback.before(null);
        assert writes == 100 && Rate.mIsCustomFpsSwitch.equals("false");
        assert !flag(REGION_KEY, false) && flag(REGION_KEY, true);
        assert withConfig(new Scope()).equals("ok");
        assert !flag(REGION_KEY, false);
        try {
            withConfig(new Call("outer", false) {
                public Object proceed() { throw new IllegalArgumentException(); }
            });
            throw new AssertionError();
        } catch (IllegalArgumentException expected) {
            assert !flag(REGION_KEY, false);
        }
        System.out.println("通过浏览器签名筛选、高刷配置一百轮读写和游戏配置的嵌套、线程与异常对照");
    }
"""
with tempfile.TemporaryDirectory() as directory:
    src = Path(directory) / 'Check.java'
    src.write_text(fixtures + '\n'.join([browser, power, region, write, '}']), encoding='utf8')
    subprocess.run(['javac', '-encoding', 'UTF-8', '--release', '17', str(src)], check=True)
    subprocess.run(['java', '-ea', '-classpath', directory, 'Check'], check=True)
