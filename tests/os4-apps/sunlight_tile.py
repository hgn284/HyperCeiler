# SPDX-License-Identifier: AGPL-3.0-or-later
"""JDK 17+。只用内存模拟设置、背光文件和命令，不访问设备或启动外壳。"""
from pathlib import Path
import argparse
import subprocess
import tempfile

HC = 'com.sevtinge.hyperceiler'
BASE = HC + '.libhook.appbase.systemui'
PKG = HC + '.libhook.rules.systemui.controlcenter.tiles'
TARGET = Path(__file__).resolve().parents[2] / 'library/libhook/src/main/java' / PKG.replace('.', '/') / 'SunlightModeTile.java'
STUBS = {
    'android.os.Build': 'public class Build { public static class VERSION { public static int SDK_INT=36; } }',
    HC + '.libhook.utils.api.DeviceHelper': '''public class DeviceHelper {
        public static class System {
            public static boolean os4;
            public static boolean isHyperOSVersion(float value){return os4 && value==4f;}
        }
    }''',
    'androidx.annotation.NonNull': 'public @interface NonNull {}',
    'androidx.annotation.Nullable': 'public @interface Nullable {}',
    'android.net.Uri': 'public record Uri(String key) {}',
    'android.os.Handler': 'public class Handler { public Handler(Object looper) {} public static boolean defer; public static Runnable task; public boolean postDelayed(Runnable r,long ms){if(defer)task=r;else r.run();return true;} }',
    'android.database.ContentObserver': '''public class ContentObserver {
        public ContentObserver(android.os.Handler handler){}
        public void onChange(boolean self, android.net.Uri uri){}
    }''',
    'android.content.ComponentName': 'public record ComponentName(String pkg,String cls) {}',
    'android.content.IntentFilter': 'public record IntentFilter(String action) {}',
    'android.content.Intent': '''public record Intent(String action) {
        public static final String ACTION_SCREEN_OFF="off", ACTION_MAIN="main";
        public static final int FLAG_ACTIVITY_NEW_TASK=1, FLAG_ACTIVITY_RESET_TASK_IF_NEEDED=2;
        public String getAction(){return action;}
        public void setFlags(int value){}
        public void setComponent(ComponentName name){}
    }''',
    'android.content.BroadcastReceiver': 'public abstract class BroadcastReceiver {public abstract void onReceive(Context c,Intent i);}',
    'android.content.Context': '''public class Context {
        public static final int RECEIVER_EXPORTED=2;
        public BroadcastReceiver receiver;
        public Context getContentResolver(){return this;}
        public Object getMainLooper(){return this;}
        public final java.util.Map<String,Integer> values=new java.util.HashMap<>();
        public final java.util.Set<String> watched=new java.util.HashSet<>();
        public String fail="";
        public void registerContentObserver(android.net.Uri uri,boolean sub,Object observer){watched.add(uri.key());}
        public void unregisterContentObserver(Object observer){watched.clear();}
        public void registerReceiver(BroadcastReceiver r,IntentFilter f,int flags){assert receiver==null;receiver=r;}
        public void unregisterReceiver(BroadcastReceiver r){assert r==receiver;receiver=null;}
        public void off(){receiver.onReceive(this,new Intent(Intent.ACTION_SCREEN_OFF));}
    }''',
    'android.provider.Settings': '''import android.content.Context;
        public class Settings {
            public static class SettingNotFoundException extends Exception{}
            public static class System {
                public static int getInt(Context c,String k,int d){return c.values.getOrDefault(k,d);}
                public static int getInt(Context c,String k)throws SettingNotFoundException{
                    if(!c.values.containsKey(k))throw new SettingNotFoundException();return c.values.get(k);
                }
                public static boolean putInt(Context c,String k,int v){
                    if(c.fail.equals(k))return false;c.values.put(k,v);return true;
                }
                public static String getString(Context c,String k){
                    Integer value=c.values.get(k);
                    return value==null?null:value.toString();
                }
                public static boolean putString(Context c,String k,String v){
                    if(c.fail.equals(k))return false;
                    if(v==null)c.values.remove(k);
                    else c.values.put(k,Integer.parseInt(v));
                    return true;
                }
                public static android.net.Uri getUriFor(String k){return new android.net.Uri(k);}
            }
        }''',
    HC + '.common.log.XposedLog': '''public class XposedLog {
        public static void d(String t,String m){} public static void w(String t,String m){}
        public static void e(String t,String m,Throwable x){}
    }''',
    HC + '.common.utils.PrefsBridge': '''public class PrefsBridge {
        public static int high,normal,write=1,reads;
        public static int getStringAsInt(String k,int d){
            reads++;return k.endsWith("_high")?high:k.endsWith("_write")?write:normal;
        }
        public static int custom=2791; public static int getInt(String k,int d){reads++;return custom;}
    }''',
    HC + '.common.utils.ShellUtils': '''import test.File;
        public class ShellUtils {
            public static int calls,attempts;
            public static boolean silentWrite;
            public static String rootExecCmd(String cmd){
                calls++;
                if(cmd.startsWith("cat "))return File.bad?"":Integer.toString(File.value);
                if(cmd.startsWith("echo ")){
                    attempts++;
                    if(File.badWrite)return "写入失败";
                    if(silentWrite)return "";
                    File.value=Integer.parseInt(cmd.split(" ")[1]);return "";
                }
                throw new AssertionError("不允许其他命令");
            }
        }''',
    'test.File': '''public record File(String path){
        public static boolean primary=true, readable=true, writable=true, bad, badWrite;
        public static int value=137, probes, reads, writes;
        public static String last;
        public boolean exists(){probes++;return primary||path.endsWith("/brightness");}
        public boolean canRead(){probes++;return readable;}
        public boolean canWrite(){probes++;return writable;}
        public String getPath(){return path;}
    }''',
    'test.FileReader': '''public class FileReader extends java.io.StringReader{
        public FileReader(String path){super(File.bad?"":Integer.toString(File.value));File.reads++;}
    }''',
    'test.FileWriter': '''public class FileWriter extends java.io.StringWriter{
        public FileWriter(String path,boolean append)throws java.io.IOException{
            if(File.badWrite)throw new java.io.IOException(); File.last=path;
        }
        public void close(){File.value=Math.min(4095,Integer.parseInt(toString()));File.writes++;}
    }''',
    HC + '.libhook.R': '''public class R {
        public static class string{public static int tiles_sunshine_mode;}
        public static class drawable{public static int baseline_wb_sunny_24;}
    }''',
    BASE + '.TileConfig': '''public class TileConfig {
        public static class Builder {
            public Builder setTileClass(Object c){return this;}
            public Builder setTileName(String name){return this;}
            public Builder setTileProvider(String name){return this;}
            public Builder setLabelResId(int id){return this;}
            public Builder setIcons(int a,int b){return this;}
            public TileConfig build(){return new TileConfig();}
        }
    }''',
    BASE + '.TileState': 'public record TileState(boolean enabled) {}',
    BASE + '.TileContext': '''public class TileContext extends android.content.Context {
        java.util.Map<String,Object> map=new java.util.HashMap<>();
        public TileContext getContext(){return this;}
        public Object getTileInstance(){return this;}
        public void setAdditionalField(String k,Object v){map.put(k,v);}
        public void removeAdditionalField(String k){map.remove(k);}
        @SuppressWarnings("unchecked") public <T>T getAdditionalField(String k){return (T)map.get(k);}
        public void refreshState(){}
    }''',
    BASE + '.TileUtils': '''public abstract class TileUtils {
        protected static final String TAG="样本";
        public void init(){}
        public static void registerReceiverHotReloadCleanup(Object c,Object r){}
        public static void registerContentObserverHotReloadCleanup(Object c,Object r){}
        protected Object findClassIfExists(String k){return null;}
        protected abstract TileConfig onCreateTileConfig();
        protected abstract boolean onCheckAvailable(TileContext c);
        protected abstract void onTileClick(TileContext c);
        protected abstract android.content.Intent onGetLongClickIntent(TileContext c);
        protected abstract void onListeningChanged(TileContext c,boolean on);
        protected abstract TileState onUpdateState(TileContext c);
    }''',
    PKG + '.Check': '''import test.File;
        import com.sevtinge.hyperceiler.common.utils.*;
        import com.sevtinge.hyperceiler.libhook.appbase.systemui.TileContext;
        public class Check {
            static final String SUN="sunlight_mode", BRIGHT="screen_brightness",
                ENABLE=BRIGHT+"_enable", AUTO=BRIGHT+"_mode", CUSTOM=BRIGHT+"_custom_mode";
            static SunlightModeTile tile;
            static TileContext c;
            static void init(int high,int normal){
                File.probes=File.reads=File.writes=ShellUtils.calls=PrefsBridge.reads=0;
                PrefsBridge.high=high; PrefsBridge.normal=normal;
                tile=new SunlightModeTile();c=new TileContext();tile.init();
                assert ShellUtils.calls==0;
                if(high==3||high==1||high==0&&normal==1)assert File.probes==0;
            }
            static void click(){tile.onTileClick(c);}
            static boolean active(){return tile.onUpdateState(c).enabled();}
            static void checkCustomRestore(){
                var failures=new java.util.ArrayList<String>();
                for(Integer initial:new Integer[]{1,null,0}){
                    for(String action:new String[]{"手动关闭","息屏","写入无效"}){
                        File.value=96;
                        File.bad=File.badWrite=false;
                        ShellUtils.attempts=0;
                        ShellUtils.silentWrite="写入无效".equals(action);
                        init(3,2);
                        c.values.put(AUTO,1);
                        if(initial!=null)c.values.put(CUSTOM,initial);
                        var before=java.util.Map.copyOf(c.values);
                        click();
                        assert ShellUtils.attempts>0:"未触发自定义亮度写入";
                        if(!ShellUtils.silentWrite){
                            assert active()&&File.value==2791&&c.values.get(AUTO)==0&&c.receiver!=null;
                            if("息屏".equals(action))c.off();
                            else click();
                        }
                        boolean enabled=active();
                        if(enabled||File.value!=96||c.receiver!=null||!c.values.equals(before)){
                            failures.add(action+"，自定义模式原值="+initial+"，磁贴开启="+enabled
                                +"，背光="+File.value+"，结束设置="+c.values);
                        }
                        ShellUtils.silentWrite=false;
                    }
                }
                assert failures.isEmpty():failures;
            }
            public static void main(String[] args){
                for(int high:new int[]{0,1}){
                    init(high,high==1?2:1);c.values.put(SUN,0);
                    tile.onListeningChanged(c,true);assert c.watched.equals(java.util.Set.of(SUN));
                    click();assert active();click();assert !active();
                    tile.onListeningChanged(c,false);
                    assert c.values.equals(java.util.Map.of(SUN,0))&&c.watched.isEmpty();
                    assert File.reads==0&&File.writes==0&&ShellUtils.calls==0&&c.receiver==null;
                }
                init(0,1);click();assert c.values.isEmpty()&&!active();
                for(int path:new int[]{1,2}){
                    PrefsBridge.write=path;
                    for(boolean exists:new boolean[]{true,false}){
                        File.primary=exists;File.value=0;init(0,2);
                        click();assert active()&&File.value==4095;
                        assert File.last.endsWith(path==1&&exists?"brightness_clone":"/brightness");
                        int reads=File.reads;click();assert !active()&&File.value==0&&c.receiver==null;
                        assert reads==File.reads;
                        click();c.off();assert !active()&&File.value==0&&c.receiver==null;
                    }
                }
                PrefsBridge.write=1;File.primary=true;
                for(int failure=0;failure<4;failure++){
                    File.readable=failure!=0;File.writable=failure!=1;
                    File.bad=failure==2;File.badWrite=failure==3;
                    init(2,1);c.values.put(BRIGHT,49);c.values.put(AUTO,1);
                    click();assert active()&&c.values.get(BRIGHT)==Integer.MAX_VALUE&&c.values.get(AUTO)==0;
                    c.off();assert !active()&&c.values.get(BRIGHT)==49&&c.values.get(AUTO)==1;
                    assert c.values.get(ENABLE)==0&&File.writes==0&&ShellUtils.calls==0;
                    click();click();assert !active()&&c.values.get(BRIGHT)==49;
                }
                File.badWrite=false;File.writable=false;
                init(0,2);click();assert c.values.isEmpty()&&c.receiver==null;
                c.values.put(BRIGHT,41);c.fail=ENABLE;click();
                assert c.values.get(BRIGHT)==41&&c.receiver==null&&!active();
                init(0,2);c.values.put(BRIGHT,0);c.values.put(AUTO,0);c.values.put(CUSTOM,1);
                click();c.off();assert c.values.get(BRIGHT)==0&&c.values.get(AUTO)==0;
                File.writable=true;File.value=96;init(3,2);c.values.put(AUTO,1);
                click();assert File.value==2791&&active();int calls=ShellUtils.calls;
                click();assert File.value==96&&ShellUtils.calls==calls+2&&!active();
                click();ShellUtils.silentWrite=true;click();
                assert active()&&File.value==2791&&c.receiver!=null;
                ShellUtils.silentWrite=false;c.off();
                assert !active()&&File.value==96&&c.receiver==null&&c.values.get(AUTO)==1;
                click();File.bad=true;assert active();File.bad=false;c.off();
                assert !active()&&File.value==96&&c.values.get(AUTO)==1&&c.receiver==null;
                click();File.value=714;assert !active()&&File.value==714&&c.receiver==null;
                File.bad=true;click();assert !active()&&c.receiver==null&&!c.values.containsKey(BRIGHT);
                File.bad=false;File.badWrite=true;click();assert !active()&&File.value==714;
                assert File.reads==0&&File.writes==0&&!c.values.containsKey(BRIGHT);
                checkCustomRestore();
                android.os.Build.VERSION.SDK_INT=37;
                com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.System.os4=true;
                File.badWrite=false;
                for(int saved:new int[]{-1,0,1,48,96,255,256,2048,4095}){
                    for(int auto:new int[]{0,1}){
                        PrefsBridge.custom=saved;
                        init(3,0);c.values.put(BRIGHT,2);c.values.put(AUTO,auto);
                        var before=java.util.Map.copyOf(c.values);
                        int target=saved>=1&&saved<=255?saved:128;
                        click();assert active()&&c.values.get(BRIGHT)==target&&c.values.get(AUTO)==0;
                        click();assert !active()&&c.values.equals(before)&&c.receiver==null;
                        click();c.off();assert !active()&&c.values.equals(before)&&c.receiver==null;
                        click();c.values.put(BRIGHT,12);assert !active()&&c.values.get(BRIGHT)==12;
                        assert c.receiver==null&&c.values.get(AUTO)==auto&&ShellUtils.calls==0&&File.writes==0;
                    }
                }
                PrefsBridge.custom=48;init(3,0);c.values.put(BRIGHT,2);c.values.put(AUTO,1);
                c.fail=BRIGHT;click();assert !active()&&c.values.get(AUTO)==1&&c.receiver==null;
                c.fail=AUTO;click();assert !active()&&c.values.get(BRIGHT)==2&&c.receiver==null;
                // 模拟上一档尚未执行时息屏、连点或拖动，旧回调不得重新开启。
                android.os.Handler.defer=true;
                for(int action=0;action<3;action++){
                    init(3,0);c.values.put(BRIGHT,2);c.values.put(AUTO,1);
                    click();var pending=android.os.Handler.task;
                    assert c.values.get(BRIGHT)==2&&c.values.get(AUTO)==0;
                    if(action==0)c.off();else if(action==1)click();else c.values.put(BRIGHT,19);
                    pending.run();
                    assert !active()&&c.receiver==null&&c.values.get(AUTO)==1&&c.values.get(BRIGHT)==(action==2?19:2);
                }
                System.out.println("澎湃 OS 4 亮度、自定义档、两条背光路径、权限回退、手动关闭、息屏及静默写入失败恢复通过");
            }
        }''',
}


def run(target, stubs=STUBS):
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for key, body in stubs.items():
            pkg, name = key.rsplit('.', 1)
            path = Path(tmp, name + '.java')
            path.write_text('package ' + pkg + ';\n' + body, encoding='utf-8')
            files.append(path)
        # 仅替换三个文件类型的导入。系统设置与命令封装均由上面的内存样本接收。
        code = target.read_text('utf-8').replace('import java.io.File', 'import test.File')
        path = Path(tmp, 'SunlightModeTile.java')
        path.write_text(code, encoding='utf-8')
        subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', '-d', tmp, *files, path], check=True)
        subprocess.run(['java', '-ea', '-cp', tmp, PKG + '.Check'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('file', nargs='?', type=Path, default=TARGET)
    run(parser.parse_args().file)
