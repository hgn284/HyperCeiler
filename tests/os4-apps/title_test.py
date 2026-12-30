#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""三段式标题、旧版回退与不兼容结构的主机回归。可指定独立分支的真实 Java 源文件。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,subprocess

RULE="com.sevtinge.hyperceiler.libhook.rules.various.system.CollapseMiuiTitle"
FILES={
"android.app.Dialog":"public class Dialog {}",
"android.view.View":"public class View {}",
"android.os.Build":"public class Build {public static class VERSION {public static int SDK_INT=37;}}",
"com.sevtinge.hyperceiler.common.utils.PrefsBridge":"""
public class PrefsBridge {
  public static int value;
  public static int getStringAsInt(String key,int fallback) {
    if(!"various_collapse_miui_title".equals(key)) throw new AssertionError();
    return value;
  }
}
""",
"io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam":"""
public record HookParam(Object receiver,Object[] args){
  public Object getThisObject(){return receiver;}
  public Object[] getArgs(){return args;}
}
""",
"io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook":"""
import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
public interface IMethodHook { void after(HookParam p); }
""",
"com.sevtinge.hyperceiler.libhook.base.BaseHook":"""
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;
import java.util.*;
import test.Check;
public abstract class BaseHook {
  public static String pkg="com.android.settings";
  public static boolean medium=true, reject=false;
  public static Class<?> impl=Check.Owner.class, view=Check.Extended.class;
  public static final Map<Class<?>,IMethodHook> hooks=new HashMap<>();
  public String getPackageName(){return pkg;}
  public abstract void init();
  public static Class<?> findClassIfExists(String name) {
    return switch(name){
      case "miuix.appcompat.internal.app.widget.ActionBarImpl" -> impl;
      case "miuix.appcompat.internal.app.widget.ActionBarView" -> medium ? view : Check.Old.class;
      case "miui.app.ActionBar" -> medium ? null : Check.Old.class;
      default -> null;
    };
  }
  public static List<Object> hookAllConstructors(Class<?> c, IMethodHook callback) {
    if(reject && c==impl)return List.of();
    if(hooks.put(c,callback)!=null)throw new AssertionError();
    return List.of(callback);
  }
  public static Object getStaticObjectField(Class<?> cls,String name) {
    return name.equals("STATE_COLLAPSE") ? 0 : 1;
  }
  public static void setIntField(Object o,String s,int i){throw new AssertionError();}
  public static void setBooleanField(Object o,String s,boolean b){throw new AssertionError();}
  public static Object callMethod(Object o,String method,Object...args){
    if(method.equals("setExpandState"))((Check.Old)o).value=(Integer)args[0];
    else if(method.equals("setResizable"))((Check.Old)o).resizable=(Boolean)args[0];
    else throw new AssertionError();
    return null;
  }
}
""",
"test.Check":"""
import android.view.View;
import android.os.Build;
import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
import com.sevtinge.hyperceiler.libhook.rules.various.system.CollapseMiuiTitle;

public class Check {
  public static class Old extends View {public int value=-1;public boolean resizable=true;}
  public static class Extended extends Old {
    boolean user;
    Extended(){value=2;}
    public View getTitleView(int index){return this;}
    private boolean isMediumTitleState(){return value==1;}
    void applyLayoutStrategy(){
      if(!user){
        // 竖屏全屏时，首次绘制之前会把未标记为用户选择的标题恢复为可调整的展开状态。
        if(!resizable)value=2;
        resizable=true;
      }
    }
  }
  public static class Owner {
    public Extended view=new Extended();
    public View getActionBarView(){return view;}
    public void setExpandState(int state,boolean animate,boolean apply){
      require(!animate && apply && (state==0 || state==2),"状态参数不正确");
      view.value=state;view.user=true;
    }
    public void setResizable(boolean enabled){view.resizable=enabled;}
  }
  // 缺失方法、返回类型不匹配、旧布局或没有注册成功时，均须继续使用原有路径。
  public static class WrongView extends Old {
    public View getTitleView(int index){return this;}
    private int isMediumTitleState(){return 1;}
  }
  public static class WrongTitle extends Old {
    public Object getTitleView(int index){return this;}
    private boolean isMediumTitleState(){return true;}
  }
  public static class BadOwner {
    public Object getActionBarView(){return null;}
    public void setExpandState(int state,boolean animate,boolean apply){}
    public void setResizable(boolean enabled){}
  }
  public static class BadSetter {
    public View getActionBarView(){return null;}
    public int setExpandState(int state,boolean animate,boolean apply){return 0;}
    public void setResizable(boolean enabled){}
  }
  public static class BadResize {
    public View getActionBarView(){return null;}
    public void setExpandState(int state,boolean animate,boolean apply){}
    public int setResizable(boolean enabled){return 0;}
  }
  static void fallback(Class<?> owner,Class<?> view,boolean reject){
    BaseHook.impl=owner;BaseHook.view=view;BaseHook.reject=reject;
    setup(1);
    require(BaseHook.hooks.size()==1 && BaseHook.hooks.containsKey(view),"未回退到旧路径");
  }
  static void checkFailures(){
    fallback(null,Extended.class,false);
    fallback(Object.class,Extended.class,false);
    fallback(BadOwner.class,Extended.class,false);
    fallback(BadSetter.class,Extended.class,false);
    fallback(BadResize.class,Extended.class,false);
    fallback(Owner.class,WrongView.class,false);
    fallback(Owner.class,WrongTitle.class,false);
    fallback(Owner.class,Extended.class,true);
    BaseHook.reject=false;BaseHook.view=null;setup(1);
    require(BaseHook.hooks.isEmpty(),"找不到标题控件时不应注册");
    BaseHook.view=Extended.class;setup(3);
    var callback=BaseHook.hooks.get(Owner.class);
    Object[] args={new Object()};
    var bar=new Owner();
    callback.after(new HookParam(null,args));
    callback.after(new HookParam(bar,null));
    callback.after(new HookParam(bar,new Object[0]));
    callback.after(new HookParam(new Object(),args));
    require(!bar.view.user && bar.view.resizable,"异常构造参数改写了标题");
    for(Owner broken:new Owner[]{
      new Owner(){public View getActionBarView(){return new Old();}},
      new Owner(){public View getActionBarView(){throw new IllegalStateException();}},
      new Owner(){public void setExpandState(int a,boolean b,boolean c){throw new IllegalStateException();}}}){
      callback.after(new HookParam(broken,args));
      require(!broken.view.user && broken.view.resizable,"不兼容标题被改写");
    }
    callback.after(new HookParam(bar,args));
    require(bar.view.user && bar.view.value==0 && !bar.view.resizable,"异常影响了后续正常标题");
  }
  static void require(boolean ok,String why){if(!ok)throw new AssertionError(why);}
  static void setup(int opt){BaseHook.hooks.clear();PrefsBridge.value=opt;new CollapseMiuiTitle().init();}
  static void checkPackage(String pkg) {
    BaseHook.pkg=pkg;
    Build.VERSION.SDK_INT=37;
    for(int opt=1;opt<=4;opt++) {
      setup(opt);Owner b=new Owner();
      var callback=BaseHook.hooks.get(Owner.class);
      if(callback!=null)callback.after(new HookParam(b,new Object[]{new Object()}));
      else BaseHook.hooks.get(Extended.class).after(new HookParam(b.view,new Object[]{new Object()}));
      b.view.applyLayoutStrategy();
      require(b.view.value==(opt%2==1?0:2) && b.view.resizable==(opt<=2),"首次绘制前丢失状态，选项 "+opt);
      require(BaseHook.hooks.size()==1,"重复注册");
      var dialog=new Owner();
      callback.after(new HookParam(dialog,new Object[]{new android.app.Dialog()}));
      require(!dialog.view.user,"错误改写对话框");
      var broken=new Owner();broken.view=null;
      callback.after(new HookParam(broken,new Object[]{new Object()}));
    }
    for(int opt:new int[]{-1,0,5}){setup(opt);require(BaseHook.hooks.isEmpty(),"非法或默认值仍然注册");}
    checkFailures();
    BaseHook.medium=false;
    for(int opt=1;opt<=4;opt++){
      setup(opt);
      Old legacy=new Old();
      BaseHook.hooks.get(Old.class).after(new HookParam(legacy,new Object[]{}));
      require(legacy.value==(opt%2==1?0:1) && legacy.resizable==(opt<=2),"旧版标题回退失败");
    }
    BaseHook.medium=true;
    Build.VERSION.SDK_INT=36;setup(1);
    require(!BaseHook.hooks.containsKey(Owner.class),"旧版系统使用了新路径");
  }
  public static void main(String[] args) {
    checkPackage("com.android.settings");
    checkPackage("com.android.providers.downloads.ui");
    Build.VERSION.SDK_INT=37;BaseHook.pkg="com.android.fileexplorer";setup(1);
    require(!BaseHook.hooks.containsKey(Owner.class),"其他应用使用了新路径");
    System.out.println("通过系统设置和下载管理三段式与旧版的四个档位、首次布局、对话框隔离、默认与越界值、旧系统及其他应用、九种注册边界和七种异常回调");
  }
}
"""}

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument('source',type=Path,nargs='?')
    args=ap.parse_args()
    src=args.source or (Path(__file__).resolve().parents[2]/'library/libhook/src/main/java'/
                        (RULE.replace('.','/')+'.java'))
    with TemporaryDirectory() as folder:
        files=[src.resolve(strict=True)]
        for name,text in FILES.items():
            p=Path(folder)/(name.replace('.','/')+'.java')
            p.parent.mkdir(exist_ok=True,parents=True)
            p.write_text('package '+name.rsplit('.',1)[0]+';\n'+text,encoding='utf8')
            files.append(p)
        subprocess.run(['javac','--release','17','-encoding','UTF-8','-d',folder,*files],cwd=folder,check=True)
        subprocess.run(['java','-cp',folder,'test.Check'],cwd=folder,check=True)
