#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exercise the production dialog hook and drawables against a small Android view fixture."""
import subprocess
import tempfile
from pathlib import Path

from dialog_blur import STUBS, JAVA, BASE

STUBS = dict(STUBS)
del STUBS[BASE+'base.DialogTest']
del STUBS[BASE+'rules.various.dialog.DialogPanelBackground'], STUBS[BASE+'utils.hookapi.blur.BlurUtils']
STUBS.update({
    BASE+'BuildConfig': 'public class BuildConfig {public static final boolean DEBUG=true;}',
    'android.util.Log': """
public class Log {
    public static final int DEBUG=3;
    public static boolean isLoggable(String tag,int level){return true;}
    public static int d(String tag,String stage){return 0;}
}""",
    'android.content.Context': 'public class Context {}',
    'androidx.annotation.NonNull': 'public @interface NonNull {}',
    'android.text.TextUtils': 'public class TextUtils {public static boolean isEmpty(String s){return s==null||s.isEmpty();}}',
    'android.os.Looper': """
public class Looper {
    static final Looper main=new Looper();
    public static boolean worker;
    public static Looper myLooper(){return worker?null:main;}
    public static Looper getMainLooper(){return main;}
}""",
    'android.os.Handler': """
public class Handler {
    public Handler(Looper ignored){}
    public static Runnable task;
    public boolean post(Runnable r){task=r;return true;}
}""",
    'android.graphics.Color': """
public class Color {
    public static int argb(int a,int r,int g,int b){return (a<<24)|(r<<16)|(g<<8)|b;}
}""",
    'android.graphics.drawable.Drawable': 'public class Drawable {public int color,corner,radius;}',
    'android.graphics.drawable.GradientDrawable': """
public class GradientDrawable extends Drawable {
    public static final int RECTANGLE=0;
    public void setColor(int value){color=value;}
    public void setCornerRadius(float value){corner=(int)value;}
    public void setShape(int ignored){}
}""",
    'android.view.View': """
import android.graphics.drawable.Drawable;
import java.util.ArrayList;
public class View {
    public interface OnAttachStateChangeListener {
        void onViewAttachedToWindow(View v);
        void onViewDetachedFromWindow(View v);
    }
    public final ArrayList<OnAttachStateChangeListener> observers=new ArrayList<>();
    public final android.widget.FrameLayout.LayoutParams params=new android.widget.FrameLayout.LayoutParams();
    public Drawable background=new Drawable();
    public int updates,layouts,materialWrites;
    public boolean material,brokenMaterial;
    public boolean getPassWindowBlurEnabled(){
        if(brokenMaterial)throw new IllegalStateException();
        return material;
    }
    public void setPassWindowBlurEnabled(boolean active){material=active;materialWrites++;}
    private boolean attached;
    public android.content.Context getContext(){return new android.content.Context();}
    public Object getLayoutParams(){return params;}
    public int direction;
    public int getLayoutDirection(){return direction;}
    public void setLayoutParams(Object p){
        assert p==params;layouts++;params.direction=direction;
        if(params.isMarginRelative()){
            params.leftMargin=direction==0?params.getMarginStart():params.getMarginEnd();
            params.rightMargin=direction==0?params.getMarginEnd():params.getMarginStart();
        }
    }
    public Drawable getBackground(){return background;}
    public void setBackground(Drawable d){background=d;updates++;}
    public boolean isAttachedToWindow(){return attached;}
    public void addOnAttachStateChangeListener(OnAttachStateChangeListener l){observers.add(l);}
    public void removeOnAttachStateChangeListener(OnAttachStateChangeListener l){observers.remove(l);}
    public void attach(){attached=true;for(var l:observers)l.onViewAttachedToWindow(this);}
    public void detach(){attached=false;for(var l:observers)l.onViewDetachedFromWindow(this);}
}""",
    'com.sevtinge.hyperceiler.common.log.AndroidLog': 'public class AndroidLog {public static void e(Object... args){}}',
    BASE+'utils.api.DisplayUtils': """
public class DisplayUtils {
    public static int calls,scale=3;
    public static int dp2px(int x){calls++;return x*scale;}
    public static int dp2px(android.content.Context c,int x){return x*3;}
}""",
    'com.sevtinge.hyperceiler.common.utils.PrefsBridge': """
public class PrefsBridge {
    public static boolean blur,custom,frost;
    public static int reads,gravity,radius,tint,corner,amount,x,y;
    public static int getStringAsInt(String k,int d){return k.equals("various_dialog_gravity")?gravity:d;}
    public static boolean getBoolean(String k){reads++;return switch(k){
        case "various_dialog_window_blur" -> blur;
        case "various_dialog_bg_blur_custom_enable" -> custom;
        case "various_dialog_bg_blur_blur_enabled" -> frost;
        default -> false;
    };}
    public static int getInt(String k,int d){reads++;return switch(k){
        case "various_dialog_window_blur_radius" -> radius;
        case "various_dialog_margin_horizontal" -> x;
        case "various_dialog_margin_bottom" -> y;
        case "various_dialog_bg_blur_color" -> tint;
        case "various_dialog_bg_blur_corner_radius" -> corner;
        case "various_dialog_bg_blur_blur_radius" -> amount;
        default -> d;
    };}
}""",
    'io.github.lingqiqi5211.ezhooktool.core.MemberNotFoundException':
        'public final class MemberNotFoundException extends RuntimeException {}',
    'io.github.lingqiqi5211.ezhooktool.core.java.Methods': """
import android.graphics.drawable.Drawable;
import io.github.lingqiqi5211.ezhooktool.core.MemberNotFoundException;
public class Methods {
    public static boolean fail, integerOnly, failSetter;
    public static int floatCalls, integerCalls;
    public static int roots;
    @SuppressWarnings("unchecked")
    public static <T> T callMethod(Object target,String method,Object... args){
        if(method.equals("getViewRootImpl")){roots++;return (T)target;}
        if(method.equals("createBackgroundBlurDrawable")){
            if(fail)throw new IllegalArgumentException();
            return (T)new Drawable();
        }
        Drawable d=(Drawable)target;int v=((Number)args[0]).intValue();
        assert args.length==1;
        if(method.equals("setCornerRadius")){
            if(args[0] instanceof Float)floatCalls++;
            else if(args[0] instanceof Integer)integerCalls++;
            else throw new AssertionError();
            if(integerOnly!=(args[0] instanceof Integer))throw new MemberNotFoundException();
            if(failSetter)throw new IllegalStateException();
        }else assert args[0] instanceof Integer;
        switch(method){
            case "setColor" -> d.color=v;
            case "setCornerRadius" -> d.corner=v;
            case "setBlurRadius" -> d.radius=v;
            default -> throw new AssertionError();
        }
        return null;
    }
}""",
})
base=BASE+'base.BaseHook'
STUBS[base]=STUBS[base].replace('Controller {public', 'Controller {public Object mParentPanel;public').replace(
    'public static boolean missing;',"""
    public static boolean missing,legacy;
    public static Class<?> model;
    public static String selected;
    public static class NewPanel extends Controller {
        public void setupView(){}
        public void setupView(boolean a,boolean b,boolean c,float d){}
    }
    public static class Clipped extends Controller {
        public void setupView(boolean a,boolean b,boolean c,float d){}
        public void determineCornerRadius(){}
        public void setupMaterial(){}
    }
    public static class Mixed extends Controller {
        public void setupView(boolean a,boolean b,boolean c,float d){}
        public void updateDialogPanel(int i){}
    }
    public static class Different extends Controller {
        public int setupView(boolean a,boolean b,boolean c,float d){return 1;}
    }
    public static class Old extends Controller {public void setupDialogPanel(android.content.res.Configuration c){}}
    public static class Current extends Controller {public void setupDialogPanel(int other){} public void updateDialogPanel(){}}
    public static IMethodHook panel,insets,material;
    public static boolean setup;
    public static java.util.List<Runnable> cleanups=new java.util.ArrayList<>();
    public static void registerHotReloadCleanup(Runnable r){cleanups.add(r);}
    public static void unload(){cleanups.forEach(Runnable::run);cleanups.clear();}
    """).replace('null : Controller.class','null : (model!=null?model:(legacy ? Old.class : Current.class))').replace(
    'hookMethod(java.lang.reflect.Method m,IMethodHook h){panels++;}',"""hookMethod(java.lang.reflect.Method m,IMethodHook h){
        if(m.getName().equals("setupMaterial")){
            assert model==Clipped.class && m.getParameterCount()==0 && material==null;
            material=h;
            return;
        }
        panels++;
        if(model!=null){
            assert m.getDeclaringClass()==model;
            selected=m.getName();panel=h;
            assert selected.equals("determineCornerRadius")?m.getParameterCount()==0:m.getParameterCount()==4;
            return;
        }
        assert legacy&&m.getName().equals("setupDialogPanel");
        assert m.getDeclaringClass()==Old.class&&m.getParameterCount()==1;
        assert m.getParameterTypes()[0]==android.content.res.Configuration.class;
        setup=true;panel=h;
    }""").replace('hookAllMethods(Object... args){panels++;}',"""hookAllMethods(Object... args){
        panels++;
        if(args[1].equals("updateDialogPanel")){selected="updateDialogPanel";setup=false;panel=(IMethodHook)args[2];}
        else {assert args[1].equals("updateParentPanelMarginByWindowInsets");insets=(IMethodHook)args[2];}
    }""")
STUBS['miuix.appcompat.internal.widget.DialogParentPanel2'] = """
public class DialogParentPanel2 extends android.view.View {
    private float mRadius=109.5f;
    public float sample(){return mRadius;}
    public void hostSet(float value){mRadius=value;}
    public int writes;
    public boolean broken;
    public float getCornerRadius(){if(broken)throw new IllegalStateException();return mRadius;}
    public void setCornerRadius(float value){if(broken)throw new IllegalStateException();mRadius=value;writes++;}
}"""
STUBS[BASE+'base.PanelTest']="""
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Looper;
import android.os.Handler;
import android.view.View;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import com.sevtinge.hyperceiler.libhook.app.Others.VariousSystemApps;
import com.sevtinge.hyperceiler.libhook.utils.hookapi.blur.BlurUtils;
import com.sevtinge.hyperceiler.libhook.utils.api.DisplayUtils;
import io.github.lingqiqi5211.ezhooktool.core.java.Methods;
import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
public class PanelTest {
    static void hook(int gravity,boolean custom,boolean window){
        BaseHook.panel=BaseHook.insets=BaseHook.material=null;BaseHook.panels=0;BaseHook.constructor=null;
        PrefsBridge.gravity=gravity;PrefsBridge.custom=custom;PrefsBridge.blur=window;
        new VariousSystemApps().onPackageLoaded();
    }
    // 同一实例交替触发布局和系统边距回调。像素相同只写一次，系统重置时必须恢复。
    static void checkLayout(){
        for(boolean legacy:new boolean[]{false,true})
        for(int gravity:new int[]{1,2})
        for(int direction:new int[]{0,1}){
            BaseHook.legacy=legacy; PrefsBridge.x=24; PrefsBridge.y=32;
            DisplayUtils.scale=3;DisplayUtils.calls=0;
            hook(gravity,false,false);
            assert BaseHook.setup==legacy && BaseHook.panel!=null && BaseHook.insets!=null;
            var controller=legacy?new BaseHook.Old():new BaseHook.Current();
            var event=new HookParam(controller);
            var v=new View();v.direction=direction;controller.mParentPanel=v;
            var p=v.params;p.topMargin=37;
            for(int i=0;i<100;i++) (i%2==0?BaseHook.panel:BaseHook.insets).after(event);
            assert v.layouts==1 && DisplayUtils.calls==(gravity==1?100:200);
            assert p.width==-1 && p.gravity==(gravity==1?17:81);
            assert p.leftMargin==72 && p.rightMargin==72 && p.topMargin==37;
            assert p.start==72 && p.end==72 && p.bottomMargin==(gravity==1?0:96);
            // 起止边距未变时，仍要识别系统改写的绝对边距。
            p.leftMargin=7;BaseHook.insets.after(event);
            assert v.layouts==2 && p.leftMargin==72;
            p.rightMargin=8;BaseHook.insets.after(event);
            assert v.layouts==3 && p.rightMargin==72;
            p.start=p.end=-1;BaseHook.panel.after(event);
            assert v.layouts==4 && p.start==72 && p.end==72;
            p.start=0;BaseHook.panel.after(event);p.end=0;BaseHook.panel.after(event);
            assert v.layouts==6 && p.start==72 && p.end==72;
            v.direction=1-direction;BaseHook.panel.after(event);BaseHook.insets.after(event);
            assert v.layouts==7 && p.direction==v.direction;
            // 横竖屏切换可能重写宽度或锚点，密度变化后不得使用旧像素。
            p.width=99;BaseHook.panel.after(event);p.gravity=0;BaseHook.insets.after(event);
            p.bottomMargin=99;BaseHook.insets.after(event);
            assert v.layouts==10 && p.width==-1 && p.gravity==(gravity==1?17:81);
            DisplayUtils.scale=4;BaseHook.panel.after(event);BaseHook.insets.after(event);
            assert v.layouts==11 && p.start==96 && p.end==96 && p.topMargin==37;
            assert p.bottomMargin==(gravity==1?0:128);
            var other=new View();controller.mParentPanel=other;BaseHook.panel.after(event);
            assert other.layouts==1 && other.params.leftMargin==96 && v.layouts==11;
        }
    }
    // 同时覆盖普通视图和弹窗，透明度包括全透明、半透明与不透明。
    static void checkBackgrounds(){
        String key="various_dialog_bg_blur";
        PrefsBridge.custom=true;PrefsBridge.corner=18;PrefsBridge.amount=60;
        for(boolean blur:new boolean[]{false,true}){
            Methods.roots=PrefsBridge.reads=0;
            PrefsBridge.frost=blur;
            for(int i=0;i<100;i++){
                int color=(i%4==0?0:i%4==1?57:i%4==2?128:255)<<24 | 0x2779b2;
                PrefsBridge.tint=color;
                View v=new View();
                Drawable result;
                if(i%2==0){
                    new BlurUtils(v,key);
                    assert v.observers.size()==1;
                    v.attach();
                    result=v.background;
                    v.detach();
                    assert v.background==null;
                    BaseHook.unload();
                    assert v.observers.isEmpty();
                }else{
                    v.attach();
                    result=BlurUtils.createPanelBackground(v,key);
                    assert v.observers.isEmpty();
                }
                assert result!=null && result.color==color && result.corner==54 && result.radius==(blur?60:0);
            }
            System.out.println("背景模糊 "+blur+"，100 次创建，读取配置 "+PrefsBridge.reads+" 次，查询窗口 "+Methods.roots+" 次");
            assert PrefsBridge.reads==500;
            assert Methods.roots==(blur?100:0);
        }
        // 旧调用方可以先绑定普通背景，再在下次挂载前切换为模糊。
        PrefsBridge.frost=false;
        View view=new View();
        BlurUtils style=new BlurUtils(view,key);
        style.setBlurEnable(true);
        view.attach();assert view.background.radius==60;
        view.detach();BaseHook.unload();assert view.observers.isEmpty();
    }
    static void checkModern(){
        BaseLoad.pkg="com.android.providers.downloads.ui";
        PrefsBridge.frost=false;PrefsBridge.corner=18;PrefsBridge.tint=0xff2779b2;
        for(Class<?> model:new Class<?>[]{BaseHook.NewPanel.class,BaseHook.Clipped.class,BaseHook.Mixed.class,BaseHook.Different.class}){
            BaseHook.model=model;BaseHook.selected=null;
            hook(0,true,false);
            String expected=model==BaseHook.Clipped.class?"determineCornerRadius":
                model==BaseHook.NewPanel.class?"setupView":"updateDialogPanel";
            assert BaseHook.panels==1 && expected.equals(BaseHook.selected);
            BaseHook.unload();
        }
        for(boolean attached:new boolean[]{false,true})
        for(boolean broken:new boolean[]{false,true})
        for(boolean foreign:new boolean[]{false,true}){
            BaseHook.model=BaseHook.Clipped.class;
            hook(1,true,false);
            assert BaseHook.panels==2 && BaseHook.insets!=null;
            var v=new miuix.appcompat.internal.widget.DialogParentPanel2();
            v.broken=broken;
            Drawable initial=v.background;
            var c=new BaseHook.Clipped();c.mParentPanel=v;
            var event=new HookParam(c);
            if(attached)v.attach();
            BaseHook.panel.after(event);
            if(!attached)v.attach();
            BaseHook.panel.after(event);
            assert v.background.color==0xff2779b2 && v.background.corner==54;
            assert v.observers.size()==1 && v.updates==1;
            assert v.sample()==(broken?109.5f:54f) && v.writes==(broken?0:1);
            v.hostSet(77.5f);BaseHook.panel.after(event);
            assert v.sample()==(broken?77.5f:54f);
            if(foreign)v.hostSet(88);
            if(attached)v.detach();
            BaseHook.unload();
            assert v.sample()==(foreign?88:77.5f)&&v.background==initial&&v.observers.isEmpty();
        }
        BaseHook.model=null;
    }
    // 新版材质延迟到面板挂载后绘制。通过模拟该顺序检查实色和模糊背景是否会被清空。
    static void checkMaterialRestart(){
        BaseLoad.pkg="com.android.settings";
        BaseHook.model=BaseHook.Clipped.class;
        hook(1,false,false);
        assert BaseHook.material==null;
        hook(0,false,true);
        assert BaseHook.material==null;
        PrefsBridge.tint=0xff2779b2;
        int count=0;
        for(boolean blur:new boolean[]{false,true})
        for(boolean later:new boolean[]{false,true})
        for(boolean foreign:new boolean[]{false,true})
        for(boolean modern:new boolean[]{false,true}){
            hook(0,true,false);
            PrefsBridge.frost=blur;
            View v=modern?new miuix.appcompat.internal.widget.DialogParentPanel2():new View();
            var c=new BaseHook.Clipped();c.mParentPanel=v;
            var event=new HookParam(c);
            var original=v.background;
            var callback=BaseHook.material;
            // 首次装配可能早于面板绑定。此时保留宿主效果，不能抢先创建背景。
            if(callback!=null)callback.after(event);
            assert v.observers.isEmpty() && v.updates==0;
            if(!later)v.attach();
            BaseHook.panel.after(event);
            if(later)v.attach();
            var own=v.background;
            if(foreign)v.setBackground(new Drawable());
            var current=v.background;
            int changes=v.updates;
            v.material=true;
            // 设置在启动后重新应用材质，后续任务会把当前背景设为透明。
            for(int i=0;i<100;i++)if(callback!=null)callback.after(event);
            if(modern && v.material)v.background.color=0;
            if(modern && !foreign){
                assert own.color==PrefsBridge.tint:"设置重新应用材质后底色丢失";
                assert !v.material && v.materialWrites==1;
            }else assert v.material && v.materialWrites==0;
            assert v.observers.size()==1 && v.updates==changes && v.background==current;
            if(later)v.detach();
            BaseHook.unload();
            if(callback!=null)callback.after(event);
            assert v.material && v.observers.isEmpty();
            assert v.background==(foreign?current:original);
            count++;
        }
        BaseHook.model=null;PrefsBridge.frost=false;
        System.out.println("启动后重新应用材质、外部背景和卸载 "+count+" 组通过");
    }
    static void checkMaterial(){
        BaseLoad.pkg="com.android.providers.downloads.ui";
        BaseHook.model=BaseHook.Clipped.class;
        PrefsBridge.tint=0xff2779b2;
        int count=0;
        for(boolean blur:new boolean[]{false,true})
        for(boolean active:new boolean[]{false,true})
        for(boolean modern:new boolean[]{false,true})
        for(boolean broken:new boolean[]{false,true})
        for(boolean attached:new boolean[]{false,true}){
            hook(0,true,false);
            PrefsBridge.frost=blur;
            View v=modern?new miuix.appcompat.internal.widget.DialogParentPanel2():new View();
            Drawable stock=v.background;
            v.material=active;v.brokenMaterial=broken;
            var c=new BaseHook.Clipped();c.mParentPanel=v;
            var event=new HookParam(c);
            if(attached)v.attach();
            BaseHook.panel.after(event);
            if(!attached)v.attach();
            BaseHook.panel.after(event);
            boolean switchOff=modern && active && !broken;
            // 原厂任务在此时重新检查面板，仍启用原厂材质时会把当前背景设为透明。
            if(modern && !broken && v.getPassWindowBlurEnabled())v.background.color=0;
            assert v.background.color==PrefsBridge.tint:"自定义背景被材质覆盖";
            assert v.material==(active && !switchOff) && v.materialWrites==(switchOff?1:0);
            if(switchOff){
                v.material=true;
                BaseHook.panel.after(event);
                assert !v.material && v.materialWrites==2;
            }
            if(attached)v.detach();
            BaseHook.unload();
            assert v.background==stock && v.material==active;
            assert v.materialWrites==(switchOff?3:0);
            count++;
        }
        PrefsBridge.frost=false;
        BaseHook.model=null;
        System.out.println("弹窗延迟材质、回调重入及还原 "+count+" 组通过");
    }
    public static void main(String[] argv){
        checkModern();
        checkMaterial();
        checkMaterialRestart();
        checkBackgrounds();
        BaseLoad.pkg="third.party";
        hook(0,true,false);assert BaseHook.panel==null;
        BaseLoad.pkg="com.android.settings";
        for(boolean integerOnly:new boolean[]{false,true})
        for(boolean legacy:new boolean[]{true,false})
        for(int gravity=0;gravity<=2;gravity++)
        for(boolean window:new boolean[]{true,false})
        for(boolean custom:new boolean[]{false,true})
        for(boolean frost:new boolean[]{false,true})
        for(boolean attached:new boolean[]{false,true}){
            Methods.integerOnly=integerOnly;
            Methods.floatCalls=Methods.integerCalls=0;
            BaseHook.legacy=legacy;Methods.roots=0;
            PrefsBridge.frost=frost;PrefsBridge.tint=frost?0xffffffff:0x8112aaff;
            PrefsBridge.corner=33;PrefsBridge.amount=79;
            hook(gravity,custom,window);
            assert (BaseHook.constructor!=null)==window;
            assert BaseHook.panels==((gravity==0)?(custom?1:0):2);
            if(BaseHook.panel==null)continue;
            assert BaseHook.setup==legacy;
            var controller=legacy?new BaseHook.Old():new BaseHook.Current();
            HookParam event=new HookParam(controller);
            BaseHook.panel.after(event);
            controller.mParentPanel="unexpected";BaseHook.panel.after(event);
            View v=new View();Drawable initial=v.background;controller.mParentPanel=v;
            if(attached)v.attach();
            BaseHook.panel.after(event);BaseHook.panel.after(event);
            assert v.layouts==(gravity==0?0:1);
            assert v.observers.size()==(custom?1:0);
            assert v.updates==(attached&&custom?1:0);
            if(!custom){assert v.background==initial;continue;}
            assert BaseHook.cleanups.size()==1;
            if(!attached)v.attach();
            assert v.updates==1&&v.background.corner==99&&v.background.color==PrefsBridge.tint;
            assert (v.background instanceof GradientDrawable)==!frost;
            assert v.background.radius==(frost?79:0)&&Methods.roots==(frost?1:0);
            assert Methods.floatCalls==(frost?1:0);
            assert Methods.integerCalls==(frost&&integerOnly?1:0);
            v.detach();assert v.background==initial;
            v.attach();assert v.updates==3;
            Drawable foreign=new Drawable();v.setBackground(foreign);
            v.detach();assert v.background==foreign;
            v.attach();assert v.background!=foreign;
            if(frost){
                Drawable direct=com.sevtinge.hyperceiler.libhook.utils.hookapi.blur.BlurUtils.createBlurDrawable(v,74,48,0xff16cb7d);
                assert direct!=null&&direct.corner==48&&direct.color==0xff16cb7d&&direct.radius==74;
                View rejected=new View();rejected.attach();Drawable original=rejected.background;
                controller.mParentPanel=rejected;Methods.failSetter=true;int old=Methods.integerCalls;
                BaseHook.panel.after(event);Methods.failSetter=false;
                assert rejected.background==original&&Methods.integerCalls==old+(integerOnly?1:0);
                View missing=new View();missing.attach();Drawable stock=missing.background;
                controller.mParentPanel=missing;Methods.fail=true;BaseHook.panel.after(event);
                assert missing.background==stock;Methods.fail=false;
                BaseHook.panel.after(event);assert missing.background!=stock;
                assert BaseHook.cleanups.size()==1;
            }
            Looper.worker=attached;BaseHook.unload();Looper.worker=false;
            if(attached){assert Handler.task!=null;Handler.task.run();Handler.task=null;}
            assert v.background==foreign&&v.observers.isEmpty();
            controller.mParentPanel=v;BaseHook.panel.after(event);assert v.background==foreign&&v.observers.isEmpty();
        }
        checkLayout();
        System.out.println("通过 192 组弹窗场景及位置、边距、方向和配置切换回归。");
    }
}
"""

def check(stubs):
    with tempfile.TemporaryDirectory() as tmp:
        files=[]
        for name,body in stubs.items():
            pkg,_,cls=name.rpartition('.')
            f=Path(tmp)/(cls+'.java')
            f.write_text(f'package {pkg};\n{body}\n',encoding='utf8')
            files.append(f)
        for name in ('app.Others.VariousSystemApps','rules.various.dialog.DialogCustom',
                     'rules.various.dialog.DialogPanelBackground','utils.hookapi.blur.BlurUtils'):
            files.append(JAVA/((BASE+name).replace('.','/')+'.java'))
        subprocess.run(['javac','--release','17','-encoding','UTF-8','-d',tmp,*files],check=True)
        subprocess.run(['java','-ea','-cp',tmp,BASE+'base.PanelTest'],check=True)

def main():
    check(STUBS)
    # 系统设置 37 只公开圆角写入方法。用同一组绑定、重入、宿主改写及还原用例验证。
    panel='miuix.appcompat.internal.widget.DialogParentPanel2'
    setter_only='\n'.join(line for line in STUBS[panel].splitlines() if 'getCornerRadius(' not in line)
    assert setter_only != STUBS[panel].rstrip() and 'setCornerRadius(' in setter_only
    check({**STUBS, panel:setter_only})

if __name__=='__main__':
    main()
