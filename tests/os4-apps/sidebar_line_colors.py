# SPDX-License-Identifier: AGPL-3.0-or-later
"""使用 JDK 17 以上及 Kotlin 编译实际页面和提示线代码，验证颜色映射及回退。"""
from pathlib import Path
import argparse, tempfile, os, subprocess
FQ = 'com.sevtinge.hyperceiler.'
EZ = 'io.github.lingqiqi5211.ezhooktool.xposed.'
SIDE = 'com.miui.dock.sidebar.'
STUBS = {
'android.util.Log': 'public static int i(String tag,String line){return 0;}',
FQ+'libhook.BuildConfig':'public static final boolean DEBUG=true;',

'android.app.Application': '''
 public static String process="com.miui.securitycenter:ui";
 public static String getProcessName(){return process;}
''',
'android.graphics.Paint': '''
 private int color;
 public void setColor(int value){color=value;}
 public int getColor(){return color;}
''',
'android.graphics.drawable.Drawable': 'public void setAlpha(int alpha){}',
EZ+'common.HookParam': '''
 public Object thisObject;
 public Object[] args;
 public HookParam(Object owner,Object... args){thisObject=owner;this.args=args;}
 public Object[] getArgs(){return args;}
 public Object getThisObject(){return thisObject;}
''',
EZ+'java.IMethodHook': '''
 default void before(io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam param){}
 default void after(io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam param){}
''',
SIDE+'SidebarColorParams': '',
SIDE+'p': '',
SIDE+'f': '''
 public SidebarColorParams model=new SidebarColorParams();
 public android.graphics.Paint line=new android.graphics.Paint();
 public android.graphics.Paint outline=new android.graphics.Paint();
 public int color;
 public f(android.content.Context context,int orientation,p controller){}
 static int a(f owner){return owner.color;}
 static android.graphics.Paint b(f owner){return owner.line;}
 static void d(f owner,int color){owner.color=color;}
 public void s(int color){}
 public void setAlpha(int alpha){}
''',
FQ+'utils.ThreadUtils': '''
 public static boolean worker, hold;
 public static Runnable deferred;
 public static int lookups;
 public static void postOnBackgroundThread(Runnable block){
   worker=true;
   try { block.run(); } finally {worker=false;}
 }
 public static void postOnMainThread(Runnable block){
   worker=false;
   if(hold)deferred=block; else block.run();
 }
''',
'android.content.Context': '''
 public android.content.pm.PackageManager getPackageManager(){return new android.content.pm.PackageManager();}
 public String getPackageName(){return pkg;}
 public ClassLoader getClassLoader(){return getClass().getClassLoader();}
 public static String pkg="com.miui.securitycenter";
 public android.content.res.Resources getResources(){return new android.content.res.Resources();}
''',
'android.content.pm.PackageManager': '''
 public static class NameNotFoundException extends Exception {}
 public android.content.res.Resources getResourcesForApplication(String pkg) throws NameNotFoundException{
   if(!com.sevtinge.hyperceiler.utils.ThreadUtils.worker) throw new AssertionError("外部资源查询占用界面线程");
   com.sevtinge.hyperceiler.utils.ThreadUtils.lookups++;
   if(!pkg.equals("com.miui.securitycenter")||android.content.res.Resources.missing==9) throw new NameNotFoundException();
   return new android.content.res.Resources();
 }
''',
'android.content.res.Resources': '''
 public static int missing;public static int[] raw={0,11,22,33};
 public int getIdentifier(String name,String type,String pkg) {
   if(!pkg.equals("com.miui.securitycenter")||!type.equals("color")) return 0;
   int id=switch(name){case "sidebar_line_color"->1;case "sidebar_line_color_dark"->2;case "sidebar_line_color_light"->3;default->0;};
   return id==missing?0:id;
 }
 public String getResourcePackageName(int id){return missing==4?"android":"com.miui.securitycenter";}
 public int getColor(int id,Object theme){if(missing==5)throw new IllegalArgumentException(); return raw[id];}
''',
'androidx.preference.Preference': '''
 public boolean visible=true,enabled=true;
 public void setVisible(boolean v){visible=v;}
 public void setEnabled(boolean v){enabled=v;}
''',
'androidx.preference.SwitchPreference':'',
FQ+'dashboard.DashboardFragment': '''
 public java.util.Map<String,androidx.preference.Preference> found=new java.util.HashMap<>();
 public int getPreferenceScreenResId(){return 0;}
 public void initPrefs(){}
 public boolean attached=true;
 public Object screen=new Object();
 public Object getPreferenceScreen(){return screen;}
 public boolean isAdded(){return attached;}
 public android.content.Context requireContext(){return new android.content.Context();}
 @SuppressWarnings("unchecked") public <T extends androidx.preference.Preference> T findPreference(String key){
    return (T)found.computeIfAbsent(key,k->{var p=new androidx.preference.SwitchPreference();
       if(k.endsWith("line_color"))p.enabled=false;
       return p;});
 }
''',
FQ+'core.R':'public static class xml{public static final int security_center_sidebar=42;}',
FQ+'libhook.utils.api.DeviceHelper': '''
 public static class System{public static boolean os4=true; public static boolean isHyperOSVersion(float n){return n==4&&os4;}}
 public static class Miui{public static boolean isPad(){return false;}}
''',
FQ+'common.log.XposedLog': '''
 public static void i(String t,String pkg,String msg){}
 public static void e(String t,String pkg,String msg,Throwable error){throw new AssertionError(error);}
''',
FQ+'common.utils.PrefsBridge': '''
 public static java.util.Map<String,Integer> selected=java.util.Map.of();
 public static int getInt(String key,int d){return selected.getOrDefault(key,d);}
''',
FQ+'libhook.base.BaseHook': '''
 public final String TAG="Sidebar";
 public void init(){}
 public ClassLoader getClassLoader(){return getClass().getClassLoader();}
 public static java.util.Map<String,Integer> values=new java.util.HashMap<>(), ids=new java.util.HashMap<>();
 public static void setObjectReplacement(String pkg,String type,String name,Object argb){
    if(!pkg.equals("com.miui.securitycenter")||!type.equals("color"))throw new AssertionError();
    values.put(name,(Integer)argb);
 }
 public static void setResReplacement(String pkg,String type,String name,int id){ids.put(name,id);}
 public interface ContextConsumer{void accept(android.content.Context context);}
 public static ContextConsumer pending;
 public static boolean defer, classes, fail;
 public static io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook init,update;
 public static void runOnApplicationAttach(ContextConsumer c){if(defer)pending=c;else c.accept(new android.content.Context());}
 public static Class<?> findClassIfExists(String name,ClassLoader loader){
   if(!classes)return null;
   try{return loader.loadClass(name);}catch(ClassNotFoundException e){return null;}
 }
 public static class Handle {public void unhook(){init=null;}}
 public static Handle findAndHookConstructor(Class<?> type,Object... args){
   if(type!=com.miui.dock.sidebar.f.class ||args.length!=4||args[1]!=int.class)throw new AssertionError();
   init=(io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook)args[3];
   return new Handle();
 }
 public static Handle hookMethod(java.lang.reflect.Method method,io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook hook){
   if(!method.getName().equals("s"))throw new AssertionError();
   if(fail)return null;
   update=hook;
   return new Handle();
 }
'''
}
TEST = '''
import java.util.Map;
import com.miui.dock.sidebar.f;
import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
import com.sevtinge.hyperceiler.utils.ThreadUtils;
import android.content.res.Resources;
import android.content.Context;
import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper;
import com.sevtinge.hyperceiler.hooker.securitycenter.SidebarSettings;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import com.sevtinge.hyperceiler.libhook.rules.securitycenter.SidebarLineCustom;
class Verify {
 static final String BASE="sidebar_line_color", P="security_center_"+BASE;
 static void check(boolean good){if(!good)throw new AssertionError();}
 static void sample(int missing, boolean modern, boolean wrongPackage) {
    Context.pkg=wrongPackage?"other":"com.miui.securitycenter";
    Resources.missing=missing; DeviceHelper.System.os4=modern;
    BaseHook.values.clear();BaseHook.ids.clear();
    ThreadUtils.lookups=0;
    SidebarSettings page=new SidebarSettings();page.initPrefs();
    check(ThreadUtils.lookups==(modern?1:0));
    SidebarLineCustom.INSTANCE.init();
    if(modern){
       for(String suffix:new String[]{"","_default","_dark","_light"}){
          var p=page.found.get("prefs_key_"+P+suffix);
          check(p!=null&&p.visible==(missing==0)&&p.enabled==(missing==0||!suffix.isEmpty()));
       }
       check(BaseHook.ids.isEmpty());
       if(missing!=0||wrongPackage)check(BaseHook.values.isEmpty());
       else check(BaseHook.values.equals(Map.of(
         BASE,PrefsBridge.getInt(P+"_default",-1294740525),
         BASE+"_dark",PrefsBridge.getInt(P+"_dark",-6842473),
         BASE+"_light",PrefsBridge.getInt(P+"_light",-872415232))));
    }else{
       check(BaseHook.values.isEmpty());
       check(BaseHook.ids.equals(Map.of(BASE,-1294740525,BASE+"_dark",-872415232,BASE+"_light",-6842473)));
    }
    check(!page.found.get("prefs_key_security_center_unlock_pad_sidebar").visible);
 }
 static void verifyDrawing(){
   BaseHook.classes=true;
   BaseHook.defer=true;
   BaseHook.values.clear();
   BaseHook.ids.clear();
   PrefsBridge.selected=Map.of(P+"_default",0,P+"_dark",33,P+"_light",22);
   SidebarLineCustom.INSTANCE.init();
   check(BaseHook.pending==null&&BaseHook.init!=null&&BaseHook.update!=null);
   check(BaseHook.values.isEmpty()&&BaseHook.ids.isEmpty());
   var start=new HookParam(null,22);
   BaseHook.update.before(start);
   check(start.args[0].equals(22));
   Resources.raw[3]=22;
   f ambiguous=new f(new Context(),0,null);
   ambiguous.color=22;
   BaseHook.init.after(new HookParam(ambiguous,new Context(),0,null));
   check(ambiguous.color==22);
   Resources.raw[3]=33;
   for(int[] pair:new int[][]{{11,0},{22,33},{33,22},{888,888}}){
     f line=new f(new Context(),0,null);
     line.color=pair[0];line.line.setColor(pair[0]);line.outline.setColor(pair[0]);
     BaseHook.init.after(new HookParam(line,new Context(),0,null));
     check(line.line.getColor()==pair[1]&&line.color==pair[1]&&line.outline.getColor()==pair[0]);
     HookParam update=new HookParam(line,pair[0]);
     BaseHook.update.before(update);
     check(update.args[0].equals(pair[1]));
   }
   f hidden=new f(new Context(),0,null);
   hidden.color=33;
   BaseHook.init.after(new HookParam(hidden,new Context(),0,null));
   check(hidden.line.getColor()==0&&hidden.color==22);
   BaseHook.init=null;BaseHook.update=null;BaseHook.defer=false;
   BaseHook.fail=true;
   sample(0,true,false);
   check(BaseHook.init==null&&BaseHook.update==null);
   BaseHook.fail=false;
   android.app.Application.process="com.miui.securitycenter";
   sample(0,true,false);
   check(BaseHook.init==null&&BaseHook.update==null);
 }
 public static void main(String[] args){
   sample(0,false,false);
   sample(0,true,false);
   sample(0,true,true);
   for(int i=1;i<=5;i++) sample(i,true,false);
   PrefsBridge.selected=Map.of(P+"_default",0x00123456,P+"_dark",0xff81fedc,P+"_light",0x7f112233);
   sample(0,true,false);
   Resources.missing=9;
   SidebarSettings page=new SidebarSettings();page.initPrefs();
   check(!page.found.get("prefs_key_"+P).visible);
   ThreadUtils.hold=true;
   Resources.missing=0;
   for(int i=0;i<2;i++){
       var stale=new SidebarSettings();
       stale.initPrefs();
       if(i==0)stale.attached=false;else stale.screen=new Object();
       ThreadUtils.deferred.run();
       check(!stale.found.containsKey("prefs_key_"+P));
   }
   ThreadUtils.hold=false;verifyDrawing();
   System.out.println("旧系统、缺少资源、异步重建、无挂载回调时构造初始化、换色、透明态及失败回退测试通过");
 }
}
'''
def main():
    """在临时目录编译页面和绘制回调并执行对照。"""
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument('--kotlin-lib',type=Path)
    opts=parser.parse_args()
    java=opts.root/'library/core/src/main/java/com/sevtinge/hyperceiler/hooker/securitycenter/SidebarSettings.java'
    kt=opts.root/'library/libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules/securitycenter/SidebarLineCustom.kt'
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);out=d/'classes';out.mkdir()
        for name,body in STUBS.items():
            pkg,cls=name.rsplit('.',1)
            parent={'SwitchPreference':' extends Preference','f':' extends android.graphics.drawable.Drawable'}.get(cls,'')
            kind='interface' if cls=='IMethodHook' else 'class'
            (d/(cls+'.java')).write_text(f'package {pkg};public {kind} {cls}{parent}'+'{'+body+'}',encoding='utf8')
        def run(*args):subprocess.run(args,check=True)
        run('javac','-encoding','UTF-8','-d',out,*d.glob('*.java'))
        jar=d/'app.jar'
        cp=[str(out),str(jar)]
        if opts.kotlin_lib:
            lib=opts.kotlin_lib.resolve()
            compiler=['java','-cp',str(lib/'*'),'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler','-no-stdlib','-no-reflect']
            cp.append(str(next(lib.glob('kotlin-stdlib-[0-9]*.jar'))))
        else:compiler=[os.environ.get('KOTLINC','kotlinc'),'-include-runtime']
        run(*compiler,'-classpath',os.pathsep.join(x for x in cp if x!=str(jar)),kt,'-d',jar)
        (d/'Verify.java').write_text(TEST,encoding='utf8')
        run('javac','-encoding','UTF-8','-classpath',os.pathsep.join(cp),'-d',out,java,d/'Verify.java')
        run('java','-cp',os.pathsep.join(cp),'Verify')
if __name__=='__main__':main()
