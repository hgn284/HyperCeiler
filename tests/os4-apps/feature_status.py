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

# 直接读取分组，不依赖外部台账。每个分支都要有单独的中文说明。
cases = list(re.finditer(r'(?m)^[ \t]*case\s+"([^"]+)"\s*:', text))
assert cases and len(cases) == len(re.findall(r'(?m)^[ \t]*case\b', text)), '存在无法识别的设置分支'
groups = {}
for case in cases:
    key = case[1]
    assert key not in groups, '重复的设置键 ' + key
    previous = text[:case.start()].splitlines()[-1].strip()
    assert re.match(r'//.*[\u3400-\u9fff]', previous), '缺少紧邻的中文注释 ' + key
    result = re.search(r'(?m)^[ \t]*return\s+(\w+)\s*;', text[case.end():])
    assert result and result[1] in ('HIDDEN', 'PARTIAL'), '分组不明确 ' + key
    groups[key] = result[1]
assert set(groups.values()) == {'HIDDEN', 'PARTIAL'}
xml_keys = {e.get('{http://schemas.android.com/apk/res/android}key')
            for module in ('app', 'library/core', 'library/common', 'library/libhook')
            for f in (root/module/'src/main/res/xml').glob('*.xml') for e in ElementTree.parse(f).iter()}
assert not groups.keys() - xml_keys, '找不到 XML 设置项 ' + str(groups.keys() - xml_keys)

# 核对搜索保留原文、过滤旧索引并在显示时标注。重建页面后必须再次应用状态。
search = root/'app/src/main'/package/'search'
helper = (search/'SearchHelper.java').read_text('utf-8')
adapter = (search/'SearchResultAdapter.java').read_text('utf-8')
assert 'Os4FeatureStatus.isHidden(keyAttr)' in helper and 'mod.title = modTitle;' in helper
assert 'Os4FeatureStatus.isHidden(' in adapter and 'Os4FeatureStatus.label(ad.key, ad.title)' in adapter
recommend = (root/'library/core/src/main'/package/'prefs/RecommendPreference.java').read_text('utf-8')
assert 'Os4FeatureStatus.isHidden(' in recommend and 'Os4FeatureStatus.label(' in recommend
app = (search.parent/'Application.java').read_text('utf-8')
assert 'Os4FeatureStatus.initialize((int) getHyperOSVersion() == 4)' in app
base = (common.parent/'base/BasePreferenceFragment.java').read_text('utf-8')
assert base.index('Os4FeatureStatus.apply(getPreferenceScreen())') < base.index('super.onViewCreated(')
reset = (common/'PrefsConfigurator.java').read_text('utf-8')
assert 'performReset(fragment, xmlResId);' in reset.split('void reset(')[1].split('}')[0]
reload = reset.split('void performReset(')[1].split('}')[0]
assert reload.index('fragment.addPreferencesFromResource(') < reload.index('Os4FeatureStatus.apply(')

# 只模拟界面属性，任何额外持久化依赖均会使编译失败。
files = {
'android/text/TextUtils.java': '''package android.text;
public class TextUtils {
 public static boolean isEmpty(CharSequence s){return s==null||s.length()==0;}
 public static CharSequence concat(CharSequence... s){return String.join("",s);}
}''',
'androidx/preference/Preference.java': '''package androidx.preference;
public class Preference {
 public int changes; public String key; public CharSequence title; public boolean visible=true, single=true;
 public String getKey(){return key;}
 public CharSequence getTitle(){return title;}
 public boolean isVisible(){return visible;}
 public void setTitle(CharSequence value){title=value;changes++;}
 public void setVisible(boolean value){visible=value;changes++;}
 public void setSingleLineTitle(boolean value){single=value;changes++;}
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
 static final String MARK="部分功能可用";
 static void check(String key,boolean hidden,boolean partial){
  assert isHidden(key)==hidden && isPartial(key)==partial:key;
  assert label(key,null)==null && label(key,"").length()==0:key;
  var title=label(key,"示例").toString();
  assert title.contains("示例") && title.contains(MARK)==partial:key;
  assert title.equals(label(key,title).toString()):key;
  if(!partial) assert title.equals("示例"):key;
  var root=new PreferenceGroup(); var inner=new PreferenceGroup(); root.rows.add(inner);
  var p=new Preference(); p.key=key; p.title="示例"; inner.rows.add(p);
  var old=new Preference(); old.key=key; old.visible=false; old.title="已隐藏"; root.rows.add(old);
  var empty=new Preference(); empty.key=key; inner.rows.add(empty);
  apply(root); int changes=p.changes; apply(root);
  assert changes==p.changes && empty.single && empty.changes==(hidden?1:0):key;
  assert !old.visible && p.visible==!hidden && empty.visible==!hidden : key;
  assert empty.title==null && title.contentEquals(p.title) && p.single==!partial:key;
  assert root.rows.size()==2 && inner.rows.size()==2:key;
 }
 public static void main(String[] args){
  boolean on=Boolean.parseBoolean(args[0]); Os4FeatureStatus.initialize(on);
  apply(null); check(null,false,false); check("",false,false); check("prefs_key_unknown_test",false,false);
  for(int i=1;i<args.length;i++){
   var entry=args[i].split("=",2);
   check(entry[0],on&&entry[1].equals("HIDDEN"),on&&entry[1].equals("PARTIAL"));
  }
 }
}'''}
with tempfile.TemporaryDirectory() as tmp:
    for name, body in files.items():
        path = Path(tmp, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')
    subprocess.run(['javac','--release','17','-encoding','UTF-8','-d',tmp,source.resolve(),*files],cwd=tmp,check=True)
    for enabled in ('false','true'):
        subprocess.run(['java','-ea','-cp',tmp,'Check',enabled,*(k+'='+v for k,v in groups.items())],cwd=tmp,check=True)
print('通过，隐藏',list(groups.values()).count('HIDDEN'),'项，部分功能可用',list(groups.values()).count('PARTIAL'),'项。')
