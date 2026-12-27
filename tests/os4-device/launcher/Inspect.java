// SPDX-License-Identifier: AGPL-3.0-or-later
package org.hyperceiler.tests.launcher;

import android.accessibilityservice.AccessibilityServiceInfo;
import android.app.Instrumentation;
import android.app.UiAutomation;
import android.graphics.Rect;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.accessibility.AccessibilityNodeInfo;

import java.util.Set;

/** Read-only measurement of the active launcher page. No icon titles or screenshots. */
public final class Inspect extends Instrumentation {
    private static final String HOME = "com.miui.home";
    private static final Set<String> IDS = Set.of("workspace", "screen_content",
            "widget_container", "folder", "icon_icon", "hotseat");
    private boolean workspace;
    private final StringBuilder rows = new StringBuilder();

    @Override public void onCreate(Bundle options) {
        super.onCreate(options);
        start();
    }

    private void visit(AccessibilityNodeInfo node, boolean dock, int depth) {
        if (node == null || depth > 40 || !HOME.equals(node.getPackageName())) return;
        String raw = node.getViewIdResourceName();
        if (raw != null) {
            String key = raw.substring(raw.lastIndexOf('/') + 1);
            dock |= "hotseat".equals(key);
            if (IDS.contains(key) && node.isVisibleToUser()) {
                Rect box = new Rect();
                node.getBoundsInScreen(box);
                if (!box.isEmpty()) {
                    workspace |= "workspace".equals(key);
                    rows.append("\nview ").append(dock && "icon_icon".equals(key) ? "dock_icon" : key)
                            .append(" ").append(box.left).append(" ").append(box.top)
                            .append(" ").append(box.right).append(" ").append(box.bottom);
                }
            }
        }
        for (int i = 0; i < node.getChildCount(); i++) visit(node.getChild(i), dock, depth + 1);
    }

    @Override public void onStart() {
        UiAutomation ui = getUiAutomation();
        AccessibilityServiceInfo info = ui.getServiceInfo();
        info.flags |= AccessibilityServiceInfo.FLAG_REPORT_VIEW_IDS;
        ui.setServiceInfo(info);
        SystemClock.sleep(300);
        visit(ui.getRootInActiveWindow(), false, 0);
        Bundle out = new Bundle();
        out.putString("stream", workspace ? rows.append('\n').toString() : "No visible workspace\n");
        finish(workspace ? -1 : 0, out);
    }
}
