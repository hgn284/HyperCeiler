# SPDX-License-Identifier: AGPL-3.0-or-later
"""本地验证备份规则的旧版优先级、歧义保护及挂载结果，无需手机或备份数据。"""
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = "com.sevtinge.hyperceiler.libhook"
rule = root + ".rules.backup"
kit = "org.luckypray.dexkit.query"
target = here / "AllowBackupAllApps.java"
if not target.is_file():
    target = here.parents[1] / "library/libhook/src/main/java" / rule.replace(".", "/") / target.name
assert target.is_file()
# 模拟查询返回值。主机不执行原生扫描，不能据此声称实机命中或备份成功。
stubs = {
    "android.content.Context": "public class Context {}",
    kit + ".FindMethod": """
public class FindMethod {
    public static FindMethod create() { return new FindMethod(); }
    public FindMethod matcher(Object matcher) { return this; }
}""",
    kit + ".matchers.MethodMatcher": """
public class MethodMatcher {
    public static MethodMatcher create() { return new MethodMatcher(); }
    public MethodMatcher declaredClass(String type) { return this; }
    public MethodMatcher modifiers(int flags) { return this; }
    public MethodMatcher paramTypes(Class<?>... types) { return this; }
    public MethodMatcher returnType(Class<?> type) { return this; }
    public MethodMatcher addInvoke(String method) { return this; }
    public MethodMatcher addCaller(MethodMatcher caller) { return this; }
    public MethodMatcher usingNumbers(Number... values) { return this; }
}""",
    root + ".base.BaseHook": """
import java.lang.reflect.Method;
import java.util.*;
import java.util.function.Function;

public abstract class BaseHook {
    protected abstract boolean useDexKit();
    protected abstract boolean initDexKit();
    public abstract void init();
    public Class<?> owner;
    public List<Method> matches = List.of();
    public int scans;
    public Method installed;
    protected Class<?> findClassIfExists(String name) { return owner; }
    protected Method findMethodExactIfExists(Class<?> type, String name, Class<?>... args) {
        try { return type.getDeclaredMethod(name, args); }
        catch (NoSuchMethodException e) { return null; }
    }
    public List<Method> findMethod(Object query) { scans++; return matches; }
    protected List<Method> optionalMemberList(String key, Function<BaseHook,List<Method>> block) {
        return block.apply(this);
    }
    protected boolean returnConstant(boolean value) { return value; }
    protected void hookMethod(Method method, boolean value) {
        if (method == null || installed != null || value) throw new AssertionError();
        installed = method;
    }
}""",
    rule + ".Check": """
import java.lang.reflect.Method;
import java.util.*;

public class Check {
    static class Legacy { public static boolean isSkipDataApp(String name) { return true; } }
    static class Wrong { public static int isSkipDataApp(String name) { return 1; } }
    static class Current {
        public static boolean first(String name) { return true; }
        public static boolean second(String name) { return true; }
    }
    static void run(Class<?> owner, int scans, Method expected, Method... matches) {
        AllowBackupAllApps hook = new AllowBackupAllApps();
        hook.owner = owner;
        hook.matches = List.of(matches);
        if (!hook.useDexKit() || hook.initDexKit()) hook.init();
        if (!Objects.equals(expected, hook.installed) || hook.scans != scans) throw new AssertionError();
    }
    public static void main(String[] args) throws Exception {
        Method legacy = Legacy.class.getDeclaredMethod("isSkipDataApp", String.class);
        Method a = Current.class.getDeclaredMethod("first", String.class);
        Method b = Current.class.getDeclaredMethod("second", String.class);
        run(Legacy.class, 0, legacy, a, b);
        run(Current.class, 1, a, a);
        run(Current.class, 1, null, a, b);
        run(Current.class, 1, null);
        run(Wrong.class, 1, b, b);
        run(null, 1, null);
    }
}""",
}

with tempfile.TemporaryDirectory(dir=here) as out:
    files = [str(target)]
    for name, content in stubs.items():
        pkg, cls = name.rsplit(".", 1)
        file = Path(out) / (cls + ".java")
        file.write_text(f"package {pkg};\n{content}\n", encoding="utf8")
        files.append(str(file))
    subprocess.run(["javac", "-encoding", "UTF-8", "-d", out, *files], check=True)
    subprocess.run(["java", "-cp", out, rule + ".Check"], check=True)
print("备份规则的 6 项主机回归均通过。")
