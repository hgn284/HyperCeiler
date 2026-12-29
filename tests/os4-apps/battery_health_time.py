# SPDX-License-Identifier: AGPL-3.0-or-later
"""在主机上直接执行电池健康、充电状态和时间渲染函数，校验未知值与调用次数。"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
source = Path(sys.argv[1]) if len(sys.argv)>1 else root/'library/libhook/src/main/java/com/sevtinge/hyperceiler/libhook/rules/securitycenter/battery/MoreBatteryInfoNew.kt'
doc = source.read_text('utf8')
def method(name):
    i = doc.index('    private fun ' + name + '(')
    assert doc.count(name + '(') >= 2
    return doc[i:doc.index('\n    }', i)+6]

body = '\n'.join(method(n) for n in ['resolveBatteryStatus', 'resolveStatusText', 'resolveCapacityLevelText', 'resolveTimeToFullText'])
assert 'resolveTimeToFullText(batteryManager, status, modRes)' in doc
assert 'resolveCapacityLevelText(batteryIntent, modRes)' in doc
assert 'if (timeToFullPreference != null)' in doc
fixture = r'''
import java.util.Locale
private const val CAPACITY_EMPTY_TEXT="--"
private const val BATTERY_SYSFS_DIR="a"
private const val BATTERY_BMS_SYSFS_DIR="b"
private val files=mutableMapOf<String,String>()
private var reads=0
private fun readFirstLine(path:String):String? { reads++; return files[path] }
private class Intent(val status:Int?=null,val health:Int?=null) {
    fun getIntExtra(key:String,fallback:Int)=(if(key=="health")health else status)?:fallback
}
private class BatteryManager(var time:Long=-1,var fail:Boolean=false) {
    var calls=0
    fun computeChargeTimeRemaining():Long { calls++; if(fail) throw SecurityException();return time }
    companion object {
        const val EXTRA_HEALTH="health";const val EXTRA_STATUS="status"
        const val BATTERY_STATUS_UNKNOWN=1;const val BATTERY_STATUS_CHARGING=2
        const val BATTERY_STATUS_DISCHARGING=3;const val BATTERY_STATUS_NOT_CHARGING=4
        const val BATTERY_STATUS_FULL=5
        const val BATTERY_HEALTH_GOOD=2;const val BATTERY_HEALTH_OVERHEAT=3
        const val BATTERY_HEALTH_DEAD=4;const val BATTERY_HEALTH_OVER_VOLTAGE=5
        const val BATTERY_HEALTH_COLD=7
    }
}
private object R {
    object string {
        const val security_center_battery_status_charging="充电中"
        const val security_center_battery_status_full="已充满"
        const val security_center_battery_status_not_charging="未充电"
        const val security_center_battery_status_discharging="放电中"
        const val security_center_battery_health_good="正常"
        const val security_center_battery_health_overheat="过热"
        const val security_center_battery_health_dead="损坏"
        const val security_center_battery_health_over_voltage="过压"
        const val security_center_battery_health_cold="过冷"
    }
}
private class Resources(val locales:List<Locale?> = listOf(Locale.CHINA)) {
    val configuration get()=this
    fun getString(key:String)=key
}
''' + body + r'''
fun main(){
    val r=Resources()
    files["a/capacity_level"]="Full"
    files["b/capacity_level"]="Normal"
    val health=mapOf<Int?,String>(null to "--",1 to "--",2 to "正常",3 to "过热",4 to "损坏",
        5 to "过压",6 to "--",7 to "过冷",99 to "--")
    for((value,want) in health) check(resolveCapacityLevelText(Intent(health=value),r)==want)
    check(resolveCapacityLevelText(null,r)=="--" && reads==0)
    val bm=BatteryManager()
    for((v,t) in mapOf(1 to "--",3 to "放电中",4 to "未充电",5 to "已充满",99 to "--")){
        check(resolveTimeToFullText(bm,v,r)==t && bm.calls==0)
    }
    check(resolveTimeToFullText(null,2,r)=="--")
    val values=mapOf(-1L to "--",0L to "--",1L to "1 分钟",59999L to "1 分钟",
        60000L to "1 分钟",60001L to "2 分钟",Long.MAX_VALUE to "153722867280913 分钟")
    for((v,t) in values){ bm.time=v;check(resolveTimeToFullText(bm,2,r)==t) }
    check(bm.calls==values.size)
    bm.fail=true
    check(resolveTimeToFullText(bm,2,r)=="--" && bm.calls==values.size+1)
    check(resolveBatteryStatus(Intent(status=2))==2 && reads==0)
    check(resolveBatteryStatus(null)==1 && reads==2)
    for((v,t) in mapOf("Full" to 5,"Not charging" to 4,"Discharging" to 3," CHARGING " to 2,"?" to 1)){
        files["b/status"]=v
        check(resolveBatteryStatus(null)==t)
    }
    check(resolveBatteryStatus(Intent(status=-1))==1)
    val other=Resources(listOf(Locale.ENGLISH))
    val before=reads
    check(resolveCapacityLevelText(Intent(health=3),other)=="Full" && reads==before+1)
    files.clear()
    check(resolveCapacityLevelText(Intent(health=2),other)=="--" && reads==before+3)
    check(resolveCapacityLevelText(Intent(health=2),Resources(listOf(Locale.TAIWAN)))=="正常" && reads==before+3)
    println("中文健康等级、其他语言电量区间、空值、状态、时间边界及估算次数通过。中文不读取电量区间，非充电状态不调用充满估算。")
}
'''
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    kt=d/'Check.kt'
    kt.write_text(fixture,encoding='utf8')
    if lib:=os.getenv("KOTLIN_LIB"):
        jar=next(Path(lib).glob("kotlin-stdlib-[0-9]*.jar"))
        subprocess.run(["java","-cp",str(Path(lib)/"*"),"org.jetbrains.kotlin.cli.jvm.K2JVMCompiler","-jvm-target","17","-no-reflect","-no-stdlib","-cp",str(jar),"-d",d,kt],check=True)
        subprocess.run(["java","-cp",str(d)+os.pathsep+str(jar),"CheckKt"],check=True)
    else:
        subprocess.run([os.getenv("KOTLINC","kotlinc"),kt,"-include-runtime","-d",d/"test.jar"],check=True)
        subprocess.run(["java","-jar",d/"test.jar"],check=True)
