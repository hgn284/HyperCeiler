#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exercise the real handle hook with synthetic layouts on a host JVM."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / 'library/libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules/systemui/navigation/HandleLineCustom.java'
BASE = 'com.sevtinge.hyperceiler.libhook'
API = 'io.github.lingqiqi5211.ezhooktool.xposed'


def test(work):
    def write(name, body):
        package, cls = name.rsplit('.', 1)
        path = work / package.replace('.', '/') / (cls + '.java')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('package ' + package + ';\n' + body, encoding='utf8')

    write('android.graphics.RectF', """
public class RectF {
    public float top, bottom, left, right;
    public RectF(float t, float b){left=10;right=470;top=t;bottom=b;}
    public float width(){return right-left;}
    public float height(){return bottom-top;}
    public boolean isEmpty(){return left>=right || top>=bottom;}
    public void offset(float x,float y){left+=x;right+=x;top+=y;bottom+=y;}
}
""")
    write('android.view.View', 'public class View { public int getHeight(){return 33;} }')
    write(BASE + '.utils.api.DeviceHelper', """
public class DeviceHelper {
    public static class System {
        public static boolean active;
        public static boolean isHyperOSVersion(float v){return active && v==4f;}
    }
}
""")
    write('com.sevtinge.hyperceiler.common.log.XposedLog',
          'public class XposedLog { public static void w(Object... args){} }')
    write('com.sevtinge.hyperceiler.common.utils.PrefsBridge', """
public class PrefsBridge { public static int getInt(String key,int fallback){return fallback;} }
""")
    write(API + '.common.HookParam', """
public record HookParam(Object owner, boolean dirty) {
    public Object[] getArgs(){return new Object[]{dirty};}
    public Object getThisObject(){return owner;}
}
""")
    write(API + '.java.IMethodHook', """
public interface IMethodHook {
    void after(io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam param);
}
""")
    write(BASE + '.base.BaseHook', """
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;
public abstract class BaseHook {
    protected static final String TAG="test";
    public abstract void init();
    public static Class<?> candidate;
    public static IMethodHook hook;
    public static int replacements;
    public String getPackageName(){return "com.android.systemui";}
    protected void setDensityReplacement(String p,String k,String n,float v){
        assert n.equals("navigation_handle_radius") && v==1.85f;
        replacements++;
    }
    protected void setObjectReplacement(String p,String k,String n,Object v){replacements++;}
    public static Class<?> findClassIfExists(String n){
        assert n.equals("com.android.systemui.navigationbar.gestural.NavigationHandle");
        return candidate;
    }
    public static void hookMethod(java.lang.reflect.Method m, IMethodHook h){
        assert hook==null && m.getName().equals("computePillGeometry");
        hook=h;
    }
}
""")
    package = BASE + '.rules.systemui.navigation'
    write(package + '.Check', """
import android.graphics.RectF;
import android.view.View;
import com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper;
import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;

public class Check {
    static class Handle extends View {
        private final RectF mLastPillRect=new RectF(-14.4f,8.48f);
        private void computePillGeometry(boolean dirty){}
    }
    static class WrongField extends View {
        private Object mLastPillRect;
        private void computePillGeometry(boolean dirty){}
    }
    static class Shared extends View {
        private static RectF mLastPillRect;
        private void computePillGeometry(boolean dirty){}
    }
    static void init(boolean os4,Class<?> type,boolean expected){
        DeviceHelper.System.active=os4;
        BaseHook.candidate=type;
        BaseHook.hook=null;
        BaseHook.replacements=0;
        new HandleLineCustom().init();
        assert BaseHook.replacements==3 && (BaseHook.hook!=null)==expected;
    }
    static void near(float actual,float expected){assert Math.abs(actual-expected)<.001f;}
    static void check(float top,float bottom,int h,float expected){
        RectF box=new RectF(top,bottom);
        for(int i=0;i<2;i++){
            HandleLineCustom.fitPill(box,h);
            near(box.top,expected);
            near(box.height(),bottom-top);
            assert box.left==10 && box.right==470;
        }
    }
    public static void main(String[] args){
        init(false,Handle.class,false);
        for(Class<?> type:new Class<?>[]{null, Object.class, View.class, WrongField.class, Shared.class})
            init(true,type,false);
        init(true,Handle.class,true);
        Handle view=new Handle();
        BaseHook.hook.after(new HookParam(view,false));
        near(view.mLastPillRect.top,-14.4f);
        BaseHook.hook.after(new HookParam(view,true));
        near(view.mLastPillRect.top,5.06f);
        near(view.mLastPillRect.bottom,27.94f);
        // Vary density, available height and radius independently.
        for(int dpi:new int[]{320,420,480,523,560,640})
            for(int dp:new int[]{8,10,14,20})
                for(int hundredths:new int[]{0,50,185,350,500}){
                    float scale=dpi/160f,d=scale*hundredths/50;
                    int h=Math.round(dp*scale);
                    float b=h-7.5f*scale, t=b-d;
                    check(t,b,h,t<0 && d<=h ? (h-d)/2:t);
                }
        check(-3,9,0,-3);
        check(-5,-5,33,-5);
        check(-4,34,33,-4);
        check(0,12,33,0);
        HandleLineCustom.fitPill(null,33);
        System.out.println("PASS handle geometry, 120 dimension combinations, callback, fallback and idempotence");
    }
}
""")
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', '-d', work,
                    HOOK, *sorted(work.rglob('*.java'))], check=True)
    subprocess.run(['java', '-ea', '-cp', work, package + '.Check'], check=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as directory:
        test(Path(directory))
