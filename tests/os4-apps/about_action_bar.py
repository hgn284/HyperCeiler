# SPDX-License-Identifier: AGPL-3.0-or-later
"""用关于页和版本卡原方法核对独立页面、首页以及恢复显示的行为。"""
from pathlib import Path
import subprocess
import tempfile

base = Path(__file__).resolve().parents[2] / 'app/src/main/java/com/sevtinge/hyperceiler/about'
fragment = (base / 'AboutSettingsFragment.java').read_text('utf8')
card = (base / 'widget/VersionCard.java').read_text('utf8')


def method(text, signature):
    assert text.count(signature) == 1
    start = text.index(signature)
    return text[start:text.index('\n    }', start) + 6]


create = method(fragment, 'public View onCreateView(')
assert 'getAppCompatActionBar().' not in fragment
assert 'setCardClickView(' not in create
assert fragment.count('mCards.add(') == 1 and 'mCards.add(' in create
assert 'mCards.clear()' in method(fragment, 'public void onDestroyView(')
assert 'mActionBar != null && mBgEffectView != null' in card
fragment_methods = '\n'.join(method(fragment, name) for name in (
    'public void onStart(', 'private void initCardView(', 'public void onScrollChange(', 'private void setActionBar('))
card_methods = '\n'.join(method(card, name) for name in (
    'public void setCardClickView(', 'public void performLogoAnimation(', 'public void refreshUpdateStatus(',
    'public void setScrollValue(', 'public void stopLogoAnimation(', 'public void setAnimation('))

# 替身记录真实方法的调用，不绘制界面。动画参数为空时必须立即暴露问题。
test = '''class Parent { public void onStart() {} }
class Check extends Parent {
    @interface Nullable {}
    static class R {
        static class id { static int scrollview=1, springview=2, version_card_click_view=3, update_hint_text=4; }
        static class string { static int navigation_about_title=5, app_version_update=6; }
    }
    static class View {
        int id, bindings, before, focus;
        String description;
        void setOnClickListener(Object o) { bindings++; }
        void setContentDescription(String value) { description=value; }
        void setAccessibilityTraversalBefore(int value) { before=value; }
        void setClickable(boolean value) {}
        void requestFocus() { focus++; }
        void removeAllViews() {}
        int getId() { return id; }
        void setTitle(String value) {}
    }
    static class ActionBar {
        int titles;
        View title, bar, expanded;
        View getTitleView(int n) { titles++; return title; }
        View getActionBarView() { return bar; }
        View getExpandTitle() { return expanded; }
        void setTitle(int value) {}
        void setExpandState(int value) {}
        void setResizable(boolean value) {}
    }
    static class Animator {}
    static class AnimatorSet extends Animator {
        int starts;
        void setDuration(long v) {}
        void setStartDelay(long v) {}
        void setInterpolator(Object o) {}
        void playTogether(Animator... a) {}
        void start() { starts++; }
        void end() {}
    }
    static class ObjectAnimator {
        static Animator ofFloat(View v,String k,float... values) { return new Animator(); }
    }
    static class DisplayUtils { static int dp2px(Object c,float f) { return 0; } }
    static class SettingsFeatures { static boolean isSplitTabletDevice() { return false; } }
    static class TextUtils { static boolean isEmpty(String s) { return s==null || s.isEmpty(); } }
    static class AboutAnimationController {
        int calls, alpha;
        static float getUpdateButtonMaxAlpha() { return 1; }
        void setActionBarAlpha(View v) { assert v!=null; alpha++; }
        void startAnimation(int y,View icon,View update,View version,View title,View bg) {
            assert title!=null && bg!=null; calls++;
        }
    }
    static class VersionCard {
        View mActionBar,mBgEffectView,mCardClickView,mUpdateText=new View(),mIconView=new View();
        View mVersionLayout=new View(),mRootView=new View();
        AnimatorSet mAnimatorSet=new AnimatorSet();
        Object mInterpolater,mDecelerateInterpolator;
        boolean mNeedStartAnim,mNeedUpdate;
        int mScrollValue,refresh;
        String mVersionName="版本", update="";
        AboutAnimationController mAboutAnimationController=new AboutAnimationController();
        AboutAnimationController getAboutAnimationController() { return mAboutAnimationController; }
        void refreshVersionName() { refresh++; }
        VersionCard getContext() { return this; }
        String getString(int id) { return "更新"; }
        String getUpdateInfo() { return update; }
        void initView() {}
        void invalidate() {}
''' + card_methods + '''
    }
    ActionBar bar;
    View mBgEffectView,mVersionCardClickView=new View();
    VersionCard mVersionCardView=new VersionCard();
    boolean isFirst=true,isReboot,mTabVisible;
    Object mHandler;
    int scrollValue,reads;
    ActionBar getAppCompatActionBar() { reads++; return bar; }
    void postIfViewAlive(View v,Runnable r) { if (v!=null) r.run(); }
    void startRuntimeShader() {}
    void prepareRuntimeShaderStaticFrame() {}
''' + fragment_methods + '''
    void run(int bits) {
        if ((bits&1)!=0) {
            bar=new ActionBar();
            if ((bits&2)!=0) bar.title=new View();
            if ((bits&4)!=0) bar.bar=new View();
            if ((bits&8)!=0) bar.expanded=new View();
        }
        if ((bits&16)!=0) mBgEffectView=new View();
        boolean update=(bits&32)!=0;
        VersionCard c=mVersionCardView;
        if (update) c.update="新版";
        onStart();
        onStart();
        assert reads==2 && c.refresh==2 && mVersionCardClickView.bindings==1;
        assert mVersionCardClickView.description.equals(update?"版本 , 更新":"版本");
        c.performLogoAnimation(true);
        assert c.mAnimatorSet.starts==(update?1:0);
        if (bar!=null && bar.bar!=null) {
            assert bar.bar.focus==2;
            assert bar.bar.before==(update?R.id.update_hint_text:R.id.version_card_click_view);
        }
        setActionBar();
        boolean title=bar!=null && bar.title!=null;
        assert c.mAboutAnimationController.alpha==(title?1:0);
        int n=reads;
        View v=new View();
        v.id=R.id.scrollview;
        onScrollChange(v,0,47,0,0);
        v.id=R.id.springview;
        onScrollChange(v,0,3,0,0);
        onScrollChange(v,0,-1,0,0);
        assert c.mScrollValue==50;
        assert c.mAboutAnimationController.calls==((title && mBgEffectView!=null)?2:0);
        assert reads-n==(mBgEffectView==null?0:2);
        bar=new ActionBar();
        bar.title=new View();
        bar.bar=new View();
        onStart();
        assert c.mAboutAnimationController.alpha==1 && mVersionCardClickView.bindings==1;
        mVersionCardClickView=null;
        onStart();
        mVersionCardView=null;
        onStart();
        onScrollChange(v,0,1,0,0);
    }
    public static void main(String[] args) {
        for(int mask=0;mask<64;mask++) new Check().run(mask);
        System.out.println("关于页标题栏、背景、更新状态及恢复的 64 组配置通过，重复启动不重复绑定。");
    }
}'''

with tempfile.TemporaryDirectory() as tmp:
    Path(tmp, 'Check.java').write_text(test, encoding='utf8')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', 'Check.java'], cwd=tmp, check=True)
    subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], cwd=tmp, check=True)
