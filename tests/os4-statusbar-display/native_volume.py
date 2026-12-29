# SPDX-License-Identifier: AGPL-3.0-or-later
"""Run the native volume hook and the settings switch with local Java fixtures.

Pass optional dexdump extracts to verify the ROM's provider registration order.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import os, subprocess, sys
root=Path(__file__).resolve().parent
rules = root.parents[1] / "library/libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules/systemui"
settings = root.parents[1] / "library/core/src/main/java/com/sevtinge/hyperceiler/hooker/systemui/OtherSettings.java"
base='com.sevtinge.hyperceiler.libhook.'
ui='com.android.systemui.'
hook='io.github.lingqiqi5211.ezhooktool.xposed.'
stubs={
 hook+'common.HookParam':"""public class HookParam{
 public final Object[] args;public boolean skipped; public HookParam(Object...v){args=v;}
 public boolean isSkipped(){return skipped;}public Object[] getArgs(){return args;}public void setResult(Object r){assert r==null;skipped=true;}}""",
 hook+'java.IMethodHook':"""public interface IMethodHook{void before(io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam p);}""",
 base+'base.BaseHook':"""import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;
 public abstract class BaseHook{
   public static IMethodHook cb;public static String omit;
   public abstract void init();
   public void debugCallbackError(String name,Throwable t){throw new AssertionError(t);}
   public Class<?> findClassIfExists(String s){
     if(s.equals(omit))return null;
     try{return Class.forName(s);}catch(Exception e){throw new AssertionError(e);}}
   public void hookMethod(java.lang.reflect.Method m,IMethodHook hook){
     assert m.getName().equals("withPlugin");assert m.getParameterTypes()[0]==Class.class;cb=hook;}}""",
 ui+'plugins.VolumeDialog':'public interface VolumeDialog{}',
 ui+'volume.dialog.VolumeDialogPlugin':'public final class VolumeDialogPlugin implements com.android.systemui.plugins.VolumeDialog{}',
 ui+'statusbar.policy.ExtensionControllerImpl':"""public class ExtensionControllerImpl{
  public static class ExtensionBuilder{
   public void withPlugin(Class<?> cls){}public void withDefault(java.util.function.Supplier<?> d){}
  }}""",
 ui+'volume.VolumeDialogComponent':"""import com.android.systemui.statusbar.policy.*;
 import com.android.systemui.volume.dialog.*;
 import com.android.systemui.plugins.*;
 import io.github.lingqiqi5211.ezhooktool.xposed.common.*;
 import com.sevtinge.hyperceiler.libhook.base.*;
 import com.sevtinge.hyperceiler.libhook.rules.systemui.*;
 public final class VolumeDialogComponent{
  public VolumeDialogComponent(int a,int b,int c,int d,int e,int f,ExtensionControllerImpl ext,int zz,VolumeDialogPlugin p){
    var held=new HookParam(VolumeDialog.class){
      public boolean isSkipped(){return true;}
    };
    BaseHook.cb.before(held);assert !held.skipped;
    for(Class<?> x:new Class<?>[]{String.class,VolumeDialogPlugin.class,VolumeDialog.class,null}){
        var h=new HookParam(x);BaseHook.cb.before(h);assert h.skipped==(x==VolumeDialog.class);
    }
  }
  public static void main(String[] args){
    var rule=new NativeVolumeDialogOS4();
    for(var cl:new Class<?>[]{VolumeDialogComponent.class,VolumeDialog.class,VolumeDialogPlugin.class,ExtensionControllerImpl.ExtensionBuilder.class}){
      BaseHook.omit=cl.getName();rule.init();assert BaseHook.cb==null;
    }
    BaseHook.omit=null;rule.init();assert BaseHook.cb!=null;
    new VolumeDialogComponent(0,1,2,3,4,5,new ExtensionControllerImpl(),6,new VolumeDialogPlugin());
    var candidate=new HookParam(VolumeDialog.class);
    BaseHook.cb.before(candidate);assert !candidate.skipped;
    System.out.println("PASS missing classes, owner constructor, class identity, unrelated plugin and external caller");
  }
 }"""
}
# Compile the same listener and migration methods used by the preference screen.
source = settings.read_text(encoding="utf-8")
bind = source[source.index("        if (!isHyperOSVersion(4f)"):source.index("        mPower.setOnPreferenceChangeListener")]
migration = source[source.index("    private static ComponentName volumePlugin()"):source.index("    private Preference.OnPreferenceChangeListener generateListener")]
stubs["android.os.Build"] = "public class Build { public static class VERSION { public static int SDK_INT = 37; } }"
stubs["fixture.SwitchTest"] = """
public final class SwitchTest {
    record ComponentName(String pkg, String name) {}
    static class Preference {
        interface OnPreferenceChangeListener { boolean onPreferenceChange(Preference p, Object value); }
        OnPreferenceChangeListener listener;
        boolean checked;
        boolean isChecked() { return checked; }
        void setOnPreferenceChangeListener(OnPreferenceChangeListener listener) { this.listener = listener; }
        boolean change(boolean v) { return listener == null || listener.onPreferenceChange(this, v); }
    }
    static class PackageManager {
        static final int COMPONENT_ENABLED_STATE_DISABLED = 2;
        int state;
        int queries;
        int getComponentEnabledSetting(ComponentName plugin) {
            queries++;
            assert plugin.name.equals("miui.systemui.volume.VolumeDialogPlugin");
            if (state < 0) throw new SecurityException();
            return state;
        }
    }
    final Preference mVolume = new Preference();
    final PackageManager pm = new PackageManager();
    boolean os4 = true;
    int writes;
    boolean isHyperOSVersion(float v) { return os4 && v == 4f; }
    SwitchTest requireContext() { return this; }
    PackageManager getPackageManager() { return pm; }
    Preference.OnPreferenceChangeListener generateListener(ComponentName plugin) {
        return (p, v) -> { writes++; pm.state = Boolean.TRUE.equals(v) ? 2 : 1; return true; };
    }
    void bind() {
""" + bind + "    }" + migration + """
    public static void main(String[] args) {
        for (int state : new int[]{-1, 0, 1, 2, 3, 4}) {
            for (boolean enabled : new boolean[]{true, false}) {
                var test = new SwitchTest();
                test.pm.state = state;
                test.mVolume.checked = enabled;
                test.bind();
                assert test.pm.queries == 0 && test.writes == 0;
                if (!enabled) assert test.mVolume.change(true);
                assert test.mVolume.change(false);
                boolean legacy = enabled && state == PackageManager.COMPONENT_ENABLED_STATE_DISABLED;
                assert test.writes == (legacy ? 1 : 0);
                assert test.pm.state == (legacy ? 1 : state);
                assert test.mVolume.change(true) && test.mVolume.change(false);
                assert test.writes == (legacy ? 1 : 0);
            }
        }
        var old = new SwitchTest();
        old.os4 = false;
        old.bind();
        assert old.mVolume.change(true) && old.pm.state == 2;
        assert old.mVolume.change(false) && old.pm.state == 1;
        System.out.println("PASS 12 initial states, legacy opt-out, old ROM path and repeated toggles");
    }
}"""
with TemporaryDirectory() as work:
    tmp=Path(work)
    env=dict(os.environ,TMPDIR=work,JAVA_TOOL_OPTIONS=f"-Djava.io.tmpdir={work} -Duser.home={work} -XX:-UsePerfData")
    for name,impl in stubs.items():
        pkg,cl=name.rsplit('.',1)
        (tmp/(cl+'.java')).write_text('package '+pkg+';\n'+impl)
    subprocess.run(['javac','--release','17','-d',tmp,rules/'NativeVolumeDialogOS4.java',*tmp.glob('*.java')],env=env,check=True)
    subprocess.run(['java','-ea','-cp',tmp,ui+'volume.VolumeDialogComponent'],env=env,check=True)
    subprocess.run(['java','-ea','-cp',tmp,'fixture.SwitchTest'],env=env,check=True)
for n in sys.argv[1:]:
    s=Path(n).read_text(encoding='utf-8')
    focus=s[s.index('VolumeDialogComponent.<init>'):]
    assert 'Lcom/android/systemui/volume/dialog/VolumeDialogPlugin;)V' in focus
    assert focus.index('Lcom/android/systemui/plugins/VolumeDialog;')<focus.index('withPlugin:(Ljava/lang/Class;)V')<focus.index('withDefault:(Ljava/util/function/Supplier;)V')<focus.index('ExtensionBuilder;.build:')
    assert 'VolumeDialog;.destroy:()V' in s and 'VolumeDialog;.init:' in s
    print('PASS',n,'volume plugin and native provider order')
