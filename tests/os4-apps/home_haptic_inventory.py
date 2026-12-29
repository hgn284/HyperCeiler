# SPDX-License-Identifier: AGPL-3.0-or-later
"""主机核对最近任务效果目录和标准波形。可选参数为待检查的 HomeRecentsHapticOS4.java。"""
from pathlib import Path
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parents[2]
folder=root/'library/libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules/home/recent'
candidate=Path(sys.argv[1]) if len(sys.argv)>1 else folder/'HomeRecentsHapticOS4.java'
before=len(sys.argv)>2 and sys.argv[2]=='原版'
code=candidate.read_text('utf8')
method=code[code.index('    public static EffectInventory effectIds('):code.rindex('}')]
record=next(row for row in code.splitlines() if 'record EffectInventory(' in row)
fixture=r'''
import java.util.*;
import com.sevtinge.hyperceiler.libhook.rules.home.recent.HomeRecentsHapticPattern;
class Check {
    static class Context {
        Vibrator vibrator=new Vibrator();
        Vibrator getSystemService(Class<?> type) {return vibrator;}
    }
    public static class VibrationEffect {
        public static int EFFECT_CLICK=1,EFFECT_TICK=2,EFFECT_ALIAS=2,EFFECT_HIGH=3,EFFECT_LOW=4,EFFECT_VENDOR=987;
        public static int EFFECT_INVALID=-1,UNRELATED=44;
        public static String EFFECT_STRING="略过";
    }
    static class Vibrator {
        static final int VIBRATION_EFFECT_SUPPORT_YES=1, VIBRATION_EFFECT_SUPPORT_NO=2;
        boolean present=true;
        int calls=0, mode;
        boolean hasVibrator(){return present;}
        int[] areEffectsSupported(int... ids){
            ++calls;
            for (int id:ids) assert id>=0 && id!=44;
            if (ids.length>1){
                assert ids.length==5;
                if (mode==1) throw new IllegalArgumentException();
                if (mode==2) return new int[]{2,2};
                if (mode==3) return null;
                if (mode==4) throw new SecurityException();
            } else if (ids[0]==2 && mode==4) throw new SecurityException();
            return Arrays.stream(ids).map(i->i%3).toArray();
        }
    }
    static class HiddenApiBypass {
        static Object inventory;
        static Object invoke(Class<?> cls,Object obj,String name) throws ReflectiveOperationException {
            if (inventory==null) throw new NoSuchMethodException();
            return name.equals("getInfo") ? obj : inventory;
        }
    }
    static void verify(boolean old){
        var context=new Context();
        var vibrator=context.vibrator;
        int scenarios=0, queries=0;
        for (int hal=0;hal<3;hal++) for(int mode=0;mode<5;mode++){
            HiddenApiBypass.inventory=switch(hal){
                case 1 -> new int[]{-1,2,800};
                case 2 -> new android.util.SparseBooleanArray();
                default -> null;
            };
            var want=new TreeMap<Integer,Integer>();
            for (int i:new int[]{1,2,3,4,987}) if(i!=2||mode!=4)want.put(i,i%3);
            if(hal!=0) {
                want.put(800,hal==1?1:2);
                if(mode==4)want.put(2,1);
            }
            vibrator.calls=0;vibrator.mode=mode;
            var got=effectIds(context);
            assert got.ids().equals(want):hal+"/"+mode+" "+got.ids();
            assert got.complete()==(hal!=0);
            assert vibrator.calls==(old?6:mode==0?1:6):vibrator.calls;
            if(mode==0)queries+=vibrator.calls;
            ++scenarios;
        }
        vibrator.calls=0;vibrator.present=false;
        assert effectIds(context).ids().isEmpty() && vibrator.calls==0;
        context.vibrator=null;
        assert !effectIds(context).complete() && effectIds(context).ids().isEmpty();
        System.out.println("效果目录 "+(scenarios+2)+" 组，正常模式每次读取查询 "+queries/3+" 次。");
    }
    static void wave(){
        int cases=0;
        for (int type=0;type<4;type++)for(int count=1;count<=8;count++)
        for(int strength=10;strength<=100;strength++)for(boolean control:new boolean[]{false,true}){
            var p=HomeRecentsHapticPattern.create(type,strength,count,control);
            int pulses=type==3?2*count:count;
            int duration=new int[]{7,15,32,11}[type];
            int expected=control?Math.max(1,255*strength*new int[]{35,70,100,70}[type]/10000):-1;
            assert p.timings().length==pulses*2 && p.amplitudes().length==pulses*2;
            for(int j=0;j<pulses;j++){
                assert p.timings()[j*2]==(j==0?0:type==3&&j%2==1?42:24);
                assert p.timings()[j*2+1]==duration;
                assert p.amplitudes()[j*2]==0 && p.amplitudes()[j*2+1]==expected;
            }
            cases++;
        }
        System.out.println("标准波形 "+cases+" 组通过。");
    }
    public static void main(String[] args){ verify(args[0].equals("原版")); wave(); }
''' + record + '\n' + method + '\n}\n'
sparse=r'''package android.util;
public class SparseBooleanArray {
    public int size(){return 3;}
    public int keyAt(int i){return new int[]{-1,2,800}[i];}
    public boolean valueAt(int i){return i!=2;}
}'''
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name,body in [('Check.java',fixture),('SparseBooleanArray.java',sparse),
                      ('VibratorInfo.java','package android.os; public class VibratorInfo {}')]:
        (d/name).write_text(body,encoding='utf8')
    subprocess.run(['javac','--release','17','-encoding','UTF-8','-d',tmp,folder/'HomeRecentsHapticPattern.java',*d.glob('*.java')],check=True)
    subprocess.run(['java','-ea','-cp',tmp,'Check','原版' if before else '修改版'],check=True)
