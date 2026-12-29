# SPDX-License-Identifier: AGPL-3.0-or-later
"""用真实入口和窗口回调验证默认位置、半径及旧面板注册。可选参数是待测仓库根目录。"""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

here = Path(__file__).resolve().parent
home = here
fixture = runpy.run_path(str(home/'dialog_blur.py'))
base = fixture['BASE']
stubs = dict(fixture['STUBS'])
stubs.pop(base+'base.DialogTest')
hook = base+'base.BaseHook'
stubs[hook] = stubs[hook].replace('public static int panels;', '''
    public static int panels, windowFields, panelFields, windowReads;
    public static boolean noWindow;''').replace('try{return c.getField(name);}', '''
        if(name.equals("mWindow")) {
            windowFields++;
            if(noWindow) return null;
        } else if(name.equals("mParentPanel")) panelFields++;
        try{return c.getField(name);}''').replace(
    'getObjectField(Object obj,String name){throw',
    'getObjectField(Object obj,String name){windowReads++;throw')
stubs[base+'base.DialogWindowCheck'] = r'''
import android.view.Window;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import com.sevtinge.hyperceiler.libhook.app.Others.VariousSystemApps;
import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
public class DialogWindowCheck {
    static void init(String pkg,int gravity,boolean blur,int radius,boolean missing,boolean noWindow) {
        BaseLoad.pkg=pkg;
        BaseLoad.loaded=false;
        BaseHook.missing=missing;
        BaseHook.noWindow=noWindow;
        BaseHook.windowReads=BaseHook.panels=BaseHook.panelFields=BaseHook.windowFields=0;
        BaseHook.constructor=null;
        PrefsBridge.blur=blur;
        PrefsBridge.gravity=gravity;
        PrefsBridge.radius=radius;
        new VariousSystemApps().onPackageLoaded();
    }
    public static void main(String[] args) {
        int cases=0;
        for (String pkg : new String[]{"com.android.settings","com.miui.home","com.xiaomi.test","unrelated.app"})
        for (int gravity=0;gravity<=2;gravity++)
        for (boolean blur : new boolean[]{true,false})
        for (boolean missing : new boolean[]{true,false})
        for (int radius : new int[]{-1,0,30,60,120,300,301}) {
            init(pkg,gravity,blur,radius,missing,false);
            boolean supported=!pkg.equals("unrelated.app");
            boolean usePanel=supported && !missing && gravity!=0;
            boolean useWindow=supported && !missing && blur;
            assert BaseLoad.loaded==(supported && (gravity!=0 || blur));
            assert BaseHook.panels==(usePanel?2:0);
            assert BaseHook.panelFields==(usePanel?1:0);
            assert BaseHook.windowFields==(useWindow?1:0);
            assert (BaseHook.constructor!=null)==useWindow;
            if (useWindow) {
                var host=new BaseHook.Controller();
                var w=(Window)host.mWindow;
                for (int i=0;i<3;i++) BaseHook.constructor.after(new HookParam(host));
                assert w.flags==12 && w.getAttributes().radius==Math.max(0,Math.min(radius,300));
                host.mWindow=null;
                BaseHook.constructor.after(new HookParam(host));
                host.mWindow="非窗口对象";
                BaseHook.constructor.after(new HookParam(host));
                assert BaseHook.windowReads==0;
            }
            cases++;
        }
        // 缺失字段时回退读取可能失败，不能影响原始窗口和面板位置。
        init("com.android.settings",0,true,120,false,true);
        var host=new BaseHook.Controller();
        BaseHook.constructor.after(new HookParam(host));
        assert ((Window)host.mWindow).flags==8 && BaseHook.windowReads==1 && BaseHook.panels==0;
        System.out.println("窗口后景模糊通过 "+cases+" 组组合及字段缺失回退。默认位置未读取面板字段，未注册位置回调。");
    }
}
'''
root = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else home.parents[1]
xml = ET.parse(root/'library/core/src/main/res/xml/various_dialog.xml')
android = '{http://schemas.android.com/apk/res/android}'
app = '{http://schemas.android.com/apk/res-auto}'
keys = {item.get(android+'key'):item for item in xml.iter()}
radius = keys['prefs_key_various_dialog_window_blur_radius']
assert radius.get(app+'format')=='%s px' and radius.get(app+'maxValue')=='300'
assert radius.get(android+'dependency')=='prefs_key_various_dialog_window_blur'
for side in ('horizontal','bottom'):
    assert keys['prefs_key_various_dialog_margin_'+side].get(app+'format')=='%s dp'

with tempfile.TemporaryDirectory() as tmp:
    java = []
    for name, body in stubs.items():
        pkg,_,cls = name.rpartition('.')
        src = Path(tmp)/(cls+'.java')
        src.write_text(f'package {pkg};\n{body}\n', encoding='utf8')
        java.append(src)
    for name in ('app.Others.VariousSystemApps','rules.various.dialog.DialogCustom'):
        java.append(root/'library/libhook/src/main/java'/((base+name).replace('.','/')+'.java'))
    subprocess.run(['javac','--release','17','-encoding','UTF-8','-d',tmp,*java],check=True)
    subprocess.run(['java','-ea','-cp',tmp,base+'base.DialogWindowCheck'],check=True)
