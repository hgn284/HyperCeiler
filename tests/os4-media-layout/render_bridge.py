# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local-only Java host regression, no Android runtime needed."""
import subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
plugin=root.parents[1]/"library/libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules/systemui/controlcenter/media3"
if (root/'MediaRenderBridge.java').exists():plugin=root
assert (plugin/'MediaRenderBridge.java').is_file()
kotlin=(plugin/'MediaSeekBar.kt').read_text(encoding='utf8')
assert 'bridge.rendered(' in kotlin and 'bridge.detaching(' in kotlin and 'bridge.attached(' in kotlin
assert kotlin.index('hookMethod(bridge.render') < kotlin.index('hookMethod(bridge.attach')
assert kotlin.index('hookMethod(bridge.detach') < kotlin.index('hookMethod(bridge.attach')
assert 'if (bridge == null) initNcLegacyProgress()' in kotlin and 'initDynamicIsland()' in kotlin
pkg="com.android.systemui.statusbar.notification.mediacontrol"
app="com.sevtinge.hyperceiler.libhook.rules.systemui.controlcenter.media3"
vm="com.android.systemui.media.controls.ui.viewmodel"
mi="miuix.miuixbasewidget.widget"
source={
"android.os.Looper":"""
public class Looper {
    public static final Looper MAIN=new Looper();
    public static Looper mine=MAIN;
    public static Looper myLooper(){return mine;}
    public static Looper getMainLooper(){return MAIN;}
}""",
"android.widget.SeekBar":"""
public class SeekBar {
    public interface OnSeekBarChangeListener {void onProgressChanged(SeekBar bar,int value,boolean user);}
    public OnSeekBarChangeListener listener;
    public boolean enabled=true, pressed;
    public int max=100, progress=0, writes;
    public Object parent;
    public int visibility;
    public void setVisibility(int v){ visibility=v; }
    public int getVisibility(){return visibility;}
    public int getMax(){return max;}
    public int getProgress(){return progress;}
    public Object getParent(){return parent;}
    public boolean isPressed(){return pressed;}
    public boolean isEnabled(){return enabled;}
    public void setEnabled(boolean b){enabled=b;writes++;}
    public void setMax(int n){max=n;progress=Math.min(progress,max);writes++;}
    public void setProgress(int n){progress=Math.min(max,n);writes++;if(listener!=null)listener.onProgressChanged(this,progress,false);}
    public void setOnSeekBarChangeListener(OnSeekBarChangeListener l){listener=l;}
}""",
mi+".HyperProgressSeekBar":"""
public class HyperProgressSeekBar extends android.widget.SeekBar {
    public OnSeekBarChangeListener mOnSeekBarChangeListener;
}""",
vm+".SeekBarViewModel":"""
public class SeekBarViewModel {
    public static class SeekBarChangeListener implements android.widget.SeekBar.OnSeekBarChangeListener {
        public int userEvents;
        public void onProgressChanged(android.widget.SeekBar v,int n,boolean user){if(user) userEvents++;}
    }
}""",
pkg+".MiuiSeekBarRenderState":"""
public class MiuiSeekBarRenderState {
    public final boolean scrubbing;
    public MiuiSeekBarRenderState(boolean b){scrubbing=b;}
}""",
pkg+".MiuiMediaViewHolder":"""
import miuix.miuixbasewidget.widget.HyperProgressSeekBar;
public class MiuiMediaViewHolder {
    public HyperProgressSeekBar seekBar=new HyperProgressSeekBar();
    public android.widget.SeekBar replacement;
}""",
pkg+".MiuiMediaViewControllerImpl":"""
public class MiuiMediaViewControllerImpl {
    public MiuiMediaViewHolder holder;
    public boolean panelAnimating;
    public MiuiSeekBarRenderState seekBarRenderState;
    public void attach(MiuiMediaViewHolder h){holder=h;seekBarRenderState=null;}
    public void detach(){holder=null;seekBarRenderState=null;}
    public void onRenderState(MiuiSeekBarRenderState s){if(holder!=null&&!panelAnimating)seekBarRenderState=s;}
}""",
app+".BridgeTest":"""
import android.widget.SeekBar;
import android.os.Looper;
import com.android.systemui.media.controls.ui.viewmodel.SeekBarViewModel.SeekBarChangeListener;
import com.android.systemui.statusbar.notification.mediacontrol.*;
public class BridgeTest {
    static int create;
    static SeekBar resolve(Object h,boolean make){
        var holder=(MiuiMediaViewHolder)h;
        if (make && holder.replacement==null) {
            holder.replacement=new SeekBar();
            holder.replacement.parent=new Object();
            holder.seekBar.parent=null;
            create++;
        }
        return holder.replacement;
    }
    public static void main(String[] args){
        var c=new MiuiMediaViewControllerImpl();
        var h=new MiuiMediaViewHolder();
        var s=new MiuiSeekBarRenderState(false);
        var drag=new MiuiSeekBarRenderState(true);
        var nativeBar=h.seekBar;
        nativeBar.parent=new Object();nativeBar.visibility=8;
        nativeBar.max=600000;nativeBar.progress=350000;
        var b=MediaRenderBridge.probe(c.getClass(),BridgeTest::resolve);
        assert b!=null && MediaRenderBridge.probe(String.class,BridgeTest::resolve)==null;
        c.attach(h);b.attached(c,h);assert create==0;
        nativeBar.mOnSeekBarChangeListener=(v,n,u)->{};
        b.attached(c,h);assert create==0;
        var cb=new SeekBarChangeListener();
        nativeBar.mOnSeekBarChangeListener=cb;
        Looper.mine=null;b.attached(c,h);assert create==0;
        Looper.mine=Looper.MAIN;b.attached(c,new MiuiMediaViewHolder());assert create==0;
        b.attached(c,h);var to=h.replacement;
        assert to.visibility==8 && to.listener==cb && to.max==600000 && to.progress==350000;
        int writes=to.writes;
        b.attached(c,h);assert create==1 && to.writes==writes;
        nativeBar.progress=400000;c.panelAnimating=true;c.onRenderState(s);b.rendered(c,s);
        assert to.writes==writes;
        c.panelAnimating=false;c.onRenderState(s);b.rendered(c,drag);assert to.writes==writes;
        b.rendered(c,s);assert to.progress==400000;
        nativeBar.progress=450000;c.onRenderState(drag);b.rendered(c,drag);assert to.progress==400000;
        to.pressed=true;c.onRenderState(s);b.rendered(c,s);assert to.progress==400000;
        to.pressed=false;b.rendered(c,s);assert to.progress==450000;
        nativeBar.enabled=false;nativeBar.progress=0;b.rendered(c,s);
        assert !to.enabled && to.progress==0 && cb.userEvents==0;
        to.listener.onProgressChanged(to,5000,true);assert cb.userEvents==1;
        b.detaching(c);c.detach();assert to.listener==null;
        b.rendered(c,s);b.detaching(c);assert create==1;
        var h2=new MiuiMediaViewHolder();h2.seekBar.mOnSeekBarChangeListener=cb;
        c.attach(h2);b.attached(c,h2);assert create==2 && h2.replacement.listener==cb;
        h2.seekBar.progress=77;h2.replacement.parent=null;c.onRenderState(s);b.rendered(c,s);
        assert h2.replacement.progress==0 && to.progress==0;
        System.out.println("PASS current holder, native-listener identity, lifecycle, disabled, drag, stale, detached, repeat, rebuild");
    }
}"""
}
with tempfile.TemporaryDirectory() as tmp:
    files=[str(plugin/'MediaRenderBridge.java')]
    for fqcn,body in source.items():
        package,_,name=fqcn.rpartition('.')
        path=Path(tmp)/(name+'.java')
        path.write_text('package '+package+';\n'+body)
        files.append(str(path))
    subprocess.run(['javac','-J-XX:-UsePerfData','-J-Djava.io.tmpdir='+tmp,'--release','17','-d',tmp,*files],check=True)
    subprocess.run(['java','-XX:-UsePerfData','-Djava.io.tmpdir='+tmp,'-ea','-cp',tmp,app+'.BridgeTest'],check=True)
