# SPDX-License-Identifier: AGPL-3.0-or-later
"""用 Python 3 和 JDK 17 以上版本检查 OS4 设置状态。可选参数为项目根目录。"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
package = Path('java/com/sevtinge/hyperceiler')
common = root/'library/common/src/main'/package/'common/utils'
source = common/'Os4FeatureStatus.java'
text = source.read_text('utf-8')

# 可用项共用一条结论。失败、设备限制和系统原生项仍要逐键说明原因。
groups = {}
pending = []
previous = ''
for line in text.splitlines():
    current = line.strip()
    if current.startswith('case '):
        match = re.fullmatch(r'case\s+"([^"]+)"\s*:', current)
        assert match, '无法识别的设置分支 ' + current
        pending.append((match[1], previous))
    elif pending and current.startswith('return '):
        result = re.fullmatch(r'return\s+(\w+)\s*;', current)
        assert result, '分组不明确 ' + current
        for index, (key, note) in enumerate(pending):
            assert key not in groups, '重复的设置键 ' + key
            if result[1] == 'AVAILABLE':
                expected = '// 测试通过' if index == 0 else 'case "' + pending[index - 1][0] + '":'
                assert note == expected, '通过项应按组标注 ' + key
            else:
                assert re.match(r'//.*[\u3400-\u9fff]', note) and note != '// 测试通过', '缺少中文原因 ' + key
            groups[key] = result[1]
        pending.clear()
    previous = current
assert not pending and len(groups) == len(re.findall(r'(?m)^[ \t]*case\b', text)), '存在未归类的设置键'
assert set(groups.values()) == {'HIDDEN', 'HIDDEN_PHONE', 'HIDDEN_NATIVE_HOME', 'HIDDEN_OPEN_CONFIRMATION', 'AVAILABLE', 'TABLET_ONLY', 'FOLD_ONLY', 'NATIVE_HAPTIC', 'GALLERY_NATIVE', 'NATIVE_DOUBLE_PRESS', 'NATIVE_AOD_TIME', 'NATIVE_AOD_AON', 'NATIVE_TAPLUS', 'NATIVE_RECORDER', 'NATIVE_FILE_PARSE', 'NATIVE_VIDEO_BEAUTY', 'NATIVE_THEME_IMPORT', 'NATIVE_WALLPAPER', 'NATIVE_VOLUME_BLUR', 'NATIVE_POWER_RANK', 'NATIVE_MEMC', 'NATIVE_QUICK_SCREENSHOT', 'NATIVE_SETTINGS_ENTRIES', 'NATIVE_HOME_BLUR', 'NATIVE_HOME_NO_WORD', 'LEGACY_USB', 'LEGACY_RESIZE', 'LEGACY_HOME', 'LEGACY_CAMERA', 'LEGACY_RECORDER'}
xml_keys = {e.get('{http://schemas.android.com/apk/res/android}key')
            for module in ('app', 'library/core', 'library/common', 'library/libhook')
            for f in (root/module/'src/main/res/xml').glob('*.xml') for e in ElementTree.parse(f).iter()}
assert not groups.keys() - xml_keys, '找不到 XML 设置项 ' + str(groups.keys() - xml_keys)

# 桌面设置按重启桌面后的结果验收，标题不附加状态标签。
for key in ('home_folder_width', 'home_layout_icon_scale', 'home_layout_icon_scale_enable',
            'home_other_seek_points', 'home_other_shortcut_remove_restrictions',
            'task_view_header_horizontal_offset'):
    assert groups['prefs_key_' + key] == 'AVAILABLE'
# 各个背景编辑入口随对应开关隐藏，中型文件夹的横、纵向缩放保留。
for suffix in ('small_folder_icon_bg', 'small_folder_icon_bg_custom', 'small_folder_icon_bg_size',
               'big_folder_icon_bg', 'big_folder_icon_bg_custom', 'big_folder_icon_bg_width',
               'big_folder_icon_bg_height', 'folder_shade', 'folder_shade_level', 'folder_animation',
               'folder_anim_1', 'folder_anim_2', 'folder_anim_3', 'folder_anim_4',
               'other_always_blur_launcher_wallpaper', 'other_blur_radius'):
    assert groups['prefs_key_home_'+suffix] == 'HIDDEN'
for size in ('1x2', '2x1'):
    for field in ('{}', '{}_custom', 'width_{}', 'height_{}'):
        assert groups['prefs_key_home_big_folder_icon_bg_' + field.format(size)] == 'HIDDEN_PHONE'
for direction in ('horizontal', 'vertical'):
    for suffix in ('', '_enable'):
        assert groups[f'prefs_key_home_layout_medium_folder_{direction}_scale{suffix}'] == 'AVAILABLE'
for suffix in ('', '_enable'):
    assert groups['prefs_key_home_title_icon_size' + suffix] == 'HIDDEN_PHONE'
for suffix in ('layout_small_folder_scale',
               'layout_big_folder_scale', 'folder_columns'):
    assert groups.get('prefs_key_home_'+suffix) != 'HIDDEN'
# 旧搜索栏的开关和数值同时隐藏，独立的页面指示器仍按自己的规则显示。
for name in ('width', 'margin_bottom'):
    for suffix in ('', '_enable'):
        assert groups['prefs_key_home_layout_searchbar_' + name + suffix] == 'HIDDEN'
assert {k for k, state in groups.items() if state == 'NATIVE_HOME_BLUR'} == {
    'prefs_key_home_folder_blur', 'prefs_key_home_other_shortcut_background_blur',
}
# 恢复调节入口和确认通过分开检查，原有依赖保持不变。
for key in (
    'prefs_key_system_ui_control_center_tile_super_blur',
    'prefs_key_mediaeditor_unlock_princess_some_func',
    'prefs_key_home_title_title_icontitlecustomization',
    'prefs_key_home_title_title_icontitlecustomization_onoff',
    'prefs_key_home_folder_horizontal_padding',
    'prefs_key_home_layout_indicator_margin_bottom',
    'prefs_key_home_layout_indicator_margin_bottom_enable',
):
    assert key not in groups
gesture_keys = (
    'prefs_key_home_gesture_back_haptic',
    'prefs_key_home_navigation_back_area_height',
    'prefs_key_home_navigation_back_area_width',
    'prefs_key_home_navigation_disable_full_screen_back_gesture',
    'prefs_key_home_navigation_predictive_progress',
)
for key in gesture_keys:
    assert groups[key] == 'AVAILABLE'
assert groups['prefs_key_home_drawer_font_hidden'] == 'NATIVE_HOME_NO_WORD'
assert 'prefs_key_home_other_disable_prestart' not in groups
assert groups['prefs_key_home_title_title_marquee'] == 'HIDDEN_PHONE'
assert {k for k, state in groups.items() if state == 'HIDDEN_NATIVE_HOME'} == {
    'prefs_key_home_title_app_blur_enable',
    'prefs_key_home_title_app_blur_radius',
    'prefs_key_home_title_app_dim_alpha',
    'prefs_key_home_title_minus_blur_radius',
    'prefs_key_home_title_minus_dim_alpha',
    'prefs_key_home_widget_corner_radius',
    'prefs_key_home_widget_resizable',
    'prefs_key_home_other_shortcut_background_blur_custom',
}
assert groups.get('prefs_key_home_folder_unlock_blur_supported') != 'NATIVE_HOME_BLUR'
folder = ElementTree.parse(root/'library/core/src/main/res/xml/home_folder.xml')
android = '{http://schemas.android.com/apk/res/android}'
for suffix in ('small_folder_icon_bg', 'big_folder_icon_bg', 'big_folder_icon_bg_2x1', 'big_folder_icon_bg_1x2'):
    parent = 'prefs_key_home_' + suffix
    assert any(x.get(android+'key') == parent+'_custom' and x.get(android+'dependency') == parent
               for x in folder.iter())

# 核对搜索保留原文、过滤旧索引并在显示时标注。重建页面后必须再次应用状态。
search = root/'app/src/main'/package/'search'
helper = (search/'SearchHelper.java').read_text('utf-8')
adapter = (search/'SearchResultAdapter.java').read_text('utf-8')
assert 'Os4FeatureStatus.isExcludedFromIndex(keyAttr)' in helper and 'Os4FeatureStatus.isHidden(item.key)' in helper
assert 'mod.title = HomeLayoutSettings.GRID_KEY.equals(keyAttr) ? res.getString(HomeLayoutSettings.gridTitle()) : modTitle;' in ' '.join(helper.split())
assert 'Os4FeatureStatus.isHidden(' in adapter and 'Os4FeatureStatus.display(ad.key)' in adapter
recommend = (root/'library/core/src/main'/package/'prefs/RecommendPreference.java').read_text('utf-8')
assert 'Os4FeatureStatus.isHidden(' in recommend and 'Os4FeatureStatus.display(' in recommend
app = (search.parent/'Application.java').read_text('utf-8')
assert 'boolean os4 = Os4FeatureStatus.isOs4Version(getHyperOSVersionCode());' in app
assert 'Os4FeatureStatus.initialize(os4,' in app
assert 'PrefsBridge.setUnavailableSwitchRule(Os4FeatureStatus::isUnavailable)' in app
assert 'frameworkCallbacks.execute(PrefsBridge::turnOffUnavailableSwitches)' in app
assert 'Os4FeatureStatus.isOs4()' in helper and 'isHyperOSVersion(4f)' not in helper
assert 'Os4FeatureStatus.isOs4Tablet()' in helper
home = root/'library/core/src/main'/package/'hooker/home'
for name in ('HomeOtherSettings.java', 'HomeOS4AdaptationGate.java'):
    entry = (home/name).read_text('utf-8')
    assert 'isOs4()' in entry and 'isHyperOSVersion(4f)' not in entry
# 同时核对页面自身的允许列表，避免状态正常却在页面上不可调。
gate = (home/'HomeOS4AdaptationGate.java').read_text('utf-8')
allowed = gate.split('ADAPTED_GESTURE_KEYS = Set.of(', 1)[1].split(');', 1)[0]
for key in gesture_keys:
    assert allowed.count('"' + key + '"') == 1, key
assert 'DeviceTypeUtils::isFoldable' in app and 'DeviceHelper.Miui.isPad()' in app
assert 'settings_is_support_haptic_new_feature' in app and 'sys.haptic.slide_version' in app
for binding in (adapter, recommend):
    assert binding.count('Os4FeatureStatus.display(')==1 and 'display.selectable' in binding
    assert 'display.label(' in binding and 'Os4FeatureStatus.isUnavailable(' not in binding
assert groups['prefs_key_camera_settings_track_eyes']=='LEGACY_CAMERA'
assert groups['prefs_key_sound_recorder_disable_ai_watermark']=='LEGACY_RECORDER'
for key in ('home_recent_show_launch_alpha','home_drawer_blur_super_radius','drawer_background_blur_degree',
            'home_dock_bg_all_app','home_title_download_animation','home_big_folder_item_max_count'):
    assert groups['prefs_key_'+key]=='LEGACY_HOME'
for key in ('home_recent_show_memory_info','home_recent_task_view_height','home_drawer_hide_search'):
    assert groups.get('prefs_key_'+key)!='LEGACY_HOME'
for key in ('mediaeditor_unlock_aigc','theme_manager_force_video_wallpaper_loop','notes_disable_ai_watermark',
            'camera_black_leica','mediaeditor_custom_watermark','theme_manager_unlock_ai_wallpaper',
            'voicetrigger_accuracy_percent','security_center_privacy_thumbnail_blur','security_center_power_saver'):
    assert groups['prefs_key_'+key]=='AVAILABLE'

assert 'prefs_key_secutity_center_battery_show_more_info' not in groups
for key in (
    'home_dock_unlock_style',
    'system_ui_unlock_all_focus',
    'system_framework_allow_manage_all_notifications',
    'calendar_unlock_subscription',
    'disable_mishare_auto_off',
    'various_fuck_xlDownload',
    'miui_package_installer_apk_info',
    'camera_unlock_4k60',
    'camera_cloud_watermark',
    'mediaeditor_unlock_cloud_custom_photo',
):
    assert groups['prefs_key_'+key]=='AVAILABLE'
for key in (
    'downloads_ui_always_show_link',
    'system_framework_freeform_sticky',
    'system_framework_freeform_count',
    'home_other_portrait_reverse',
    'system_framework_disable_freeform_blacklist',
    'system_framework_freeform_foreground_pin',
    'system_framework_freeform_jump',
    'system_framework_freeform_content_extension',
    'system_framework_freeform_app_share',
    'health_disable_splash_ad',
    'market_disable_ads',
    'market_disable_start_push_dialog',
    'securityadd_disable_gb_ads',
    'incallui_hide_crbt',
    'browser_debug_mode',
    'updater_diable_dialog',
    'screenshot_unlock_copy_to_clipboard',
    'aiasst_ai_captions',
    'gallery_backup_server',
    'phone_disable_remove_network_mode',
    'phone_unlock_voice_link',
    'phone_vice_slot_volte',
    'phone_smart_dual_sim',
    'powerkeeper_disable_get_display_ctrl_code',
    'powerkeeper_lock_max_fps',
    'powerkeeper_prevent_recovery_of_battery_optimization_whitelist',
    'powerkeeper_gms_doze_fix',
    'various_custom_refresh_rate',
    'system_framework_background_blur_supported',
    'system_framework_bypass_force_mi_appstore',
    'system_framework_market_use_detailmini',
    'system_framework_bypass_force_downloadui',
    'system_framework_native_file_picker',
    'security_center_disable_offline_info_manager',
    'security_center_remove_low_battery_reminder',
    'security_center_game_performance_wild_mode',
    'contacts_business_hall_ad_block',
    'contacts_disable_offline_info_manager',
    'various_theme_disable_ads',
    'remotecontroller_disable_ad',
    'photopicker_disable_reroute',
):
    assert groups['prefs_key_'+key]=='AVAILABLE'
# 清空按钮已由系统提供，不应连带隐藏剪贴板条数调节。
assert groups['prefs_key_add_clipboard_clear'] == 'HIDDEN_PHONE'
assert 'prefs_key_various_phrase_clipboardlist' not in groups
for key in ('system_ui_unlock_clipboard','system_framework_freeform_bubble'):
    assert 'prefs_key_'+key not in groups
wallpaper_key = 'prefs_key_miwallpaper_unlock_super_wallpaper'
assert groups[wallpaper_key] == 'NATIVE_WALLPAPER'
assert groups['prefs_key_system_ui_plugin_enable_volume_blur'] == 'NATIVE_VOLUME_BLUR'
assert {k for k, v in groups.items() if v == 'NATIVE_FILE_PARSE'} == {'prefs_key_file_explorer_unlock_file_parse'}
assert {k for k, v in groups.items() if v == 'NATIVE_VIDEO_BEAUTY'} == {'prefs_key_security_center_beauty_face'}
assert groups['prefs_key_security_center_remove_open_app_confirmation_popup'] == 'HIDDEN_OPEN_CONFIRMATION'
assert groups['prefs_key_security_center_power_consumption_ranking'] == 'NATIVE_POWER_RANK'
assert groups['prefs_key_security_center_unlock_screen_time'] == 'AVAILABLE'
assert groups['prefs_key_system_settings_unlock_xiaomihyperai_entrance'] == 'NATIVE_SETTINGS_ENTRIES'
assert groups['prefs_key_system_settings_apps_freezer'] == 'NATIVE_SETTINGS_ENTRIES'
assert groups['prefs_key_system_settings_ai_image_unlock_sr'] == 'AVAILABLE'
# 系统设置的实际画面对照已通过。窗口模糊独立于面板背景，不能连带解除后者的标记。
for key in ('various_dialog_window_blur', 'various_dialog_window_blur_radius'):
    assert 'prefs_key_'+key not in groups
# 横滑尚依赖间距采样，关闭和强度已分别完成真实窗口、系统振动及还原对照。
assert groups['prefs_key_home_recent_card_haptic']=='AVAILABLE'
# 清理模式的配置与按钮外观已经实测，关闭与隐藏仍缺少实际清理对照。
for key in ('home_layout_recents_no_clear', 'home_recent_clear_action_os4'):
    assert groups['prefs_key_'+key] == 'AVAILABLE'
assert 'prefs_key_home_layout_recents_hide_clear' not in groups
for key in ('custom_background_blur_enabled', 'custom_background_blur_radius',
            'custom_background_enabled', 'custom_background_color', 'custom_background_corner_radius',
            'gallery_enable_un_privacy_watermark', 'gallery_enable_un_privacy_watermark_value'):
    assert 'prefs_key_'+key not in groups
for key in ('home_recent_card_close_haptic','home_recent_card_haptic_strength'):
    assert 'prefs_key_'+key not in groups
assert {k for k, v in groups.items() if v == 'NATIVE_MEMC'} == {'prefs_key_system_settings_ai_image_unlock_memc'}
assert {k for k, v in groups.items() if v == 'NATIVE_QUICK_SCREENSHOT'} == {'prefs_key_system_framework_quick_screenshot'}
# 首页仅在整页只含这一项时才能一并隐藏。未来增加其他功能时，必须先重新判断入口。
wallpaper = ElementTree.parse(root/'library/core/src/main/res/xml/miwallpaper.xml')
android_key = '{http://schemas.android.com/apk/res/android}key'
assert [node.get(android_key) for node in wallpaper.iter() if node.get(android_key)] == [wallpaper_key]
assert 'NATIVE_HAPTIC' == groups['prefs_key_system_settings_novelty_haptic']
assert sum(v=='TABLET_ONLY' for v in groups.values())==21
for key in ('system_settings_unlock_ui_mode', 'system_ui_disable_infinitymode_gesture', 'security_center_unlock_pad_sidebar',
            'home_other_mi_pad_enable_more_setting'):
    assert groups['prefs_key_'+key]=='TABLET_ONLY'
for size in ('short','long'):
    assert groups['prefs_key_system_ui_status_bar_strong_toast_test_'+size+'_text']=='AVAILABLE'
focus = (root/'library/core/src/main'/package/'hooker/systemui/statusbar/FocusNotificationSettings.java').read_text('utf-8')
assert '!Os4FeatureStatus.isOs4() && isMoreSmallVersion(200, 2f)' in focus
assert 'new Os4AppCapabilities(this)' in app
assert sum(v=='GALLERY_NATIVE' for v in groups.values())==6
assert sum(v=='FOLD_ONLY' for v in groups.values())==3
base = (common.parent/'base/BasePreferenceFragment.java').read_text('utf-8')
assert base.index('Os4FeatureStatus.apply(getPreferenceScreen())') < base.index('super.onViewCreated(')
reset = (common/'PrefsConfigurator.java').read_text('utf-8')
assert 'performReset(fragment, xmlResId);' in reset.split('void reset(')[1].split('}')[0]
reload = reset.split('void performReset(')[1].split('}')[0]
assert reload.index('fragment.addPreferencesFromResource(') < reload.index('Os4FeatureStatus.apply(')

# 只模拟界面属性，任何额外持久化依赖均会使编译失败。
files = {
'fan/preference/R.java': '''package fan.preference;
public class R {
 public static class layout {
  public static final int miuix_preference_widget_seekbar_compat_no_title=1;
  public static final int miuix_preference_widget_seekbar_compat=2;
 }
}''',
'android/text/TextUtils.java': '''package android.text;
public class TextUtils {
 public static boolean isEmpty(CharSequence s){return s==null||s.length()==0;}
 public static CharSequence concat(CharSequence... s){return String.join("",s);}
}''',
'androidx/preference/Preference.java': '''package androidx.preference;
public class Preference {
 public boolean enabled=true, selectable=true;
 public String dependency="开关";
 public int layout=1;
 public String getDependency(){return dependency;}
 public void setDependency(String key){dependency=key;}
 public int getLayoutResource(){return layout;}
 public void setLayoutResource(int id){layout=id;}
 public void setEnabled(boolean value){if(enabled!=value){enabled=value;changes++;}}
 public void setSelectable(boolean value){if(selectable!=value){selectable=value;changes++;}}
 public int changes; public String key; public CharSequence title; public boolean visible=true, single=true;
 public String getKey(){return key;}
 public CharSequence getTitle(){return title;}
 public boolean isVisible(){return visible;}
 public void setTitle(CharSequence value){title=value;changes++;}
 public void setVisible(boolean value){visible=value;changes++;}
 public void setSingleLineTitle(boolean value){single=value;changes++;}
}''',
'androidx/preference/TwoStatePreference.java': '''package androidx.preference;
public class TwoStatePreference extends Preference {
 public boolean checked=true;
 public boolean isChecked(){return checked;}
 public void setChecked(boolean value){checked=value;changes++;}
}''',
'androidx/preference/PreferenceGroup.java': '''package androidx.preference;
public class PreferenceGroup extends Preference {
 public final java.util.List<Preference> rows=new java.util.ArrayList<>();
 public int getPreferenceCount(){return rows.size();}
 public Preference getPreference(int i){return rows.get(i);}
}''',
'Check.java': '''import androidx.preference.*;
import com.sevtinge.hyperceiler.common.utils.Os4FeatureStatus;
import static com.sevtinge.hyperceiler.common.utils.Os4FeatureStatus.*;
class Check {
 static final String MARK="功能部分不可用";
 static final String READY="功能可用";
 static void check(String key,boolean hidden,boolean partial,boolean blocked){
  var row=display(key);
  assert row.selectable==!blocked && isUnavailable(key)==blocked:key;
  assert row.label("示例").toString().contentEquals(label(key,"示例")):key;
  assert isHidden(key)==hidden && isPartial(key)==partial:key;
  assert label(key,null)==null && label(key,"").length()==0:key;
  var title=label(key,"示例").toString();
  assert title.contains("示例") && title.contains(MARK)==partial:key;
  assert title.equals(label(key,title).toString()):key;
  assert title.contains("OS4不适用")==blocked:key;
  assert !title.contains(READY):key;
  if(!partial&&!blocked) assert title.equals("示例"):key;
  var root=new PreferenceGroup(); var inner=new PreferenceGroup(); root.rows.add(inner);
  var p=new TwoStatePreference(); p.key=key; p.title="示例"; inner.rows.add(p);
  var old=new Preference(); old.key=key; old.visible=false; old.title="已隐藏"; root.rows.add(old);
  var empty=new Preference(); empty.key=key; inner.rows.add(empty);
  apply(root); int changes=p.changes;
  // 实际列表适配器会让仍有依赖的禁用项随绑定消失。
  if(p.getDependency()!=null&&!p.enabled)p.setVisible(false);
  assert (p.getDependency()==null)==blocked && p.layout==(blocked?2:1):key;
  assert p.visible==!hidden:key;
  apply(root);
  assert changes==p.changes && empty.single && empty.changes==(blocked?2:hidden?1:0):key;
  assert old.visible==blocked && p.visible==!hidden && empty.visible==!hidden : key;
  assert empty.title==null && title.contentEquals(p.title) && p.single==!(partial||blocked):key;
  assert p.isChecked()==!blocked:key;
  assert p.enabled==!blocked && p.selectable==!blocked && old.enabled==!blocked:key;
  assert root.rows.size()==2 && inner.rows.size()==2:key;
 }
 static void checkFolderSection(){
  var root=new PreferenceGroup();
  var small=new PreferenceGroup(); root.rows.add(small);
  for(String suffix:new String[]{"","_custom","_size"}){
   var row=new Preference(); row.key="prefs_key_home_small_folder_icon_bg"+suffix; small.rows.add(row);
  }
  var mixed=new PreferenceGroup(); root.rows.add(mixed);
  mixed.rows.addAll(small.rows);
  var waiting=new Preference(); waiting.visible=false; mixed.rows.add(waiting);
  var keyed=new PreferenceGroup(); keyed.key="独立页面"; keyed.rows.addAll(small.rows); root.rows.add(keyed);
  var empty=new PreferenceGroup(); root.rows.add(empty);
  var dynamicGroup=new PreferenceGroup(); root.rows.add(dynamicGroup);
  var dynamic=new Preference(); dynamic.key="prefs_key_home_drawer_blur"; dynamicGroup.rows.add(dynamic);
  Os4FeatureStatus.initialize(false,()->false,()->false,()->false);
  apply(root);
  assert small.visible && small.changes==0;
  Os4FeatureStatus.initialize(true,()->false,()->false,()->false,state->true);
  apply(root); apply(root);
  assert !small.visible && small.changes==1 && small.rows.size()==3;
  assert root.visible && mixed.visible && keyed.visible && empty.visible && dynamicGroup.visible;
  assert !waiting.visible && !dynamic.enabled;
 }
 public static void main(String[] args){
  for (String code : new String[]{"4","4.0","4.1","4.15"}) assert isOs4Version(code):code;
  for (String code : new String[]{null,"","3","3.9","3.99999999","4.","4f","4e0","40","5","未知","OS4"})
   assert !isOs4Version(code):code;
  // 所有四代小版本共用同一条已缓存的设置与检索路由，其他版本不读取硬件能力。
  for (String code : new String[]{null,"3","4","4.1","5","4f","未知"}) {
   boolean expected="4".equals(code)||"4.1".equals(code);
   Os4FeatureStatus.initialize(isOs4Version(code),()->false,()->false,()->false);
   assert isOs4()==expected && !isOs4Tablet();
   assert isUnavailable("prefs_key_home_other_mi_pad_enable_more_setting")==expected;
   assert !isHidden("prefs_key_home_folder_width") && !isExcludedFromIndex("prefs_key_home_folder_width");
   assert !isHidden("prefs_key_home_folder_horizontal_padding");
   assert !isExcludedFromIndex("prefs_key_home_folder_horizontal_padding");
   Os4FeatureStatus.initialize(isOs4Version(code),()->true,()->false,()->false);
   assert isOs4Tablet()==expected;
   assert !isUnavailable("prefs_key_home_other_mi_pad_enable_more_setting");
   assert !isHidden("prefs_key_home_folder_horizontal_padding") && !isExcludedFromIndex("prefs_key_home_folder_horizontal_padding");
  }
  checkFolderSection();
  // 首次查询通过后立即改变能力，验证同一行的标题与点击状态不会取到两次不同的结果。
  int[] calls={0};
  Os4FeatureStatus.initialize(true,()->false,()->false,()->false,state->++calls[0]==1);
  var row=display("prefs_key_home_drawer_blur");
  assert !row.selectable && row.label("抽屉").toString().equals("抽屉（OS4不适用）") && calls[0]==1;
  assert display("prefs_key_home_drawer_blur").selectable && calls[0]==2;
  // 同一键覆盖旧系统、直板机、平板、折叠屏，以及原生触感可用与不可用的组合。
  String[][] entries=java.util.Arrays.stream(args).map(s->s.split("=",2)).toArray(String[][]::new);
  assert LEGACY_RECORDER==17 && NATIVE_WALLPAPER==18 && NATIVE_VOLUME_BLUR==19 && NATIVE_POWER_RANK==20 && NATIVE_SETTINGS_ENTRIES==21 && NATIVE_HOME_BLUR==22;
  assert NATIVE_HOME_NO_WORD==23 && HIDDEN_NATIVE_HOME==24 && HIDDEN_OPEN_CONFIRMATION==25 && NATIVE_FILE_PARSE==26 && NATIVE_VIDEO_BEAUTY==27 && NATIVE_MEMC==28;
  assert NATIVE_QUICK_SCREENSHOT==29 && CAPABILITY_LIMIT>NATIVE_QUICK_SCREENSHOT && CAPABILITY_LIMIT<=Integer.SIZE;
  // 各项能力独立判定，仅隐藏匹配的直板机入口，保留搜索索引。
  for (int mode=0;mode<16;mode++) {
   boolean os=(mode&1)!=0, pad=(mode&2)!=0, folded=(mode&4)!=0, hit=(mode&8)!=0;
   Os4FeatureStatus.initialize(os,()->pad,()->folded,()->false,s->s==HIDDEN_OPEN_CONFIRMATION && hit);
   String key="prefs_key_security_center_remove_open_app_confirmation_popup";
   check(key,os&&!pad&&!folded&&hit,false,false);
   assert !isExcludedFromIndex(key);
   check("prefs_key_security_center_power_consumption_ranking",false,false,false);
   Os4FeatureStatus.initialize(os,()->pad,()->folded,()->false,s->s==NATIVE_FILE_PARSE && hit);
   String parse="prefs_key_file_explorer_unlock_file_parse";
   check(parse,os&&!pad&&!folded&&hit,false,false);
   assert !isExcludedFromIndex(parse);
   String memc="prefs_key_system_settings_ai_image_unlock_memc";
   check(memc,false,false,false);
   Os4FeatureStatus.initialize(os,()->pad,()->folded,()->false,s->s==NATIVE_MEMC && hit);
   check(memc,os&&!pad&&!folded&&hit,false,false);
   assert !isExcludedFromIndex(memc);
   check("prefs_key_system_settings_ai_image_unlock_sr",false,false,false);
   check("prefs_key_system_settings_ai_image_unlock_ai",false,false,false);
   check("prefs_key_system_settings_apps_freezer",false,false,false);
   String shot="prefs_key_system_framework_quick_screenshot";
   check(shot,false,false,false);
   Os4FeatureStatus.initialize(os,()->pad,()->folded,()->false,s->s==NATIVE_QUICK_SCREENSHOT && hit);
   check(shot,os&&!pad&&!folded&&hit,false,false);
   assert !isExcludedFromIndex(shot);
   check(memc,false,false,false);
   check("prefs_key_system_framework_screen_all_rotations",false,false,false);
   Os4FeatureStatus.initialize(os,()->pad,()->folded,()->false,s->s==NATIVE_VIDEO_BEAUTY && hit);
   String beauty="prefs_key_security_center_beauty_face";
   check(beauty,os&&!pad&&!folded&&hit,false,false);
   assert !isExcludedFromIndex(beauty);
   check("prefs_key_security_center_beauty_light_auto",false,false,false);
   check("prefs_key_security_center_beauty_privacy",false,false,false);
   check("prefs_key_security_center_beauty_pc",false,false,false);
   check("prefs_key_security_center_power_consumption_ranking",false,false,false);
  }
  // 桌面能力相互独立，覆盖系统、设备类型和缓存命中前后的组合，避免将旧矩阵再扩大一倍。
  for (int flags=0;flags<64;flags++) {
   boolean on=(flags&1)!=0, tablet=(flags&2)!=0, fold=(flags&4)!=0;
   boolean noWord=(flags&8)!=0, blur=(flags&16)!=0, matched=(flags&32)!=0;
   Os4FeatureStatus.initialize(on,()->tablet,()->fold,()->false,
      state->(state==NATIVE_HOME_NO_WORD && noWord) || (state==NATIVE_HOME_BLUR && blur)
          || (state==HIDDEN_NATIVE_HOME && matched));
   // 单个弹窗的表现不应限制其他宿主。
   check("prefs_key_custom_background_blur_enabled",false,false,false);
   check("prefs_key_custom_background_blur_radius",false,false,false);
   check("prefs_key_custom_background_enabled",false,false,false);
   check("prefs_key_custom_background_color",false,false,false);
   check("prefs_key_custom_background_corner_radius",false,false,false);
   // 不因单个新版图库的输入上限限制其他版本，入口和参数都应保留。
   check("prefs_key_gallery_enable_un_privacy_watermark",false,false,false);
   check("prefs_key_gallery_enable_un_privacy_watermark_value",false,false,false);
   boolean phone=on&&!tablet&&!fold;
   for (String[] entry:entries) if (entry[1].equals("HIDDEN_NATIVE_HOME")) {
    check(entry[0],phone&&matched,false,false);
    assert !isExcludedFromIndex(entry[0]);
   }
   check("prefs_key_home_drawer_font_hidden",phone&&noWord,false,false);
   check("prefs_key_home_folder_blur",phone&&blur,false,false);
   check("prefs_key_home_other_shortcut_background_blur",phone&&blur,false,false);
   assert !isExcludedFromIndex("prefs_key_home_other_shortcut_background_blur");
   check("prefs_key_home_title_title_marquee",phone,false,false);
   assert !isExcludedFromIndex("prefs_key_home_drawer_font_hidden");
   assert !isExcludedFromIndex("prefs_key_home_title_title_marquee");
  }
  // 逐个校验新增能力开和关两种状态，并保留所有旧能力的完整组合。
  for(int flags=0;flags<2097152;flags++){
   boolean on=(flags&1)!=0, tablet=(flags&2)!=0, fold=(flags&4)!=0, haptic=(flags&8)!=0;
   final int bits=flags>>4;
   Os4FeatureStatus.initialize(on,()->tablet,()->fold,()->haptic,state->(bits&(1<<(state-6)))!=0);
   assert hideReadOnlyEntry("prefs_key_home_drawer_blur")==(on&&(tablet||fold||(bits&512)==0));
   String nav="prefs_key_system_framework_mipad";
   assert !isHidden(nav) && !isUnavailable(nav) && !isPartial(nav);
   assert label(nav,label(nav,"平板设置")).toString().equals(on&&!tablet?"平板设置（OS4不适用）":"平板设置");
   apply(null);check(null,false,false,false);check("",false,false,false);check("prefs_key_unknown_test",false,false,false);
   if ((bits&65536)!=0) {
    check("prefs_key_home_folder_blur",on&&!tablet&&!fold,false,false);
    check("prefs_key_home_other_shortcut_background_blur",on&&!tablet&&!fold,false,false);
    assert !isExcludedFromIndex("prefs_key_home_folder_blur");
    continue;
   }
   for(String[] entry:entries){
    String state=entry[1];
    assert isExcludedFromIndex(entry[0])==(on&&!tablet&&state.equals("HIDDEN"));
    check(entry[0],on&&((state.equals("HIDDEN")&&!tablet)||(state.equals("HIDDEN_PHONE")&&!tablet&&!fold)
      ||(state.equals("NATIVE_HAPTIC")&&haptic)
      ||(state.equals("NATIVE_DOUBLE_PRESS")&&(bits&2)!=0)
      ||(state.equals("NATIVE_AOD_TIME")&&!tablet&&!fold&&(bits&4)!=0)
      ||(state.equals("NATIVE_AOD_AON")&&(bits&8)!=0)
      ||(state.equals("NATIVE_TAPLUS")&&!tablet&&!fold&&(bits&16)!=0)
      ||(state.equals("NATIVE_RECORDER")&&(bits&32)!=0)
      ||(state.equals("NATIVE_THEME_IMPORT")&&(bits&64)!=0)
      ||(state.equals("NATIVE_WALLPAPER")&&(bits&4096)!=0)
      ||(state.equals("NATIVE_VOLUME_BLUR")&&(bits&8192)!=0)
      ||(state.equals("NATIVE_POWER_RANK")&&!tablet&&!fold&&(bits&16384)!=0)
      ||(state.equals("NATIVE_SETTINGS_ENTRIES")&&!tablet&&!fold&&(bits&32768)!=0)
      ||(state.equals("NATIVE_HOME_BLUR")&&!tablet&&!fold&&(bits&65536)!=0)),
      on&&!tablet&&state.equals("PARTIAL"),on&&((state.equals("TABLET_ONLY")&&!tablet)||(state.equals("FOLD_ONLY")&&!fold)
      ||(state.equals("GALLERY_NATIVE")&&(bits&1)!=0)
      ||(state.equals("LEGACY_USB")&&(bits&128)!=0)
      ||(state.equals("LEGACY_RESIZE")&&(bits&256)!=0)
      ||(state.equals("LEGACY_CAMERA")&&(bits&1024)!=0)
      ||(state.equals("LEGACY_RECORDER")&&(bits&2048)!=0)
      ||(state.equals("LEGACY_HOME")&&!tablet&&!fold&&(bits&512)!=0)));
   }
  }
 }
}'''}
with tempfile.TemporaryDirectory() as tmp:
    for name, body in files.items():
        path = Path(tmp, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')
    subprocess.run(['javac','--release','17','-encoding','UTF-8','-d',tmp,source.resolve(),*files],cwd=tmp,check=True)
    subprocess.run(['java','-Xmx512m','-ea','-cp',tmp,'Check',*(k+'='+v for k,v in groups.items())],cwd=tmp,check=True)
print('原有规则通过一百零四万八千五百七十六组组合，桌面模糊覆盖双倍组合，检查设置、搜索、推荐和重建。规则数',len(groups))
