# SPDX-License-Identifier: AGPL-3.0-or-later
"""编译实际文件夹设置页，检查旧系统的颜色联动和平板标题，以及四代隐藏路径。"""
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
core = root / 'library/core/src/main'
folder = core / 'java/com/sevtinge/hyperceiler/hooker/home/HomeFolderSettings.java'
values = ElementTree.parse(core / 'res/values/arrays_app.xml')
assert [i.text for i in values.findall(".//string-array[@name='folder_shade_value']/item")] == ['0', '1', '2']

stubs = {
    'Preference.java': '''package androidx.preference;
public class Preference {
    public boolean visible=true, enabled=true;
    public int title;
    public void setTitle(int v){title=v;}
    public void setEnabled(boolean v){enabled=v;}
    public void setVisible(boolean v){visible=v;}
}''',
    'SwitchPreference.java': '''package androidx.preference;
public class SwitchPreference extends Preference {}''',
    'SeekBarPreferenceCompat.java': '''package fan.preference;
public class SeekBarPreferenceCompat extends androidx.preference.Preference {}''',
    'DropDownPreference.java': '''package fan.preference;
public class DropDownPreference extends androidx.preference.Preference {
    public interface Listener { boolean accept(Object key,Object value); }
    public Listener callback;
    public void setOnPreferenceChangeListener(Listener value){callback=value;}
}''',
    'R.java': '''package com.sevtinge.hyperceiler.core;
public class R {
    public static class xml { public static int home_folder=1; }
    public static class string {
        public static int home_big_folder_icon_bg_2x1_n=2,home_big_folder_icon_bg_1x2_n=3,
                          home_big_folder_icon_bg_n=4;
    }
}''',
    'DeviceHelper.java': '''package com.sevtinge.hyperceiler.libhook.utils.api;
public class DeviceHelper {
    public static class Miui {
        public static boolean tablet;
        public static boolean isPad(){return tablet;}
    }
}''',
    'Os4FeatureStatus.java': '''package com.sevtinge.hyperceiler.common.utils;
public class Os4FeatureStatus {
    public static boolean hide;
    public static boolean isHidden(String key){
        return hide && ("prefs_key_home_folder_shade".equals(key)
                     || "prefs_key_home_big_folder_icon_bg".equals(key));
    }
}''',
    'DashboardFragment.java': '''package com.sevtinge.hyperceiler.dashboard;
import java.util.*;
import androidx.preference.*;
import fan.preference.*;
public abstract class DashboardFragment {
    public int finds,reads;
    public String raw;
    public final DropDownPreference shade=new DropDownPreference();
    public final SeekBarPreferenceCompat level=new SeekBarPreferenceCompat();
    public Map<String,Preference> controls=new HashMap<>();
    public DashboardFragment(){
        controls.put("prefs_key_home_folder_shade",shade);
        controls.put("prefs_key_home_folder_shade_level",level);
        for(String suffix:new String[]{"","_2x1","_1x2"})
            controls.put("prefs_key_home_big_folder_icon_bg"+suffix,new SwitchPreference());
    }
    @SuppressWarnings("unchecked")
    protected <T extends Preference> T findPreference(String key){finds++;return (T)controls.get(key);}
    protected DashboardFragment getSharedPreferences(){return this;}
    public String getString(String key,String fallback){reads++;return raw==null?fallback:raw;}
    public abstract int getPreferenceScreenResId();
    public abstract void initPrefs();
}''',
    'Check.java': '''import com.sevtinge.hyperceiler.hooker.home.HomeFolderSettings;
import com.sevtinge.hyperceiler.common.utils.Os4FeatureStatus;
import com.sevtinge.hyperceiler.libhook.utils.api.DeviceHelper.Miui;
public class Check {
    public static void main(String[] args){
        for(boolean tablet:new boolean[]{false,true}) for(boolean hide:new boolean[]{false,true}){
            Miui.tablet=tablet;
            Os4FeatureStatus.hide=hide;
            for(String raw:new String[]{"0","1","2",null,"旧值"}){
                var page=new HomeFolderSettings();
                page.raw=raw;
                page.initPrefs();
                assert page.getPreferenceScreenResId()==1;
                assert page.finds==(tablet?(hide?2:3):0)+(hide?0:2);
                assert page.reads==(hide?0:1);
                assert (page.shade.callback==null)==hide;
                String head="prefs_key_home_big_folder_icon_bg";
                assert page.controls.get(head+"_2x1").title==(tablet?2:0);
                assert page.controls.get(head+"_1x2").title==(tablet?3:0);
                assert page.controls.get(head).title==(tablet&&!hide?4:0);
                if(hide)continue;
                boolean selected="1".equals(raw)||"2".equals(raw);
                assert page.level.visible==selected && page.level.enabled==selected;
                for(Object next:new Object[]{"1","0","2","旧值",null}){
                    assert page.shade.callback.accept(null,next);
                    selected="1".equals(next)||"2".equals(next);
                    assert page.level.visible==selected && page.level.enabled==selected;
                }
            }
            var empty=new HomeFolderSettings();
            empty.controls.clear();
            empty.initPrefs();
            assert empty.reads==0 && empty.shade.callback==null;
        }
    }
}'''
}

with tempfile.TemporaryDirectory() as tmp:
    for name, body in stubs.items():
        Path(tmp, name).write_text(body, encoding='utf-8')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', '-d', tmp,
                    folder.resolve(), *stubs], cwd=tmp, check=True)
    subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], cwd=tmp, check=True)
print('文件夹页面通过 20 组初始化、50 次选项联动、4 组控件缺失及对应调用次数检查。')
