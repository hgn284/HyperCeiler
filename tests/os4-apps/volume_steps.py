#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""在内存偏好桩上运行实际音量页和搜索入口判断。"""
from pathlib import Path
from xml.etree import ElementTree as ET
import subprocess, tempfile

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / 'library/core/src/main'
PKG = 'com.sevtinge.hyperceiler.'
STEPS = 'prefs_key_system_framework_volume_steps'
A = '{http://schemas.android.com/apk/res/android}'
X = '{http://schemas.android.com/apk/res-auto}'
page = ET.parse(CORE / 'res/xml/framework_volume.xml')
item, = [x for x in page.iter() if x.get(A+'key') == STEPS]
assert item.tag == 'fan.preference.DropDownPreference' and item.get(A+'persistent') == 'false'
assert item.get(X+'isPreferenceVisible') == 'false' and item.get(A+'defaultValue') == '0'
arrays = ET.parse(CORE / 'res/values/volume_steps.xml')
for attr, expected in [('entries', ['@string/array_default', '1.25×', '1.50×']), ('entryValues', ['0', '125', '150'])]:
    name = item.get(X+attr).removeprefix('@array/')
    assert [n.text for n in arrays.findall(f"string-array[@name='{name}']/item")] == expected

search = (ROOT / 'app/src/main/java/com/sevtinge/hyperceiler/search/SearchHelper.java').read_text('utf8')
rule = search[search.index('boolean blocked = Os4FeatureStatus.isExcludedFromIndex'):search.index('String modTitle = isHidden')]
assert 'VolumeSettings.STEPS' in rule

sources = {
    PKG+'core.R': '''public class R {
 public static class xml {public static int framework_volume=1;}
 public static class string {public static int array_default=2;}
 public static class array {public static int volume_step_labels=3,volume_step_percentages=4;}
}''',
    PKG+'common.utils.Os4FeatureStatus': '''public class Os4FeatureStatus {
 public static boolean os4,blocked;
 public static boolean isOs4(){return os4;}
 public static boolean isExcludedFromIndex(String k){return blocked;}
}''',
    PKG+'common.utils.PrefsBridge': '''public class PrefsBridge {
 public static Integer saved;
 public static int writes;
 public static boolean fail;
 public static int getInt(String k,int d){
  assert k.equals("prefs_key_system_framework_volume_steps");
  return saved==null?d:saved;
 }
 public static void putInt(String k,int value){getInt(k,0);writes++;if(!fail)saved=value;}
}''',
    PKG+'common.utils.ShellUtils': 'public class ShellUtils {public static void execCommand(String s,boolean b){throw new AssertionError();}}',
    PKG+'common.log.AndroidLog': 'public class AndroidLog {public static void e(String t,String s){throw new AssertionError();}}',
    PKG+'hooker.home.HomeOS4EntryVisibility': '''public class HomeOS4EntryVisibility {
 public static boolean isHidden(int page,String key,boolean hidden,boolean os4){return hidden;}
}''',
    'androidx.preference.Preference': '''public class Preference {
 public boolean visible,enabled=true;
 public interface Listener {boolean change(Preference p,Object v);}
 public Listener listener;
 public void setVisible(boolean b){visible=b;}
 public void setEnabled(boolean b){enabled=b;}
 public void setOnPreferenceChangeListener(Listener l){listener=l;}
 public boolean change(Object value){return listener.change(this,value);}
}''',
    'androidx.preference.SwitchPreference': '''public class SwitchPreference extends Preference {
 public boolean checked;
 public boolean isChecked(){return checked;}
 public boolean choose(boolean b){if(!change(b))return false;checked=b;return true;}
}''',
    'fan.preference.DropDownPreference': '''import com.sevtinge.hyperceiler.core.R;
public class DropDownPreference extends androidx.preference.Preference {
 public String value;
 public CharSequence[] entries={"默认","1.25×","1.50×"},values={"0","125","150"};
 public void setValue(String v){value=v;}
 public void setEntries(CharSequence[] a){entries=a;}
 public void setEntryValues(CharSequence[] a){values=a;}
 public void setEntries(int i){assert i==R.array.volume_step_labels;entries=new DropDownPreference().entries;}
 public void setEntryValues(int i){assert i==R.array.volume_step_percentages;values=new DropDownPreference().values;}
}''',
    PKG+'dashboard.DashboardFragment': '''import fan.preference.DropDownPreference;
import androidx.preference.*;
public abstract class DashboardFragment {
 public DropDownPreference steps=new DropDownPreference();
 public SwitchPreference media=new SwitchPreference();
 public abstract int getPreferenceScreenResId();
 public abstract void initPrefs();
 public String getString(int id){return "默认";}
 @SuppressWarnings("unchecked") public <T extends Preference>T findPreference(String k){
  return (T)switch(k){
   case "prefs_key_system_framework_volume_steps" -> steps;
   case "prefs_key_system_framework_volume_media_steps_enable" -> media;
   case "prefs_key_system_framework_default_volume_stream" -> new DropDownPreference();
   default -> throw new AssertionError(k);
  };
 }
}''',
    'Check': '''import com.sevtinge.hyperceiler.hooker.framework.VolumeSettings;
import com.sevtinge.hyperceiler.hooker.home.HomeOS4EntryVisibility;
import com.sevtinge.hyperceiler.common.utils.*;
import com.sevtinge.hyperceiler.core.R;
import static com.sevtinge.hyperceiler.common.utils.PrefsBridge.*;
public class Check {
 static boolean hidden(String keyAttr,boolean os4){
  int xmlResId=R.xml.framework_volume;
  String isVisibleAttr="false";
  '''+rule+'''
  return isHidden;
 }
 static VolumeSettings open(boolean os4,Integer old,boolean media){
  Os4FeatureStatus.os4=os4;saved=old;writes=0;
  var p=new VolumeSettings();p.media.checked=media;p.initPrefs();
  assert writes==0 && saved==old && p.steps.visible==os4;
  assert hidden(VolumeSettings.STEPS,os4)==!os4;
  if(os4)assert p.steps.value.equals(old==null?"0":old.toString());
  return p;
 }
 public static void main(String[] args){
  assert VolumeSettings.STEPS.equals("prefs_key_system_framework_volume_steps");
  assert open(false,125,false).steps.listener==null;
  assert hidden("其他隐藏项",true);
  Os4FeatureStatus.blocked=true;assert hidden(VolumeSettings.STEPS,true);Os4FeatureStatus.blocked=false;
  var p=open(true,null,false);
  assert p.steps.change("0") && saved==null && writes==0;
  assert p.media.choose(true) && !p.steps.enabled && !p.steps.change("125") && writes==0;
  assert p.media.choose(false) && p.steps.enabled;
  for(Object bad:new Object[]{null,125,"","1.25"," 125","100","175","-1","0150"})
   assert !p.steps.change(bad) && writes==0 && p.media.enabled;
  int n=0;
  for(int v:new int[]{125,150,0}){
   assert p.steps.change(""+v) && saved==v && writes==++n && p.media.enabled==(v==0);
   assert p.steps.change(""+v) && writes==n;
   if(v!=0)assert !p.media.choose(true) && p.steps.enabled;
  }
  p=open(true,175,false);
  assert p.steps.values[3].equals("175") && p.steps.entries[3].equals("175%") && !p.media.enabled;
  assert !p.steps.change("175") && writes==0;
  fail=true;assert !p.steps.change("0") && saved==175 && !p.media.enabled;fail=false;
  assert p.steps.change("125") && saved==125 && p.steps.entries.length==3 && p.steps.values.length==3;
  p=open(true,150,true);
  assert !p.steps.enabled && p.media.enabled && p.media.choose(false);
  assert p.steps.enabled && !p.media.enabled && p.steps.change("0") && p.media.enabled;
  System.out.println("音量级数倍增页面、整数读写、旧值保护、互斥和搜索条件测试通过");
 }
}'''
}

with tempfile.TemporaryDirectory() as folder:
    out = Path(folder)
    for name, body in sources.items():
        package, _, cls = name.rpartition('.')
        (out/(cls+'.java')).write_text((f'package {package};\n' if package else '')+body, 'utf8')
    real = CORE / 'java/com/sevtinge/hyperceiler/hooker/framework/VolumeSettings.java'
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', '-d', out, *out.glob('*.java'), real], check=True)
    subprocess.run(['java', '-ea', '-cp', out, 'Check'], check=True)
