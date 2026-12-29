/* SPDX-License-Identifier: AGPL-3.0-or-later */
package com.sevtinge.hyperceiler.libhook.rules.home.recent;

import android.annotation.SuppressLint;
import android.content.Context;
import android.os.VibrationAttributes;
import android.os.VibrationEffect;
import android.os.Vibrator;
import com.sevtinge.hyperceiler.libhook.provider.HomeRecentsHapticPrefs;
import org.lsposed.hiddenapibypass.HiddenApiBypass;

import com.sevtinge.hyperceiler.common.log.ModuleLog;

/** Invoked by an authenticated feedback endpoint, never on the Flutter UI isolate. */
public final class HomeRecentsHapticOS4 {
    private HomeRecentsHapticOS4() {}
    private static volatile Vibrator vibrator;
    private static int reported;

    @SuppressLint("MissingPermission")
    public static boolean perform(Context context,int type,int strength,int count) {
        return perform(context,new HomeRecentsHapticPrefs.Profile(true,true,type,strength),count);
    }
    @SuppressLint("MissingPermission")
    public static boolean perform(Context context,HomeRecentsHapticPrefs.Profile profile,int count) {
        try {
            var effect=waveform(context,profile,count);
            if(effect==null)return false;
            vibrator.vibrate(effect,VibrationAttributes.createForUsage(VibrationAttributes.USAGE_TOUCH));
            return true;
        } catch(RuntimeException error){
            if(reported++<3)ModuleLog.w("HyperCeiler.HomeLayout","recents card vibration unavailable",error);
            return false;
        }
    }

    public static VibrationEffect waveform(Context context,int type,int strength,int count) {
        return waveform(context,new HomeRecentsHapticPrefs.Profile(true,true,type,strength),count);
    }
    public static VibrationEffect waveform(Context context,HomeRecentsHapticPrefs.Profile profile,int count) {
        if(vibrator==null)vibrator=context.getSystemService(Vibrator.class);
        if(vibrator==null||!vibrator.hasVibrator())return null;
        if(profile.custom()) {
            if(count<1||count>8||profile.effectId()<0)return null;
            // No substitute waveform: an unsupported vendor ID must not play a different touch.
            try {
                if(vibrator.areEffectsSupported(profile.effectId())[0]==Vibrator.VIBRATION_EFFECT_SUPPORT_NO)return null;
                var effect=(VibrationEffect)HiddenApiBypass.invoke(VibrationEffect.class,null,"get",profile.effectId(),false);
                int strength=profile.strength()<35?0:profile.strength()<70?1:2;
                effect=(VibrationEffect)HiddenApiBypass.invoke(VibrationEffect.class,effect,"applyEffectStrength",strength);
                var composition=VibrationEffect.startComposition();
                for(int i=0;i<count;++i) {
                    if(i>0)HiddenApiBypass.invoke(VibrationEffect.Composition.class,composition,"addEffect",
                        VibrationEffect.createWaveform(new long[]{24},new int[]{0},-1));
                    HiddenApiBypass.invoke(VibrationEffect.Composition.class,composition,"addEffect",effect);
                }
                return composition.compose();
            } catch(ReflectiveOperationException|RuntimeException unsupported){return null;}
        }
        var pattern=HomeRecentsHapticPattern.create(profile.type(),profile.strength(),count,vibrator.hasAmplitudeControl());
        return VibrationEffect.createWaveform(pattern.timings(),pattern.amplitudes(),-1);
    }

    /** Enumerate the HAL's actual effect inventory; public constants supplement unknown inventories. */
    public record EffectInventory(java.util.SortedMap<Integer,Integer> ids,boolean complete) { }
    /** Use the current framework's names for vendor IDs; never invent vendor meanings. */
    public static String effectName(int id) {
        try {
            Object name=HiddenApiBypass.invoke(VibrationEffect.class,null,"effectIdToString",id);
            if(name instanceof String text&&!text.isBlank()&&!text.equals(String.valueOf(id)))return text;
        } catch(ReflectiveOperationException|RuntimeException unavailable) { }
        return null;
    }
    public static EffectInventory effectIds(Context context) {
        var result=new java.util.TreeMap<Integer,Integer>();
        boolean complete=false;
        var device=context.getSystemService(Vibrator.class);
        if(device==null||!device.hasVibrator())return new EffectInventory(result,false);
        try {
            Object info=HiddenApiBypass.invoke(Vibrator.class,device,"getInfo");
            Object ids=HiddenApiBypass.invoke(Class.forName("android.os.VibratorInfo"),info,"getSupportedEffects");
            complete=ids instanceof int[]||ids instanceof android.util.SparseBooleanArray;
            if(ids instanceof int[] values)for(int id:values)if(id>=0)result.put(id,Vibrator.VIBRATION_EFFECT_SUPPORT_YES);
            if(ids instanceof android.util.SparseBooleanArray values)for(int i=0;i<values.size();++i)
                if(values.keyAt(i)>=0)result.put(values.keyAt(i),values.valueAt(i)?Vibrator.VIBRATION_EFFECT_SUPPORT_YES:Vibrator.VIBRATION_EFFECT_SUPPORT_NO);
        } catch(ReflectiveOperationException|RuntimeException unavailable) { }
        // 系统常量中可能有同一效果的多个别名。一次收集、去重后查询，保留厂商专有条目。
        var publicIds=new java.util.LinkedHashSet<Integer>();
        for(var field:VibrationEffect.class.getFields())try {
            if(field.getName().startsWith("EFFECT_")&&field.getType()==int.class) {
                int id=field.getInt(null);
                if(id>=0)publicIds.add(id);
            }
        } catch(ReflectiveOperationException|RuntimeException ignored) { }
        if(!publicIds.isEmpty())mergePublicEffects(device,publicIds,result);
        return new EffectInventory(result,complete);
    }

    private static void mergePublicEffects(Vibrator device,java.util.Set<Integer> publicIds,
                                           java.util.Map<Integer,Integer> result) {
        int[] ids=new int[publicIds.size()];
        int index=0;
        for(int id:publicIds)ids[index++]=id;
        try {
            int[] support=device.areEffectsSupported(ids);
            if(support!=null&&support.length==ids.length) {
                for(int i=0;i<ids.length;i++)result.put(ids[i],support[i]);
                return;
            }
        } catch(RuntimeException ignored) {
            // 某些设备只接受单个效果编号，继续逐项核对。
        }
        for(int id:ids)try {
            result.put(id,device.areEffectsSupported(id)[0]);
        } catch(RuntimeException ignored) {
            // 单项查询失败时保留系统已提供的状态，不影响其他效果。
        }
    }
}
