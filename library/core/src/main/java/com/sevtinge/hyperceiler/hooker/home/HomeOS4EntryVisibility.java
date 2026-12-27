package com.sevtinge.hyperceiler.hooker.home;

import com.sevtinge.hyperceiler.core.R;

/** Keep the search index consistent with the OS4-only runtime preference replacements. */
public final class HomeOS4EntryVisibility {
    private HomeOS4EntryVisibility() {}

    public static boolean isHidden(int xml, String key, boolean xmlHidden, boolean os4) {
        if (key == null) return xmlHidden;
        if (!os4) {
            // These controls are only made visible by the OS4 settings pages.
            if (xml == R.xml.home_layout && ("prefs_key_home_layout_hotseats_margin_horizontal_enable".equals(key)
                || "prefs_key_home_layout_hotseats_margin_horizontal".equals(key))) return true;
            if (xml == R.xml.home_drawer && "prefs_key_home_drawer_hide_search".equals(key)) return true;
            if (xml == R.xml.home_title_new && "prefs_key_home_title_title_color_enable".equals(key)) return true;
            if (xml == R.xml.home_recent && ("prefs_key_home_recent_hide_text".equals(key)
                || "prefs_key_home_recent_card_haptic".equals(key)
                || "prefs_key_home_recent_card_close_haptic".equals(key)
                || "prefs_key_home_recent_card_haptic_strength".equals(key)
                || "home_recent_haptic_effects".equals(key))) return true;
            return xmlHidden;
        }
        if (xml == R.xml.home_title_new) {
            if ("prefs_key_home_title_icon_size_enable".equals(key)
                || "prefs_key_home_title_icon_size".equals(key)) return true;
            if ("prefs_key_home_layout_icon_scale_enable".equals(key)
                || "prefs_key_home_layout_icon_scale".equals(key)
                || "prefs_key_home_layout_small_folder_scale_enable".equals(key)
                || "prefs_key_home_layout_small_folder_scale".equals(key)
                || "prefs_key_home_layout_big_folder_scale_enable".equals(key)
                || "prefs_key_home_layout_big_folder_scale".equals(key)
                || "prefs_key_home_layout_medium_folder_horizontal_scale_enable".equals(key)
                || "prefs_key_home_layout_medium_folder_horizontal_scale".equals(key)
                || "prefs_key_home_layout_medium_folder_vertical_scale_enable".equals(key)
                || "prefs_key_home_layout_medium_folder_vertical_scale".equals(key)
                || "prefs_key_home_layout_widget_scale_enable".equals(key)
                || "prefs_key_home_layout_widget_scale".equals(key)) return false;
        } else if (xml == R.xml.home_layout) {
            // HomeLayoutSettings removes this entire category on OS4. Its
            // children are still present in the XML read by the search index.
            if ("prefs_key_home_layout_searchbar_title".equals(key)
                || "prefs_key_home_layout_searchbar_width_enable".equals(key)
                || "prefs_key_home_layout_searchbar_width".equals(key)
                || "prefs_key_home_layout_searchbar_margin_bottom_enable".equals(key)
                || "prefs_key_home_layout_searchbar_margin_bottom".equals(key)
                || "prefs_key_home_layout_icon_scale_enable".equals(key)
                || "prefs_key_home_layout_icon_scale".equals(key)
                || "prefs_key_home_layout_recents_hide_clear".equals(key)
                || "prefs_key_home_layout_recents_no_clear".equals(key)) return true;
        } else if (xml == R.xml.home_dock) {
            if ("prefs_key_home_dock_bg_all_app".equals(key)
                || "prefs_key_home_dock_bg_custom".equals(key)
                || "prefs_key_home_dock_bg_color".equals(key)) return true;
        } else if (xml == R.xml.home_drawer) {
            if ("prefs_key_home_drawer_blur".equals(key)) return true;
        } else if (xml == R.xml.home_recent) {
            if ("prefs_key_home_recent_unlock_pin".equals(key)
                || "prefs_key_home_recent_hide_clean_up".equals(key)
                || "prefs_key_always_show_clean_up".equals(key)) return true;
            if ("prefs_key_home_recent_clear_action_os4".equals(key)) return false;
        }
        return xmlHidden;
    }
}
