/* SPDX-License-Identifier: AGPL-3.0-or-later */
package com.sevtinge.hyperceiler.common.utils;

import android.text.TextUtils;

import androidx.preference.Preference;
import androidx.preference.PreferenceGroup;
import androidx.preference.TwoStatePreference;

import java.util.function.BooleanSupplier;
import java.util.function.IntPredicate;

/**
 * 澎湃系统 4 的实测规则。确认不适用的开关要关闭，其他设置及其依赖保留原值。
 * 硬件不适用时只读，系统已提供相同功能时隐藏入口。未测和受阻沿用原规则。修复后须在原场景复测通过再移出清单。
 * 部分验证可能只覆盖设置操作，具体范围见每个设置键上方的说明。
 */
public final class Os4FeatureStatus {
    private static final int NORMAL = 0;
    private static final int HIDDEN = 1;
    // 仅在同一功能有成功和失败的真实对照时显示受限标记。没有样本的场景单独复测。
    private static final int PARTIAL = -1;
    private static final int AVAILABLE = 2;
    private static final String PARTIAL_LABEL = "（功能部分不可用）";
    private static final int TABLET_ONLY = 3;
    private static final int FOLD_ONLY = 4;
    private static final int NATIVE_HAPTIC = 5;
    public static final int GALLERY_NATIVE = 6;
    public static final int NATIVE_DOUBLE_PRESS = 7;
    public static final int NATIVE_AOD_TIME = 8;
    public static final int NATIVE_AOD_AON = 9;
    public static final int NATIVE_TAPLUS = 10;
    public static final int NATIVE_RECORDER = 11;
    public static final int NATIVE_THEME_IMPORT = 12;
    public static final int LEGACY_USB = 13;
    public static final int LEGACY_RESIZE = 14;
    public static final int LEGACY_HOME = 15;
    public static final int LEGACY_CAMERA = 16;
    public static final int LEGACY_RECORDER = 17;
    public static final int NATIVE_WALLPAPER = 18;
    public static final int NATIVE_VOLUME_BLUR = 19;
    public static final int NATIVE_POWER_RANK = 20;
    public static final int NATIVE_SETTINGS_ENTRIES = 21;
    public static final int NATIVE_HOME_BLUR = 22;
    public static final int NATIVE_HOME_NO_WORD = 23;
    public static final int HIDDEN_NATIVE_HOME = 24;
    public static final int CAPABILITY_LIMIT = HIDDEN_NATIVE_HOME + 1;
    private static final int LEGACY_STRONG_TOAST = CAPABILITY_LIMIT;
    private static final int HIDDEN_PHONE = LEGACY_STRONG_TOAST + 1;
    private static final String UNAVAILABLE = "（OS4不适用）";
    private static volatile boolean enabled;
    private static BooleanSupplier tablet;
    private static BooleanSupplier foldable;
    private static BooleanSupplier nativeHaptic;

    private static IntPredicate capabilities;

    private Os4FeatureStatus() {}

    /** 只接受明确的四代版本号，不以安卓版本、机型或异常属性推断。 */
    public static boolean isOs4Version(String code) {
        return "4".equals(code) || (code != null && code.matches("4[.][0-9]+"));
    }

    /** 在应用启动时确定系统版本，列表绑定和搜索时无需重复读取系统属性。 */
    public static void initialize(boolean os4, BooleanSupplier isTablet,
                                  BooleanSupplier isFoldable, BooleanSupplier hasHaptic) {
        initialize(os4, isTablet, isFoldable, hasHaptic, ignored -> false);
    }

    public static void initialize(boolean os4, BooleanSupplier isTablet,
                                  BooleanSupplier isFoldable, BooleanSupplier hasHaptic,
                                  IntPredicate hasCapability) {
        capabilities = hasCapability;
        tablet = isTablet;
        foldable = isFoldable;
        nativeHaptic = hasHaptic;
        enabled = os4;
    }

    /** 搜索与独立桌面入口共用启动时的版本判断，四代小版本也使用同一路由。 */
    public static boolean isOs4() {
        return enabled;
    }

    /** 四代平板保留手机实测失败的入口，搜索缓存也要区分两者。 */
    public static boolean isOs4Tablet() {
        return enabled && tablet.getAsBoolean();
    }

    private static boolean hidden(int state) {
        if (state == HIDDEN) return true;
        // 平板和折叠屏的桌面实现可能不同，按机型过滤显示，保留检索索引和配置。
        if (state == HIDDEN_PHONE) return !tablet.getAsBoolean() && !foldable.getAsBoolean();
        if (state == NATIVE_HAPTIC) return nativeHaptic.getAsBoolean();
        if (state == NATIVE_WALLPAPER || state == NATIVE_VOLUME_BLUR) return capabilities.test(state);
        if (state == NATIVE_POWER_RANK || state == NATIVE_SETTINGS_ENTRIES
            || state == NATIVE_HOME_BLUR || state == NATIVE_HOME_NO_WORD || state == HIDDEN_NATIVE_HOME) {
            return !tablet.getAsBoolean() && !foldable.getAsBoolean() && capabilities.test(state);
        }
        if (state < NATIVE_DOUBLE_PRESS || state > NATIVE_THEME_IMPORT) return false;
        if ((state == NATIVE_TAPLUS || state == NATIVE_AOD_TIME)
            && (tablet.getAsBoolean() || foldable.getAsBoolean())) return false;
        return capabilities.test(state);
    }

    private static boolean unavailable(int state) {
        return state == LEGACY_STRONG_TOAST
            || (state == TABLET_ONLY && !tablet.getAsBoolean())
            || (state == FOLD_ONLY && !foldable.getAsBoolean())
            || (state == LEGACY_HOME && !tablet.getAsBoolean() && !foldable.getAsBoolean() && capabilities.test(state))
            || ((state == GALLERY_NATIVE || state == LEGACY_USB || state == LEGACY_RESIZE
                || state == LEGACY_CAMERA || state == LEGACY_RECORDER) && capabilities.test(state));
    }

    public static boolean isUnavailable(String key) {
        return enabled && unavailable(status(key));
    }

    /** 仅供四代已移除、按设备能力恢复为只读说明的入口使用，旧系统沿用原有搜索结果。 */
    public static boolean hideReadOnlyEntry(String key) {
        return enabled && !unavailable(status(key));
    }

    /** 动态能力只影响当前显示。系统组件更新后，原本隐藏的条目仍可从本地索引找回。 */
    public static boolean isExcludedFromIndex(String key) {
        return enabled && status(key) == HIDDEN;
    }

    public static boolean isHidden(String key) {
        return enabled && hidden(status(key));
    }

    public static boolean isPartial(String key) {
        return enabled && status(key) == PARTIAL;
    }

    /** 搜索与推荐在一次绑定中共用一次能力判断，避免标题和可点击状态跨越缓存过期点。 */
    public enum Display {
        NORMAL(null, true), LIMITED(PARTIAL_LABEL, true), DISABLED(UNAVAILABLE, false), DETAIL(UNAVAILABLE, true);

        private final String suffix;
        public final boolean selectable;

        Display(String suffix, boolean selectable) {
            this.suffix = suffix;
            this.selectable = selectable;
        }

        public CharSequence label(CharSequence title) {
            return suffix == null ? title : appendLabel(title, suffix);
        }
    }

    public static Display display(String key) {
        if (!enabled) return Display.NORMAL;
        int state = status(key);
        if (state == PARTIAL) return Display.LIMITED;
        if (unavailable(state)) return Display.DISABLED;
        // 平板设置仍可进入只读详情。
        if ("prefs_key_system_framework_mipad".equals(key) && !tablet.getAsBoolean()) return Display.DETAIL;
        return Display.NORMAL;
    }

    public static CharSequence label(String key, CharSequence title) {
        return display(key).label(title);
    }

    private static CharSequence appendLabel(CharSequence title, String suffix) {
        if (TextUtils.isEmpty(title) || title.toString().contains(suffix)) return title;
        return TextUtils.concat(title, suffix);
    }

    public static void apply(PreferenceGroup screen) {
        if (enabled && screen != null) applyGroup(screen);
    }

    // 复用逐项标记的遍历结果。只折叠子项全部固定隐藏的无键分组，
    // 保留暂时不可见、依赖其他开关、按能力判断和稍后才填充的分组。
    private static boolean applyGroup(PreferenceGroup group) {
        int count = group.getPreferenceCount();
        int fixedHidden = 0;
        for (int i = 0; i < count; i++) {
            Preference item = group.getPreference(i);
            int state = status(item.getKey());
            if (hidden(state)) {
                if (state == HIDDEN) fixedHidden++;
                if (item.isVisible()) item.setVisible(false);
                continue;
            }
            boolean blocked = unavailable(state);
            if (blocked) {
                // 只处理能力判断明确不适用的开关，不能按控件是否置灰清空普通子项。
                if (item instanceof TwoStatePreference toggle && toggle.isChecked()) {
                    toggle.setChecked(false);
                }
                // 偏好列表会把带依赖的禁用项再次隐藏，仅解除本页只读项的依赖。
                if (!TextUtils.isEmpty(item.getDependency())) item.setDependency(null);
                // 原本无标题的网格滑杆也要能看到名称和不适用原因。
                if (item.getLayoutResource() == fan.preference.R.layout.miuix_preference_widget_seekbar_compat_no_title) {
                    item.setLayoutResource(fan.preference.R.layout.miuix_preference_widget_seekbar_compat);
                }
                item.setEnabled(false);
                item.setSelectable(false);
                if (!item.isVisible()) item.setVisible(true);
            }
            if (state == PARTIAL || blocked) {
                // 无标题滑杆由同组的开关标注，避免插入空标题或改变滑杆布局。
                CharSequence title = item.getTitle();
                CharSequence marked = appendLabel(title, blocked ? UNAVAILABLE : PARTIAL_LABEL);
                if (marked != title) {
                    item.setSingleLineTitle(false);
                    item.setTitle(marked);
                }
            }
            if (item instanceof PreferenceGroup child && applyGroup(child)
                    && item.getKey() == null && item.isVisible()) {
                item.setVisible(false);
            }
        }
        return count > 0 && fixedHidden == count;
    }

    private static int status(String key) {
        int state = rule(key);
        // 这些结论仅来自手机实测。平板保留原入口及依赖，组件自身的能力判断仍按当前设备执行。
        if ((state == HIDDEN || state == PARTIAL || state == LEGACY_STRONG_TOAST)
                && tablet.getAsBoolean()) return NORMAL;
        return state;
    }

    private static int rule(String key) {
        if (key == null) return NORMAL;
        switch (key) {
            // 已验证冷启动后桌面和底栏图标缩放及关闭复原。当前进程内调小未生效，原因是从百分之一百零三调回九十九后仍保持原宽，重启桌面才更新。
            case "prefs_key_home_layout_icon_scale":
            // 已验证冷启动后桌面和底栏图标缩放及关闭复原。当前进程内调小未生效，原因是从百分之一百零三调回九十九后仍保持原宽，重启桌面才更新。
            case "prefs_key_home_layout_icon_scale_enable":
            // 仅滑动模式初始隐藏，滑动时能显示，但翻页结束后未恢复隐藏，静置十六秒仍有圆点。
            case "prefs_key_home_other_seek_points":
            // 重载桌面后四项和六项切换正常。同进程收到新值后，首次开启仍显示四项，随后关闭并两次长按仍显示六项，菜单数量未及时刷新。
            case "prefs_key_home_other_shortcut_remove_restrictions":
                return PARTIAL;
            // 折叠屏网格需要折叠屏桌面，直板机没有折叠布局。
            case "prefs_key_home_layout_fold_grid_enable":
            // 折叠屏长边格数只作用于折叠布局，不能用直板机长边代替。
            case "prefs_key_home_layout_fold_major":
            // 折叠屏短边格数只作用于折叠布局，不能用直板机短边代替。
            case "prefs_key_home_layout_fold_minor":
                return FOLD_ONLY;

            // 短文本输出使用旧版测试接口，焦点通知页已按版本禁用，四代保留只读说明，不影响实际通知。
            case "prefs_key_system_ui_status_bar_strong_toast_test_short_text":
            // 长文本输出使用同一旧版测试接口，四代不能从此按钮触发，保留原有版本提示。
            case "prefs_key_system_ui_status_bar_strong_toast_test_long_text":
                return LEGACY_STRONG_TOAST;

            // 侧边栏解锁仅在平板的手机管家进程注册。直板手机保留只读说明，不改动原有开关和其他侧边栏选项。
            case "prefs_key_security_center_unlock_pad_sidebar":
            // 应用布局优化只在平板系统设置中注册，手机不加载对应规则，保留平板原有开关。
            case "prefs_key_system_settings_unlock_ui_mode":
            // 无极缩放手势只在平板系统界面初始化，手机没有对应的平板窗口手势。
            case "prefs_key_system_ui_disable_infinitymode_gesture":
            // 平板网格需要平板桌面，手机使用独立的网格配置。
            case "prefs_key_home_layout_pad_grid_enable":
            // 长边格数只被平板布局读取，手机端保留原配置。
            case "prefs_key_home_layout_pad_major":
            // 短边格数只被平板布局读取，手机端保留原配置。
            case "prefs_key_home_layout_pad_minor":
            // 横屏内边距仅在平板文件夹布局中读取，手机横屏不使用该值。
            case "prefs_key_home_folder_horizontal_padding_pad_h":
            // 竖屏内边距仅在平板文件夹布局中读取，手机竖屏不使用该值。
            case "prefs_key_home_folder_horizontal_padding_pad_v":
            // 驱动版本由平板触控笔驱动使用，手机没有对应的平板输入路径。
            case "prefs_key_mipad_input_bluetooth_version":
            // 解除蓝牙限制仅针对平板触控笔，普通手机蓝牙不适用。
            case "prefs_key_mipad_input_disable_bluetooth_new":
            // 忽略手势仅针对平板触控笔按键，手机没有对应按键处理路径。
            case "prefs_key_mipad_input_ingore_gesture":
            // 切换手指数依赖平板多指手势，手机使用不同的手势处理。
            case "prefs_key_mipad_input_need_finger_num":
            // 恢复退出键针对平板键盘映射，普通手机不使用该映射。
            case "prefs_key_mipad_input_restore_esc":
            // 日期格式只应用于平板独立日期时钟，手机时钟格式另设。
            case "prefs_key_system_ui_statusbar_clock_editor_p":
            // 手机状态栏没有平板独立日期时钟，隐藏选项仅针对平板。
            case "prefs_key_system_ui_statusbar_clock_pad_hide":
            // 加粗作用于平板独立日期时钟，手机没有该视图。
            case "prefs_key_system_ui_statusbar_clock_pad_bold":
            // 字号作用于平板独立日期时钟，手机没有该视图。
            case "prefs_key_system_ui_statusbar_clock_size_4":
            // 左边距作用于平板独立日期时钟，手机没有该视图。
            case "prefs_key_system_ui_statusbar_clock_left_margin_4":
            // 右边距作用于平板独立日期时钟，手机没有该视图。
            case "prefs_key_system_ui_statusbar_clock_right_margin_4":
            // 纵向偏移作用于平板独立日期时钟，手机没有该视图。
            case "prefs_key_system_ui_statusbar_clock_vertical_offset_4":
            // 更多网格选项和隐藏手势提示线只在旧版平板桌面注册，手机没有这组平板设置。
            case "prefs_key_home_other_mi_pad_enable_more_setting":
                return TABLET_ONLY;

            // 纯原生图库没有旧版超动态显示判断方法，混合包仍保留原开关。
            case "prefs_key_gallery_enable_hdr_enhanced":
            // 纯原生图库没有照片电影的旧版查询类，编辑器也未确认等价查询。
            case "prefs_key_gallery_enable_photo_movie":
            // 纯原生图库不加载旧版文字识别辅助类，无法套用原解锁规则。
            case "prefs_key_gallery_enable_ocr":
            // 纯原生图库没有旧版表格识别方法，原开关不能控制新入口。
            case "prefs_key_gallery_enable_ocr_form":
            // 纯原生图库的文档转换不再经过旧版辅助类，原开关对此路径不适用。
            case "prefs_key_gallery_enable_pdf":
            // 纯原生图库没有原规则依赖的用户信息构造方法，不能据此更改回收站保留时长。
            case "prefs_key_gallery_longer_trashbin_time":
                return GALLERY_NATIVE;

            // 系统已开启双指操作能力且传送门设置可达，关闭模块开关仍有单指和双指长按两项。
            case "prefs_key_content_extension_double_press":
                return NATIVE_DOUBLE_PRESS;

            // 原厂息屏组件已解除仅轻触显示的限制，无需重复覆盖同一特性位。屏幕另有限制时保留。
            case "prefs_key_aod_unlock_always_on_display_hyper":
                return NATIVE_AOD_TIME;

            // 原厂组件已读取智能息屏支持位且智能感知组件已启用，模块只重复开启同一位，不代表已验证传感器效果。
            case "prefs_key_aod_unlock_aon":
                return NATIVE_AOD_AON;

            // 直板手机在非电脑模式下可由系统直接打开传送门设置，其他形态保留原入口。
            case "prefs_key_content_extension_unlock_taplus":
                return NATIVE_TAPLUS;

            // 系统录屏已按原厂默认值启用播放音频支持，模块只重复设置同一属性，不代表每个应用都能录音。
            case "prefs_key_screenrecorder_force_support_playback_capture":
                return NATIVE_RECORDER;

            // 原厂本地主题页已直接提供导入按钮，旧版页尾的编号已指向其他控件，无需再次插入。
            case "prefs_key_theme_manager_restore_local_import":
                return NATIVE_THEME_IMPORT;

            // 原厂壁纸资源已允许超级壁纸，且主题设置页可用时，无需重复解锁。资源或入口不明时保留开关。
            case "prefs_key_miwallpaper_unlock_super_wallpaper":
                return NATIVE_WALLPAPER;
            // 原厂桌面关闭模块后仍在打开文件夹时模糊背景、关闭后还原。仅在对应桌面和系统模糊均可用时隐藏。
            case "prefs_key_home_folder_blur":
            // 关闭本项时原厂长按菜单已模糊周围的图标，收起后恢复。与文件夹共用同一套桌面和系统模糊判断。
            case "prefs_key_home_other_shortcut_background_blur":
                return NATIVE_HOME_BLUR;

            // 原厂桌面设置的“无字模式”可选“全部无字”，保留旧配置供其他桌面使用。
            case "prefs_key_home_drawer_font_hidden":
                return NATIVE_HOME_NO_WORD;

            // 原厂插件 18.3.2.91.0 的音量条模糊判定恒为真。关闭此项后四组底图仍有模糊，重复开启无额外效果。
            case "prefs_key_system_ui_plugin_enable_volume_blur":
                return NATIVE_VOLUME_BLUR;

            // 手机管家 13.8.1 原厂电池页在两个开关都关闭时已有五行排行、屏幕行和更多应用，展开后可见六行。
            // 开启旧规则只观察到详细数据分隔符前多余空格消失。隐藏重复的排行入口，保留原配置和独立的详细数据开关。
            case "prefs_key_security_center_power_consumption_ranking":
                return NATIVE_POWER_RANK;

            // 关闭解锁后，原厂设置仍能从首页进入小米澎湃 AI 并显示 AI 服务。只隐藏对应入口解锁项。
            case "prefs_key_system_settings_unlock_xiaomihyperai_entrance":
            // 关闭强制显示后，开发者选项仍提供设备默认、已启用、已停用三项。保留用户原有冻结策略。
            case "prefs_key_system_settings_apps_freezer":
                return NATIVE_SETTINGS_ENTRIES;

            // 两版原厂设置仍有旧选择器声明，但已无对应实现类，禁止弹窗规则不能在新页面生效。
            case "prefs_key_system_settings_usb_mode":
            // 新页面缺少旧模式映射，原反向充电编号已用于网络摄像头，不能照搬旧选项。
            case "prefs_key_system_settings_usb_mode_choose":
                return LEGACY_USB;

            // 两套已核实的系统界面与窗口库只有接口存根，缺少无极缩放所需的尺寸、策略及任务实现类。
            case "prefs_key_system_ui_force_freeform_resize":
                return LEGACY_RESIZE;

            // 两版原生桌面没有旧大文件夹预览容器，四代列数和缩放无法调整可点击的预览数量。
            case "prefs_key_home_big_folder_item_max_count":
            // 两版原生桌面缺少旧抽屉分类列表，隐藏搜索栏无法移除全部分页。
            case "prefs_key_home_drawer_all":
            // 两版原生桌面缺少旧抽屉网格条目，无法按条目类型移除编辑行。
            case "prefs_key_home_drawer_editor":
            // 两版原生桌面缺少旧抽屉字母索引，四代标题与搜索设置不处理拼音分组。
            case "prefs_key_home_drawer_pinyin":
            // 两版原生桌面不存在旧抽屉分类容器，底栏材质只作用于底栏。
            case "prefs_key_home_drawer_blur":
            // 旧抽屉父容器负责添加高级材质层，两版原生桌面均缺少该容器。
            case "prefs_key_home_drawer_blur_super":
            // 旧抽屉高级材质层不存在，圆角没有可绘制的目标。
            case "prefs_key_home_drawer_blur_super_radius":
            // 旧抽屉高级材质层不存在，背景颜色没有可填充的目标。
            case "prefs_key_home_drawer_blur_super_bg_color":
            // 模糊程度只在旧抽屉高级材质层读取，两版原生桌面均缺少此层。
            case "prefs_key_drawer_background_blur_degree":
            // 抽屉兼容依赖旧底栏背景的显示回调，原生底栏窗口不读取此项。
            case "prefs_key_home_dock_bg_all_app":
            // 旧底栏最近应用列表已不存在，四代底栏数量设置不控制最近应用图标。
            case "prefs_key_home_dock_disable_recents_icon":
            // 旧底栏隐藏回调已不存在，四代底栏布局和材质设置不会隐藏整栏。
            case "prefs_key_home_dock_hide_dock":
            // 旧上滑手势依赖原底栏控制器，四代手势没有只展示底栏的动作。
            case "prefs_key_home_dock_slide_up_only_show_dock":
            // 旧中等图标圆角计算入口已不存在，四代缩放参数不控制圆角。
            case "prefs_key_home_title_big_icon_corner":
            // 旧文件图标隐藏判断已不存在，四代隐藏应用页不控制该判断。
            case "prefs_key_home_title_disable_hide_file":
            // 旧主题图标隐藏判断仅在二、三代平板加载，已核实的四代直板原生桌面不加载此项。
            case "prefs_key_home_title_disable_hide_theme":
            // 旧默认主题图标判断已不存在，四代标题自定义不改变图标类型。
            case "prefs_key_home_title_fake_non_default_icon":
            // 旧下载动画的设备能力判断已不存在，四代新装标记不控制进度动画。
            case "prefs_key_home_title_download_animation":
            // 旧最近任务背景模糊实现已不存在，四代任务卡片颜色不控制背景模糊。
            case "prefs_key_home_recent_blur":
            // 旧卡片标题底部间距回调已不存在，四代标题横向偏移不改变底部间距。
            case "prefs_key_home_recent_fix_card_title_padding":
            // 旧小窗按钮文字控件已不存在，四代任务标题与小窗背景设置均不控制此按钮。
            case "prefs_key_home_recent_hide_freeform":
            // 旧拖动投送目标已不存在，四代底栏与分享菜单不处理该浮窗。
            case "prefs_key_home_recent_hide_world_circulate":
            // 旧手势切换时控制桌面图层的回调已不存在，四代退出动画只改变任务卡片。
            case "prefs_key_home_recent_show_launch":
            // 旧手势切换时的桌面图层回调已不存在，任务卡片透明度不改变桌面透明度。
            case "prefs_key_home_recent_show_launch_alpha":
            // 旧手势切换时的桌面图层回调已不存在，任务卡片尺寸不改变桌面缩放。
            case "prefs_key_home_recent_show_launch_size":
            // 旧内存计算与重绘入口已不存在，四代内存开关只控制原厂提示的显示。
            case "prefs_key_home_recent_show_real_memory":
            // 旧空列表文字控件已不存在，四代任务标题设置不处理空列表。
            case "prefs_key_home_recent_text":
            // 旧任务固定能力查询已不存在，四代任务卡片策略不控制应用固定。
            case "prefs_key_home_recent_unlock_pin":
            // 直板机的这两版纯原生桌面没有旧多开菜单类。系统能创建第二个任务，当前桌面却未接入独立的多开动作。
            case "prefs_key_home_other_tasks_shortcut_menu":
                return LEGACY_HOME;

            // 两版相机与配套的相机扩展库均缺少旧追焦能力类及工具类，保留其他版本的原有实现。
            case "prefs_key_camera_settings_track_eyes":
                return LEGACY_CAMERA;

            // 已核对的录音机没有旧水印绘制控件，笔记中的同名控件属于另一应用，不能代替录音机。
            case "prefs_key_sound_recorder_disable_ai_watermark":
                return LEGACY_RECORDER;

            // 测试通过
            case "prefs_key_system_framework_background_blur_supported":
            case "prefs_key_system_framework_disable_freeform_blacklist":
            case "prefs_key_system_framework_freeform_foreground_pin":
            case "prefs_key_system_framework_freeform_jump":
            case "prefs_key_system_framework_freeform_content_extension":
            case "prefs_key_system_framework_freeform_app_share":
            case "prefs_key_health_disable_splash_ad":
            case "prefs_key_market_disable_ads":
            case "prefs_key_market_disable_start_push_dialog":
            case "prefs_key_securityadd_disable_gb_ads":
            case "prefs_key_incallui_hide_crbt":
            case "prefs_key_browser_debug_mode":
            case "prefs_key_updater_diable_dialog":
            case "prefs_key_screenshot_unlock_copy_to_clipboard":
            case "prefs_key_aiasst_ai_captions":
            case "prefs_key_gallery_backup_server":
            case "prefs_key_phone_disable_remove_network_mode":
            case "prefs_key_phone_unlock_voice_link":
            case "prefs_key_phone_vice_slot_volte":
            case "prefs_key_phone_smart_dual_sim":
            case "prefs_key_powerkeeper_disable_get_display_ctrl_code":
            case "prefs_key_powerkeeper_lock_max_fps":
            case "prefs_key_powerkeeper_prevent_recovery_of_battery_optimization_whitelist":
            case "prefs_key_powerkeeper_gms_doze_fix":
            case "prefs_key_various_custom_refresh_rate":
            case "prefs_key_downloads_ui_always_show_link":
            case "prefs_key_system_framework_freeform_sticky":
            case "prefs_key_system_framework_freeform_count":
            case "prefs_key_home_other_portrait_reverse":
            case "prefs_key_system_framework_bypass_force_mi_appstore":
            case "prefs_key_system_framework_market_use_detailmini":
            case "prefs_key_system_framework_bypass_force_downloadui":
            case "prefs_key_system_framework_native_file_picker":
            case "prefs_key_security_center_disable_offline_info_manager":
            case "prefs_key_security_center_remove_low_battery_reminder":
            case "prefs_key_security_center_game_performance_wild_mode":
            case "prefs_key_contacts_business_hall_ad_block":
            case "prefs_key_contacts_disable_offline_info_manager":
            case "prefs_key_various_theme_disable_ads":
            case "prefs_key_remotecontroller_disable_ad":
            case "prefs_key_photopicker_disable_reroute":
            case "prefs_key_home_dock_unlock_style":
            case "prefs_key_system_ui_unlock_all_focus":
            case "prefs_key_system_framework_allow_manage_all_notifications":
            case "prefs_key_calendar_unlock_subscription":
            case "prefs_key_disable_mishare_auto_off":
            case "prefs_key_various_fuck_xlDownload":
            case "prefs_key_miui_package_installer_apk_info":
            case "prefs_key_camera_unlock_4k60":
            case "prefs_key_camera_cloud_watermark":
            case "prefs_key_mediaeditor_unlock_cloud_custom_photo":
            case "prefs_key_security_center_power_saver":
            case "prefs_key_security_center_privacy_thumbnail_blur":
            case "prefs_key_mediaeditor_custom_watermark":
            case "prefs_key_theme_manager_unlock_ai_wallpaper":
            case "prefs_key_camera_black_leica":
            case "prefs_key_voicetrigger_accuracy_percent":
            case "prefs_key_mediaeditor_unlock_aigc":
            case "prefs_key_theme_manager_force_video_wallpaper_loop":
            case "prefs_key_notes_disable_ai_watermark":
            case "prefs_key_system_ui_lock_screen_not_disturb_mode":
                return AVAILABLE;

            // 系统设置已原生提供清脆和坚实两种触感时，无需重复解锁。旧触感页面仍保留入口。
            case "prefs_key_system_settings_novelty_haptic":
                return NATIVE_HAPTIC;

            // 四代直板机不再使用旧的横三宫格背景视图，开关没有改变实际背景。
            case "prefs_key_home_big_folder_icon_bg_2x1":
            // 横三宫格背景编辑依赖旧视图，随开关隐藏。
            case "prefs_key_home_big_folder_icon_bg_2x1_custom":
            // 横三宫格宽度从 145 调到 84 后重启桌面，实际背景宽度不变。
            case "prefs_key_home_big_folder_icon_bg_width_2x1":
            // 横三宫格高度从 62 调到 112 后重启桌面，实际背景高度不变。
            case "prefs_key_home_big_folder_icon_bg_height_2x1":
            // 四代直板机不再使用旧的竖三宫格背景视图，开关没有改变实际背景。
            case "prefs_key_home_big_folder_icon_bg_1x2":
            // 竖三宫格背景编辑依赖旧视图，随开关隐藏。
            case "prefs_key_home_big_folder_icon_bg_1x2_custom":
            // 竖三宫格宽度从 62 调到 116 后重启桌面，实际背景宽度不变。
            case "prefs_key_home_big_folder_icon_bg_width_1x2":
            // 竖三宫格高度从 145 调到 88 后重启桌面，实际背景高度不变。
            case "prefs_key_home_big_folder_icon_bg_height_1x2":
            // 四代直板机已改用普通图标缩放，旧的图标大小开关不再控制桌面图标。
            case "prefs_key_home_title_icon_size_enable":
            // 旧图标大小从 128 调到 243 后桌面图标未变，保留旧系统设置值。
            case "prefs_key_home_title_icon_size":
            // 四代直板机桌面未接入旧文字控件的滚动逻辑。关闭、开启、还原后长标题始终截断且不滚动。
            case "prefs_key_home_title_title_marquee":
                return HIDDEN_PHONE;

            // 桌面启动动画的两层遮罩参数固定为非零后，总开关未改变原厂模糊和暗度。
            case "prefs_key_home_title_app_blur_enable":
            // 首层半径在 0 和 30 之间切换后，原厂模糊仍达到 120，图标清晰度未随设置变化。
            case "prefs_key_home_title_app_blur_radius":
            // 首层暗度由 0 改为 100 后，原厂暗度仍达到 1.0，同一进度的图标没有按设置变暗。
            case "prefs_key_home_title_app_dim_alpha":
            // 智能助理滑入后，将负一屏模糊半径从 0 调到 150 再归零，两侧背景的清晰度没有相应变化。
            case "prefs_key_home_title_minus_blur_radius":
            // 智能助理滑入后，将负一屏暗度从 0 调到 220 再归零，两侧背景没有按设置变暗。
            case "prefs_key_home_title_minus_dim_alpha":
            // 原厂长按菜单已模糊背景，但底板不透明度在 255、80、255 间切换时，四个快捷项左右内缘的颜色均未变化。
            case "prefs_key_home_other_shortcut_background_blur_custom":
            // 四代原生桌面未接入旧版返回区域限制。开启后从屏幕上部边缘滑动仍然返回，与关闭时相同。
            case "prefs_key_home_navigation_disable_full_screen_back_gesture":
            // 四代原生桌面没有沿用旧版进度计算。开启后左右侧滑动 280 像素即达到满进度，行程没有延长。
            case "prefs_key_home_navigation_predictive_progress":
            // 四代原生桌面未接入旧版触觉控制。实测禁用后仍振动，增强后每次滑返仍仅有一次桌面振动。
            case "prefs_key_home_gesture_back_haptic":
            // 四代原生桌面仍按提供方声明限制调节。可调组件能拉伸一行，固定组件在打开解除限制并重启桌面后仍没有调节手柄。
            case "prefs_key_home_widget_resizable":
            // 四代原生桌面未使用旧版宿主圆角回调。两种安卓小部件依次设为 0、30、0 dp 并重启桌面，四角始终没有裁切。
            case "prefs_key_home_widget_corner_radius":
                return HIDDEN_NATIVE_HOME;

            // 已确认适配失败，隐藏对应入口。
            // 已用翻页和隐藏模式定位真实指示器，开启底部边距后，圆点位置仍未变化。
            case "prefs_key_home_layout_indicator_margin_bottom_enable":
            // 底部边距从 64 调到 76 后重启桌面，指示器仍在同一纵坐标，当前布局未应用此参数。
            case "prefs_key_home_layout_indicator_margin_bottom":
            // 四代桌面把原搜索栏的两个参数位改给页面指示器，开启旧宽度开关不会改变搜索栏。
            case "prefs_key_home_layout_searchbar_width_enable":
            // 宽度设为 8 和 44 dp 后重启桌面，搜索栏宽度均为 1322 像素。
            case "prefs_key_home_layout_searchbar_width":
            // 四代桌面已跳过旧边距配置，开启底部边距开关后搜索栏仍在原位。
            case "prefs_key_home_layout_searchbar_margin_bottom_enable":
            // 底部边距设为 22 和 53 dp 后重启桌面，搜索栏下边缘均在第 3053 像素处。
            case "prefs_key_home_layout_searchbar_margin_bottom":
            // 四代桌面未注册小文件夹旧背景视图。关闭、开启和恢复后，实机图标背景十帧一致。
            case "prefs_key_home_small_folder_icon_bg":
            // 这是小文件夹图标背景的编辑入口，随父项隐藏，保留旧版背景参数。
            case "prefs_key_home_small_folder_icon_bg_custom":
            // 四代未使用旧视图的尺寸参数。小文件夹背景设为 36、84、56 dp，实机区域均未变化。
            case "prefs_key_home_small_folder_icon_bg_size":
            // 四代未注册九宫格旧背景视图。开关和还原后，图标之间四条空隙的八帧像素均相同。
            case "prefs_key_home_big_folder_icon_bg":
            // 这是九宫格背景编辑入口，只跟随九宫格父项隐藏，不影响横、竖三宫格。
            case "prefs_key_home_big_folder_icon_bg_custom":
            // 九宫格宽度从 94 调到 190 dp，横向背景不变。四代未读取旧视图宽度。
            case "prefs_key_home_big_folder_icon_bg_width":
            // 九宫格高度从 190 调到 94 dp，纵向背景不变。四代未读取旧视图高度。
            case "prefs_key_home_big_folder_icon_bg_height":
            // 四代没有旧文件夹背景视图。打开同一文件夹，纯色、渐变和冷启动还原后两侧与底部均相同。
            case "prefs_key_home_folder_shade":
            // 纯色强度从 15% 切到 90% 后两侧及底部未变化，四代没有应用颜色覆盖的强度参数。
            case "prefs_key_home_folder_shade_level":
            // 四代原生桌面没有接入旧弹簧动画。开关和四组参数冷启后，同一文件夹的开合曲线未跟随设置变化。
            case "prefs_key_home_folder_animation":
            // 同一速度下把打开回弹从 50 调至 150，未观察到可重复的回弹变化，旧阻尼参数无接收方。
            case "prefs_key_home_folder_anim_1":
            // 打开慢放从 10 调至 60，画面变化的中段用时仍约 173 毫秒，未接入旧响应参数。
            case "prefs_key_home_folder_anim_2":
            // 同一速度下切换两端的关闭回弹幅度，收拢轨迹未随设置改变，旧阻尼回调未注册。
            case "prefs_key_home_folder_anim_3":
            // 关闭慢放从 10 调至 60，收拢中段仍约 287 毫秒，四代没有读取该参数。
            case "prefs_key_home_folder_anim_4":
            // 四代桌面未注册旧壁纸模糊回调。仅开启常驻模糊后，文件夹闭合和返回时两侧壁纸与原始关闭一致。
            case "prefs_key_home_other_always_blur_launcher_wallpaper":
            // 四代没有旧桌面的快速模糊倍率入口。相同文件夹展开时，半径设为零和三倍的两侧背景完全一致。
            case "prefs_key_home_other_blur_radius":
            // 调低返回手势区域后，两侧中上方仍触发返回，触控边界未随高度变化。
            case "prefs_key_home_navigation_back_area_height":
            // 放大返回手势区域后，左右两边的返回触发边界均未随倍率扩大。
            case "prefs_key_home_navigation_back_area_width":
            // 文件夹左右边距随档位变化，但两档绝对坐标均超差，无法按指定边距定位。
            case "prefs_key_home_folder_horizontal_padding":
            // 文件夹占满屏幕宽度仅在重启桌面后生效，原进程收到新值后内容宽度仍不变。
            case "prefs_key_home_folder_width":
            // 划卡时卡片仍缩小且对比度下降，开关前后读数相同。当前桌面缺少划卡动画所需的处理入口。
            case "prefs_key_home_recent_modify_animation":
            // 切换卡片标题栏水平位置后，图标中心到卡片左缘的距离仍为七十一像素，未随档位移动。
            case "prefs_key_task_view_header_horizontal_offset":
            // 分别选择品红和青绿，普通桌面与底栏的标题均未显示指定颜色。
            case "prefs_key_home_title_title_color":
            // 新装图标可显示短标题，但已有图标改成长标题后仍显示旧标题，无法即时刷新。
            case "prefs_key_home_title_title_icontitlecustomization":
            // 关闭自定义应用标题后配置条目已清空，已有图标仍未恢复原始标题。
            case "prefs_key_home_title_title_icontitlecustomization_onoff":
            // 开启自定义文字颜色后，两种测试色在桌面和底栏标题均未检出，开关未产生预期效果。
            case "prefs_key_home_title_title_color_enable":
            // 单独开启迪士尼公主后，相册编辑器未出现独立水印分类。同页另外两项能显示入口，只隐藏本项。
            case "prefs_key_mediaeditor_unlock_princess_some_func":
            // 普通磁贴在冷暖底板上都有轻微色变，但色差与背景响应均未达标，无法确认高级模糊效果。
            case "prefs_key_system_ui_control_center_tile_super_blur":
            // 天气动画从默认依次切换低、中、高再恢复，渲染器五次均使用高档，低档与中档未生效。
            case "prefs_key_weather_device_level":
                return HIDDEN;

            // 测试通过
            case "prefs_key_gallery_enable_id_photo":
            case "prefs_key_gallery_enable_magic_matting":
            case "prefs_key_gallery_enable_video_editor":
            case "prefs_key_gallery_enable_video_post":
            case "prefs_key_aod_unlimited_lockscreen_sets":
            case "prefs_key_disable_security_center_sidebar_show_suggest":
            case "prefs_key_system_control_center_sunshine_new_mode_high":
            case "prefs_key_aicr_browser":
            case "prefs_key_aicr_modify_browser_copy":
            case "prefs_key_barrage_any_barrage":
            case "prefs_key_barrage_custom_barrage_length":
            case "prefs_key_barrage_global_enable":
            case "prefs_key_barrage_not_touchable":
            case "prefs_key_camera_custom_watermark":
            case "prefs_key_camera_custom_watermark_device":
            case "prefs_key_camera_custom_watermark_manufacturer":
            case "prefs_key_camera_unlock_leica":
            case "prefs_key_carlink_experience_apps":
            case "prefs_key_carlink_experience_apps_enable":
            case "prefs_key_carlink_experience_apps_mode_4":
            case "prefs_key_carlink_experience_apps_mode_7":
            case "prefs_key_carlink_prefer_phone_map":
            case "prefs_key_content_extension_browser":
            case "prefs_key_content_extension_link_open_mode":
            case "prefs_key_system_framework_enhance_recents_visibility":
            case "prefs_key_system_framework_clean_open_apps":
            case "prefs_key_system_framework_clean_open_menu":
            case "prefs_key_system_framework_clean_process_text_apps":
            case "prefs_key_system_framework_clean_process_text_menu":
            case "prefs_key_system_framework_clean_share_apps":
            case "prefs_key_system_framework_clean_share_menu":
            case "prefs_key_system_framework_volume_first_press":
            case "prefs_key_system_framework_volume_media_steps":
            case "prefs_key_system_framework_volume_media_steps_enable":
            case "prefs_key_gallery_enable_un_privacy_watermark":
            case "prefs_key_gallery_enable_un_privacy_watermark_value":
            case "prefs_key_home_animation_open_rate":
            case "prefs_key_home_animation_open_rate_enable":
            case "prefs_key_home_dock_add_blur":
            case "prefs_key_home_dock_bg_color":
            case "prefs_key_home_drawer_hide_search":
            case "prefs_key_home_folder_auto_close":
            case "prefs_key_home_gesture_enable":
            case "prefs_key_home_folder_vertical_spacing":
            case "prefs_key_home_folder_vertical_spacing_enable":
            case "prefs_key_home_layout_hotseats_margin_bottom":
            case "prefs_key_home_layout_hotseats_margin_bottom_enable":
            case "prefs_key_home_layout_hotseats_margin_horizontal":
            case "prefs_key_home_layout_hotseats_margin_horizontal_enable":
            case "prefs_key_home_layout_unlock_grids_new":
            case "prefs_key_home_layout_workspace_padding_bottom":
            case "prefs_key_home_layout_workspace_padding_bottom_enable":
            case "prefs_key_home_layout_workspace_padding_horizontal":
            case "prefs_key_home_layout_workspace_padding_horizontal_enable":
            case "prefs_key_home_layout_workspace_padding_top":
            case "prefs_key_home_layout_workspace_padding_top_enable":
            case "prefs_key_home_is_rust_no_support":
            case "prefs_key_home_other_home_mode":
            case "prefs_key_home_title_hide_report_text":
            case "prefs_key_home_widget_allow_moved_to_minus_one_screen":
            case "home_recent_haptic_effects":
            case "prefs_key_home_recent_card_haptic":
            case "prefs_key_home_layout_recents_no_clear":
            case "prefs_key_home_recent_clear_action_os4":
            case "prefs_key_task_view_corners":
            case "prefs_key_task_view_header_height":
            case "prefs_key_task_view_horizontal2":
            case "prefs_key_home_drawer_title_font_size":
            case "prefs_key_home_layout_medium_folder_horizontal_scale":
            case "prefs_key_home_layout_medium_folder_horizontal_scale_enable":
            case "prefs_key_home_layout_medium_folder_vertical_scale":
            case "prefs_key_home_layout_medium_folder_vertical_scale_enable":
            case "prefs_key_home_layout_widget_scale":
            case "prefs_key_home_layout_widget_scale_enable":
            case "prefs_key_lbe_paste_toast_custom":
            case "prefs_key_lbe_paste_toast_custom_close_button_text_custom":
            case "prefs_key_lbe_paste_toast_custom_toast_opacity":
            case "prefs_key_mediaeditor_unlock_custom_photo_frames_v2":
            case "prefs_key_mi_settings_show_fps":
            case "prefs_key_mishare_use_default_browser":
            case "prefs_key_personal_assistant_disable_lite_version":
            case "prefs_key_personal_assistant_unlock_widget_count_limit":
            case "prefs_key_personal_assistant_widget_widget_blur_opt":
            case "prefs_key_about_author":
            case "prefs_key_about_contributer":
            case "prefs_key_development_debug_mode":
            case "prefs_key_debug_mode_camera":
            case "prefs_key_debug_mode_home":
            case "prefs_key_debug_mode_home_edit":
            case "prefs_key_debug_mode_security":
            case "prefs_key_development_kill_app_name":
            case "prefs_key_development_kill_package":
            case "prefs_key_help_cant_see_apps_switch":
            case "prefs_key_layout_framework_incompatible":
            case "prefs_key_layout_framework_pending":
            case "prefs_key_layout_framework_service_error":
            case "prefs_key_textview_full_support_version":
            case "prefs_key_textview_not_support_version":
            case "diagnostics_export":
            case "prefs_key_back":
            case "prefs_key_reset":
            case "prefs_key_rest":
            case "prefs_key_settings_app_language":
            case "prefs_key_settings_float_nav":
            case "prefs_key_settings_hot_reload":
            case "prefs_key_settings_scope":
            case "prefs_key_settings_scope_sync":
            case "prefs_key_demo_safe_mode_enable":
            case "prefs_key_home_safe_mode_enable":
            case "prefs_key_security_center_safe_mode_enable":
            case "prefs_key_system_settings_ai_image_unlock_sr":
            case "prefs_key_system_settings_safe_mode_enable":
            case "prefs_key_system_ui_safe_mode_enable":
            case "prefs_key_quicksearchbox_use_default_browser":
            case "prefs_key_scanner_card":
            case "prefs_key_scanner_document":
            case "prefs_key_scanner_excel":
            case "prefs_key_scanner_ocr":
            case "prefs_key_scanner_ppt":
            case "prefs_key_scanner_translation":
            case "prefs_key_screenrecorder_save_to_movies":
            case "prefs_key_screenshot_device_customize":
            case "prefs_key_screenshot_save_mode_keep_both":
            case "prefs_key_screenshot_save_to_pictures":
            case "prefs_key_screenshot_unlock_minimum_crop_limit":
            case "prefs_key_screenshot_unlock_privacy_marking":
            case "prefs_key_security_center_unlock_screen_time":
            case "prefs_key_security_center_remove_conversation_bubble_settings_restriction":
            case "prefs_key_se_enable":
            case "prefs_key_security_center_blur_model_super":
            case "prefs_key_security_center_blurradius":
            case "prefs_key_security_center_color":
            case "prefs_key_security_center_dolby_open":
            case "prefs_key_security_center_hide_sidebar":
            case "prefs_key_security_center_invert_color":
            case "prefs_key_security_center_leave_open":
            case "prefs_key_security_center_remove_game_toast":
            case "prefs_key_security_center_sidebar_bgm_enable":
            case "prefs_key_security_center_sidebar_bgm_hook_route":
            case "prefs_key_security_center_sidebar_bgm_target_activity":
            case "prefs_key_security_center_sidebar_line_color":
            case "prefs_key_security_center_sidebar_line_color_dark":
            case "prefs_key_security_center_sidebar_line_color_default":
            case "prefs_key_security_center_sidebar_line_color_light":
            case "prefs_key_security_center_unlock_enhance_contours":
            case "prefs_key_security_center_unlock_memc":
            case "prefs_key_security_center_unlock_new_vb":
            case "prefs_key_security_center_unlock_s_resolution":
            case "prefs_key_sound_recorder_unlock_recording_scene":
            case "prefs_key_system_settings_international_build":
            case "prefs_key_system_settings_router_use_default_browser":
            case "prefs_key_system_control_center_old_enable":
            case "prefs_key_system_control_center_old_qs_columns":
            case "prefs_key_system_control_center_old_qs_columns_horizontal":
            case "prefs_key_system_control_center_old_qs_grid_columns":
            case "prefs_key_system_control_center_old_qs_grid_columns_horizontal":
            case "prefs_key_system_control_center_old_qs_rows":
            case "prefs_key_system_control_center_old_qs_rows_horizontal":
            case "prefs_key_system_ui_control_center_auto_clean_expand_notification":
            case "prefs_key_system_ui_control_center_disable_device_managed":
            case "prefs_key_system_ui_control_center_expand_notification_show_time":
            case "prefs_key_system_ui_control_center_mute_visible_notice":
            case "prefs_key_system_ui_control_center_notification_disable_transparent":
            case "prefs_key_system_ui_control_center_opt_notification_element_background_color":
            case "prefs_key_system_ui_control_center_opt_notification_element_background_color_advanced":
            case "prefs_key_system_ui_control_center_redirect_notice":
            case "prefs_key_system_ui_control_center_show_weather":
            case "prefs_key_system_ui_control_center_show_weather_city":
            case "prefs_key_system_ui_control_center_statusbar_blur":
            case "prefs_key_system_ui_control_center_zen_fix":
            case "prefs_key_system_ui_focus_notification_list":
            case "prefs_key_system_ui_shade_header_gradient_blur":
            case "prefs_key_system_ui_control_center_media_control_unlock_custom_actions":
            case "prefs_key_security_flash_light_switch":
            case "prefs_key_system_ui_control_center_brightness_icon_toggle_auto":
            case "prefs_key_system_ui_control_center_qs_open_color":
            case "prefs_key_system_ui_lock_screen_blur_button":
            case "prefs_key_system_ui_lock_screen_blur_button_bg_color":
            case "prefs_key_system_ui_lock_screen_blur_button_radius":
            case "prefs_key_system_ui_lock_screen_hyper_blur_button":
            case "prefs_key_system_ui_lock_screen_linkage_anim":
            case "prefs_key_system_ui_lock_screen_linkage_anim_off":
            case "prefs_key_system_ui_lock_screen_linkage_anim_on":
            case "prefs_key_system_ui_lock_screen_show_charging_cv":
            case "prefs_key_system_ui_lock_screen_show_spacing":
            case "prefs_key_system_ui_lock_screen_show_spacing_value":
            case "prefs_key_system_ui_show_battery_temperature":
            case "prefs_key_system_ui_show_charging_c_more":
            case "prefs_key_system_framework_other_rotation_button_int":
            case "prefs_key_system_framework_background_blur_toast":
            case "prefs_key_system_showpct_title":
            case "prefs_key_system_ui_notification_freeform":
            case "prefs_key_system_ui_status_bar_boot_fuse_reset_request":
            case "prefs_key_system_ui_status_bar_follow_enable":
            case "prefs_key_system_ui_status_bar_hide_icon":
            case "prefs_key_system_ui_statusbar_battery_detail_at_right":
            case "prefs_key_system_ui_statusbar_battery_detail_bold":
            case "prefs_key_system_ui_statusbar_battery_detail_custom_temp_path":
            case "prefs_key_system_ui_statusbar_battery_detail_enable":
            case "prefs_key_system_ui_statusbar_battery_detail_in_charge":
            case "prefs_key_system_ui_statusbar_battery_detail_temp_decimal":
            case "prefs_key_system_ui_statusbar_battery_detail_temp_source":
            case "prefs_key_system_ui_statusbar_battery_detail_update_spacing":
            case "prefs_key_system_ui_status_mobile_network_icon_style":
            case "prefs_key_system_ui_statusbar_mobile_network_icon_left_margin":
            case "prefs_key_system_ui_statusbar_mobile_network_icon_right_margin":
            case "prefs_key_system_ui_statusbar_mobile_network_icon_size":
            case "prefs_key_system_ui_statusbar_mobile_network_icon_vertical_offset":
            case "prefs_key_system_ui_statusbar_network_icon_enable":
            case "prefs_key_system_ui_status_bar_hide_smart_strong_toast":
            case "prefs_key_system_ui_status_bar_hide_icon_call_record":
            case "prefs_key_system_ui_status_bar_hide_icon_mute":
            case "prefs_key_system_ui_status_bar_hide_icon_speakerphone":
            case "prefs_key_system_ui_status_bar_hide_icon_stealth":
            case "prefs_key_system_ui_status_bar_icon_airplane":
            case "prefs_key_system_ui_status_bar_icon_alarm_clock":
            case "prefs_key_system_ui_status_bar_icon_bluetooth":
            case "prefs_key_system_ui_status_bar_icon_bluetooth_battery":
            case "prefs_key_system_ui_status_bar_icon_car":
            case "prefs_key_system_ui_status_bar_icon_headset":
            case "prefs_key_system_ui_status_bar_icon_hotspot":
            case "prefs_key_system_ui_status_bar_icon_location":
            case "prefs_key_system_ui_status_bar_icon_mic":
            case "prefs_key_system_ui_status_bar_icon_pad":
            case "prefs_key_system_ui_status_bar_icon_pc":
            case "prefs_key_system_ui_status_bar_icon_phone":
            case "prefs_key_system_ui_status_bar_icon_soundbox":
            case "prefs_key_system_ui_status_bar_icon_soundbox_group":
            case "prefs_key_system_ui_status_bar_icon_soundbox_group_stereo":
            case "prefs_key_system_ui_status_bar_icon_soundbox_screen":
            case "prefs_key_system_ui_status_bar_icon_tv":
            case "prefs_key_system_ui_status_bar_icon_vpn":
            case "prefs_key_system_ui_status_bar_icon_wireless_headset":
            case "prefs_key_system_ui_island_media_control_ambient_light":
            case "prefs_key_system_ui_island_media_control_ambient_light_opt":
            case "prefs_key_system_ui_island_media_control_artist_size":
            case "prefs_key_system_ui_island_media_control_background_mode":
            case "prefs_key_system_ui_island_media_control_control_color_anim":
            case "prefs_key_system_ui_island_media_control_inverse_color":
            case "prefs_key_system_ui_island_media_control_media_album_mode":
            case "prefs_key_system_ui_island_media_control_media_button":
            case "prefs_key_system_ui_island_media_control_media_button_actions_left_aligned":
            case "prefs_key_system_ui_island_media_control_media_button_custom":
            case "prefs_key_system_ui_island_media_control_media_button_hide_seamless":
            case "prefs_key_system_ui_island_media_control_media_button_layout_switch":
            case "prefs_key_system_ui_island_media_control_media_button_mode":
            case "prefs_key_system_ui_island_media_control_media_button_size_switch":
            case "prefs_key_system_ui_island_media_control_panel_background_blur":
            case "prefs_key_system_ui_island_media_control_progress_color_from_media":
            case "prefs_key_system_ui_island_media_control_progress_comet":
            case "prefs_key_system_ui_island_media_control_progress_corner_radius":
            case "prefs_key_system_ui_island_media_control_progress_mode":
            case "prefs_key_system_ui_island_media_control_progress_on":
            case "prefs_key_system_ui_island_media_control_progress_round":
            case "prefs_key_system_ui_island_media_control_progress_thickness":
            case "prefs_key_system_ui_island_media_control_progress_thumb_mode":
            case "prefs_key_system_ui_island_media_control_time_view_text_size":
            case "prefs_key_system_ui_island_media_control_title_margin":
            case "prefs_key_system_ui_island_media_control_title_padding":
            case "prefs_key_system_ui_island_media_control_title_size":
            case "prefs_key_system_ui_status_bar_icon_mobile_network_hide_card_1":
            case "prefs_key_system_ui_status_bar_icon_mobile_network_hide_card_2":
            case "prefs_key_system_ui_status_bar_icon_mobile_network_signal_mode":
            case "prefs_key_system_ui_status_bar_icon_volte":
            case "prefs_key_system_ui_status_bar_icon_vowifi":
            case "prefs_key_system_ui_status_bar_mobile_hide_roaming_icon":
            case "prefs_key_system_ui_status_bar_icon_show_mobile_network_type":
            case "prefs_key_system_ui_status_bar_mobile_indicator":
            case "prefs_key_system_ui_status_bar_mobile_type_custom":
            case "prefs_key_system_ui_statusbar_mobile_type_enable":
            case "prefs_key_system_ui_statusbar_mobile_type_font_size":
            case "prefs_key_system_ui_statusbar_mobile_type_font_weight":
            case "prefs_key_system_ui_statusbar_mobile_type_ga_right_margin":
            case "prefs_key_system_ui_statusbar_mobile_type_left":
            case "prefs_key_system_ui_statusbar_mobile_type_left_margin":
            case "prefs_key_system_ui_statusbar_mobile_type_right_margin":
            case "prefs_key_system_ui_statusbar_mobile_type_subscript_drop":
            case "prefs_key_system_ui_statusbar_mobile_type_subscript_size":
            case "prefs_key_system_ui_statusbar_mobile_type_vertical_offset":
            case "prefs_key_system_ui_statusbar_music_hide_aod":
            case "prefs_key_system_ui_statusbar_music_hide_clock":
            case "prefs_key_system_ui_statusbar_music_scroll_delay":
            case "prefs_key_system_ui_statusbar_music_show_aod_mode":
            case "prefs_key_system_ui_statusbar_music_show_app":
            case "prefs_key_system_ui_statusbar_music_show_notific":
            case "prefs_key_system_ui_statusbar_music_size_n":
            case "prefs_key_system_ui_statusbar_music_speed":
            case "prefs_key_system_ui_statusbar_music_switch":
            case "prefs_key_system_ui_statusbar_music_tip":
            case "prefs_key_system_ui_statusbar_music_width":
            case "prefs_key_system_ui_statusbar_clock_transition_anim":
            case "prefs_key_system_ui_statusbar_clock_avoid_island":
            case "prefs_key_system_ui_statusbar_clock_bold":
            case "prefs_key_updater_device":
            case "prefs_key_updater_enable_miui_version":
            case "prefs_key_updater_version_mode":
            case "prefs_key_various_updater_android_version":
            case "prefs_key_various_updater_big_version":
            case "prefs_key_various_updater_miui_version":
            case "prefs_key_various_updater_xms_version":
            case "prefs_key_various_aosp_ime_nav_bar_layout_end":
            case "prefs_key_various_aosp_ime_nav_bar_layout_start":
            case "prefs_key_various_unlock_ime_show_all":
            case "prefs_key_various_unlock_ime_style":
            case "prefs_key_various_unlock_ime_ui_count":
            case "prefs_key_custom_background_blur_enabled":
            case "prefs_key_custom_background_blur_radius":
            case "prefs_key_custom_background_color":
            case "prefs_key_custom_background_corner_radius":
            case "prefs_key_custom_background_enabled":
            case "prefs_key_voiceassist_remove_screen_trans_watermark":
            case "prefs_key_voiceassist_use_default_browser":
            case "prefs_key_voiceassist_wechat_screen_translation":
                return AVAILABLE;
            default:
                return NORMAL;
        }
    }
}
