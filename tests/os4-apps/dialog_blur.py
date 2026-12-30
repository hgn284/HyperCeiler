#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exercise the real MIUIX dialog entry gate and window callback without Android."""
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
JAVA = ROOT / 'library/libhook/src/main/java'
BASE = 'com.sevtinge.hyperceiler.libhook.'
HOOK = 'io.github.lingqiqi5211.ezhooktool.xposed.'
STUBS = {
    'android.content.res.Configuration': 'public class Configuration {}',
    'android.view.Gravity': 'public class Gravity {public static final int CENTER=17, BOTTOM=80;}',
    'android.view.WindowManager': """
public interface WindowManager {
    class LayoutParams {
        public static final int FLAG_BLUR_BEHIND=4;
        public int radius=-1;
        public void setBlurBehindRadius(int value) {radius=value;}
    }
}
""",
    'android.view.Window': """
public class Window {
    public int flags=8;
    final WindowManager.LayoutParams params=new WindowManager.LayoutParams();
    public WindowManager.LayoutParams getAttributes(){return params;}
    public void addFlags(int flag){flags|=flag;}
}
""",
    'android.view.View': """
public class View {
    public int getLayoutDirection(){return 0;}
    public Object getLayoutParams(){return null;}
    public void setLayoutParams(Object p){throw new AssertionError();}
}
""",
    'android.widget.FrameLayout': """
public class FrameLayout {
    public static class LayoutParams {
        public static final int MATCH_PARENT=-1;
        public int gravity, width, bottomMargin, leftMargin, rightMargin, topMargin;
        public int direction, start=-1, end=-1;
        public void setMarginStart(int m){start=m;}
        public void setMarginEnd(int m){end=m;}
        public int getLayoutDirection(){return direction;}
        public boolean isMarginRelative(){return start>=0 || end>=0;}
        public int getMarginStart(){return start>=0?start:(direction==1?rightMargin:leftMargin);}
        public int getMarginEnd(){return end>=0?end:(direction==1?leftMargin:rightMargin);}
    }
}
""",
    'com.hchen.database.HookBase': 'public @interface HookBase { String targetPackage(); }',
    'com.sevtinge.hyperceiler.common.log.XposedLog': """
public class XposedLog {public static void i(Object... args){} public static void e(Object... args){}}
""",
    'com.sevtinge.hyperceiler.common.utils.PrefsBridge': """
public class PrefsBridge {
    public static boolean blur,overscroll,collapse;
    public static int checks;
    public static int gravity, radius;
    public static boolean getBoolean(String k){
        if(k.equals("various_no_overscroll")){checks++;return overscroll;}
        return k.equals("various_dialog_window_blur") && blur;
    }
    public static int getStringAsInt(String k,int d){
        if(k.equals("various_collapse_miui_title")){checks++;return collapse?1:0;}
        return k.equals("various_dialog_gravity") ? gravity : d;
    }
    public static int getInt(String k,int d){return k.equals("various_dialog_window_blur_radius") ? radius : d;}
}
""",
    BASE+'rules.various.system.CollapseMiuiTitle': 'public class CollapseMiuiTitle {}',
    BASE+'rules.various.system.MiuiAppNoOverScroll': 'public class MiuiAppNoOverScroll {}',
    BASE+'utils.api.DisplayUtils': 'public class DisplayUtils {public static int dp2px(int dp){return dp*3;}}',
    BASE+'rules.various.dialog.DialogPanelBackground': """
class DialogPanelBackground {
    DialogPanelBackground(String key){}
    void bind(android.view.View v){}
    void onMaterialChanged(android.view.View v){}
}
""",
    BASE+'utils.hookapi.blur.BlurUtils': 'public class BlurUtils {public BlurUtils(Object... args){}}',
    HOOK+'common.HookParam': 'public record HookParam(Object getThisObject) {}',
    HOOK+'java.IMethodHook': """
public interface IMethodHook {
    void after(io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam p);
}
""",
    BASE+'base.BaseLoad': """
public abstract class BaseLoad {
    public abstract void onPackageLoaded();
    public static String pkg;
    protected String getPackageName(){return pkg;}
    public static boolean loaded,scroll,title;
    protected void initHook(Object hook,boolean enabled){
        if(hook instanceof com.sevtinge.hyperceiler.libhook.rules.various.system.MiuiAppNoOverScroll)scroll=enabled;
        if(hook instanceof com.sevtinge.hyperceiler.libhook.rules.various.system.CollapseMiuiTitle)title=enabled;
        if(enabled && hook instanceof BaseHook h){ loaded=true; h.init(); }
    }
}
""",
    BASE+'base.BaseHook': """
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;
public abstract class BaseHook {
    protected final String TAG="test";
    public static class Controller {public Object mWindow=new android.view.Window();}
    public static boolean missing;
    public static IMethodHook constructor;
    public static int panels;
    public abstract void init();
    protected String getPackageName(){return BaseLoad.pkg;}
    protected Class<?> findClassIfExists(String name){return missing ? null : Controller.class;}
    protected java.lang.reflect.Field findFieldIfExists(Class<?> c,String name){
        try{return c.getField(name);}catch(NoSuchFieldException e){return null;}
    }
    protected Object getObjectField(Object obj,String name){throw new IllegalArgumentException();}
    protected void hookAllConstructors(Class<?> c, IMethodHook hook){constructor=hook;}
    protected void findAndHookMethod(Object... args){panels++;}
    protected void hookMethod(java.lang.reflect.Method m,IMethodHook h){panels++;}
    protected void hookAllMethods(Object... args){panels++;}
}
""",
    BASE+'base.DialogTest': """
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import com.sevtinge.hyperceiler.libhook.app.Others.VariousSystemApps;
import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
public class DialogTest {
    public static void main(String[] args){
        for(String pkg:new String[]{"com.android.settings","com.miui.home","unrelated.app"})
        for(boolean missing:new boolean[]{true,false})
        for(int gravity=0;gravity<=2;gravity++)
        for(boolean blur:new boolean[]{true,false})
        for(int radius:new int[]{-1,0,30,120,300,301}){
            PrefsBridge.blur=blur;
            PrefsBridge.gravity=gravity;
            PrefsBridge.radius=radius;
            BaseLoad.pkg=pkg;
            BaseLoad.loaded=false;
            BaseHook.constructor=null;
            BaseHook.panels=0;
            BaseHook.missing=missing;
            new VariousSystemApps().onPackageLoaded();
            boolean eligible=!pkg.equals("unrelated.app");
            assert BaseLoad.loaded==(eligible && (blur || gravity!=0));
            assert (BaseHook.panels>0)==(eligible && !missing && gravity!=0);
            assert (BaseHook.constructor!=null)==(eligible && !missing && blur);
            if(BaseHook.constructor!=null){
                var host=new BaseHook.Controller();
                var window=(android.view.Window)host.mWindow;
                BaseHook.constructor.after(new HookParam(host));
                assert window.flags==12 && window.getAttributes().radius==Math.min(300,Math.max(0,radius));
                host.mWindow="incompatible";
                BaseHook.constructor.after(new HookParam(host));
            }
        }
        PrefsBridge.blur=true;
        BaseHook.missing=false;
        PrefsBridge.gravity=0;
        for(String pkg:new String[]{"com.android.settings","com.android.fileexplorer","com.android.providers.downloads.ui",
            "com.miui.home","com.xiaomi.test","com.android.settings.other","unrelated.app"})
        for(boolean scroll:new boolean[]{false,true})
        for(boolean title:new boolean[]{false,true}){
            boolean shared=pkg.equals("com.android.settings")||pkg.equals("com.android.fileexplorer")
                ||pkg.equals("com.android.providers.downloads.ui");
            BaseLoad.pkg=pkg;
            BaseLoad.loaded=false;
            PrefsBridge.overscroll=scroll;
            PrefsBridge.collapse=title;
            new VariousSystemApps().onPackageLoaded();
            assert BaseLoad.loaded==(shared||pkg.startsWith("com.miui")||pkg.startsWith("com.xiaomi"));
            assert BaseLoad.scroll==(shared&&scroll) && BaseLoad.title==(shared&&title);
        }
        assert PrefsBridge.checks==168;
        System.out.println("通用设置读取次数 "+PrefsBridge.checks);
        System.out.println("通过 216 组弹窗默认位置、像素半径、作用范围和回退检查。");
    }
}
""",
}


def main():
    xml = ET.parse(ROOT / 'library/core/src/main/res/xml/various_dialog.xml')
    units = {item.get('{http://schemas.android.com/apk/res/android}key'):
             item.get('{http://schemas.android.com/apk/res-auto}format') for item in xml.iter()}
    assert units['prefs_key_various_dialog_window_blur_radius'] == '%s px'
    for name in ['horizontal', 'bottom']:
        assert units['prefs_key_various_dialog_margin_' + name] == '%s dp'
    with tempfile.TemporaryDirectory() as tmp:
        sources = []
        for name, body in STUBS.items():
            package, _, cls = name.rpartition('.')
            file = Path(tmp) / (cls + '.java')
            file.write_text(f'package {package};\n{body}\n', encoding='utf8')
            sources.append(file)
        for name in ['app.Others.VariousSystemApps', 'rules.various.dialog.DialogCustom']:
            sources.append(JAVA / ((BASE + name).replace('.', '/') + '.java'))
        subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', '-d', tmp, *sources], check=True)
        subprocess.run(['java', '-ea', '-cp', tmp, BASE + 'base.DialogTest'], check=True)


if __name__ == '__main__':
    main()
