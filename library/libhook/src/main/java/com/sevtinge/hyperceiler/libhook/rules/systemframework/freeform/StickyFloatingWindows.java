/*
 * This file is part of HyperCeiler.

 * HyperCeiler is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as
 * published by the Free Software Foundation, either version 3 of the
 * License.

 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU Affero General Public License for more details.

 * You should have received a copy of the GNU Affero General Public License
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.

 * Copyright (C) 2023-2026 HyperCeiler Contributions
 */
package com.sevtinge.hyperceiler.libhook.rules.systemframework.freeform;

import static com.sevtinge.hyperceiler.libhook.base.BaseHook.getAdditionalInstanceField;
import static com.sevtinge.hyperceiler.libhook.base.BaseHook.getSurroundingThis;
import static com.sevtinge.hyperceiler.libhook.base.BaseHook.setAdditionalInstanceField;

import android.app.ActivityOptions;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Rect;
import android.provider.Settings;
import android.util.Pair;

import com.sevtinge.hyperceiler.common.log.XposedLog;
import com.sevtinge.hyperceiler.common.utils.api.ProjectApi;
import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;

public class StickyFloatingWindows extends BaseHook {

    private static final String HOT_RELOAD_CONTEXT_KEY =
        "StickyFloatingWindows.systemContext";
    private static final String HOT_RELOAD_ATMS_KEY =
        "StickyFloatingWindows.activityTaskManagerService";
    public static ConcurrentHashMap<String, Pair<Float, Rect>> fwApps = new ConcurrentHashMap<>();
    private boolean mSystemReadyInitialized;

    @Override
    public void init() {
        final List<String> fwBlackList = new ArrayList<>();
        fwBlackList.add("com.miui.securitycenter");
        fwBlackList.add("com.miui.home");
        Context restoredContext = getHotReloadRuntimeState(HOT_RELOAD_CONTEXT_KEY, Context.class);
        Object restoredAtms = getHotReloadRuntimeState(HOT_RELOAD_ATMS_KEY, Object.class);
        if (restoredContext != null && restoredAtms != null) {
            initializeSystemReady(restoredAtms, restoredContext);
        }
        Class<?> MiuiMultiWindowUtils = findClass("android.util.MiuiMultiWindowUtils");
        // OS4: com.android.server.wm.MiuiFreeformServiceImpl#modifyLaunchActivityOptionIfNeed
        // (RootWindowContainer, ActivityOptions, Intent) -> ActivityOptions，3 参形状（真机 402 实证）。
        // OS3/405: com.android.server.wm.ActivityStarterInjector 同名方法为 8 参形状。
        // 两个挂点都保留，after 钩子内按 args.length 分支；旧 ROM 上未命中的挂点为空钩子不抛异常。
        IMethodHook modifyLaunchHandler = new IMethodHook() {
            @Override
            public void after(HookParam param) {
                Object[] args = param.getArgs();
                Intent intent;
                if (args.length == 8) {
                    // 旧形状：args[5]=intent, args[7]=ActivityRecord
                    intent = (Intent) args[5];
                    Object activityRecord = args[7];
                    Intent recordIntent = (Intent) getObjectField(activityRecord, "intent");
                    String recordPackageName = recordIntent.getComponent().getPackageName();
                    String packageName = intent.getComponent().getPackageName();
                    if (recordPackageName.equals(packageName)) {
                        // 如果是相同应用跳转就忽略,防止出现全屏应用跳转页面之后变成小窗的情况
                        return;
                    }
                } else if (args.length == 3) {
                    // OS4 形状：args[0]=RootWindowContainer, args[1]=ActivityOptions, args[2]=intent
                    // 无 ActivityRecord 参数，同应用跳转守卫降级为 best-effort：
                    // 用 RootWindowContainer#getTopResumedActivity 的 intent 比对包名，失败则放行。
                    intent = (Intent) args[2];
                    if (intent == null || intent.getComponent() == null) return;
                    try {
                        Object topActivity = callMethod(args[0], "getTopResumedActivity");
                        if (topActivity != null) {
                            Intent topIntent = (Intent) getObjectField(topActivity, "intent");
                            if (topIntent != null && topIntent.getComponent() != null
                                && topIntent.getComponent().getPackageName()
                                .equals(intent.getComponent().getPackageName())) {
                                return;
                            }
                        }
                    } catch (Throwable ignore) {
                        // best-effort 守卫失败时放行，不影响小窗主流程
                    }
                } else {
                    return;
                }
                if (intent == null || intent.getComponent() == null) return;
                ActivityOptions options = (ActivityOptions) param.getResult();
                String pkgName = intent.getComponent().getPackageName();
                if (fwBlackList.contains(pkgName)) return;
                Context mContext = null;
                try {
                    mContext = (Context) getObjectField(args[0], "mContext");
                } catch (Throwable ignore) {
                    try {
                        // 3 参形状下 args[0] 为 RootWindowContainer，经 mService 取 Context
                        mContext = (Context) getObjectField(getObjectField(args[0], "mService"), "mContext");
                    } catch (Throwable ignore2) {
                    }
                }
                if (mContext == null) {
                    XposedLog.w(TAG, getPackageName(), "modifyLaunch: cannot resolve Context");
                    return;
                }
                if (fwApps.containsKey(pkgName)) {
                    try {
                        if (MiuiMultiWindowUtils == null) {
                            XposedLog.e(TAG, getPackageName(), "Cannot find MiuiMultiWindowUtils class");
                            return;
                        }
                        options = patchActivityOptions(mContext, options, pkgName, MiuiMultiWindowUtils);
                        param.setResult(options);
                    } catch (Throwable t) {
                        XposedLog.w(TAG, "", t);
                    }
                }
            }
        };
        hookAllMethods("com.android.server.wm.ActivityStarterInjector", "modifyLaunchActivityOptionIfNeed", modifyLaunchHandler);
        hookAllMethods("com.android.server.wm.MiuiFreeformServiceImpl", "modifyLaunchActivityOptionIfNeed", modifyLaunchHandler);

        hookAllMethods("com.android.server.wm.ActivityTaskSupervisor", "startActivityFromRecents", new IMethodHook() {

            @Override
            public void before(HookParam param) {
                Object safeOptions = param.getArgs()[3];
                ActivityOptions options = (ActivityOptions) callMethod(safeOptions, "getOptions", param.getThisObject());
                String pkgName = getTaskPackageName(param.getThisObject(), (int) param.getArgs()[2], options);
                if (fwBlackList.contains(pkgName)) return;
                if (fwApps.containsKey(pkgName)) {
                    Context mContext = (Context) getObjectField(getObjectField(param.getThisObject(), "mService"), "mContext");
                    options = patchActivityOptions(mContext, options, pkgName, MiuiMultiWindowUtils);
                    setObjectField(safeOptions, "mOriginalOptions", options);
                    param.getArgs()[3] = safeOptions;
                    Intent intent = new Intent(ACTION_PREFIX + "dismissRecentsWhenFreeWindowOpen");
                    intent.putExtra("package", pkgName);
                    mContext.sendBroadcast(intent);
                }
            }
        });

        findAndHookMethod("com.android.server.wm.MiuiFreeFormGestureController$FreeFormReceiver", "onReceive", Context.class, Intent.class, new IMethodHook() {
            @Override
            public void before(HookParam param) {
                Intent intent = (Intent) param.getArgs()[1];
                String action = intent.getAction();
                if (action.equals("miui.intent.action_launch_fullscreen_from_freeform")) {
                    Object parentThis = getSurroundingThis(param.getThisObject());
                    setAdditionalInstanceField(parentThis, "skipFreeFormStateClear", true);
                }
            }
        });

        // OS4: notifyFullScreenWidnowModeStart 三版本均不存在；语义等价物为
        // MiuiFreeFormGestureController#moveFreeformToFullScreen(MiuiFreeFormActivityStack)（私有，402/405/OS3 实证存在）。
        // args[0]=stack；thisObject 仍为 GestureController，skipFreeFormStateClear 标志逻辑不变。
        // OS3 存在同名重载命中风险，getStackPackageName 以 try/catch 兜底。
        hookAllMethods("com.android.server.wm.MiuiFreeFormGestureController", "moveFreeformToFullScreen", new IMethodHook() {
            @Override
            public void before(HookParam param) {
                if (param.getArgs().length < 1) return;
                String pkgName;
                try {
                    pkgName = (String) callMethod(param.getArgs()[0], "getStackPackageName");
                } catch (Throwable ignore) {
                    return;
                }
                if (pkgName == null) return;
                Object skipClear = getAdditionalInstanceField(param.getThisObject(), "skipFreeFormStateClear");
                boolean skipFreeFormStateClear = false;
                if (skipClear != null) {
                    skipFreeFormStateClear = (boolean) skipClear;
                }
                if (!skipFreeFormStateClear) {
                    if (fwBlackList.contains(pkgName)) return;
                    if (fwApps.remove(pkgName) != null) {
                        storeFwAppsInSetting((Context) getObjectField(getObjectField(param.getThisObject(), "mService"), "mContext"));
                    }
                } else {
                    setAdditionalInstanceField(param.getThisObject(), "skipFreeFormStateClear", false);
                }
            }
        });

        // OS4: launchSmallFreeFormWindow 不存在；小窗启动入口为
        // ATMSService#launchMiniFreeFormWindowVersion2(int taskId, int cornerPosition, String reason, Rect fromRect)
        // 与 launchMiniFreeFormWindowTest(int taskId)（402/405/OS3 实证，locals 参数名确认）。
        // args[0]=taskId，后续路径与原逻辑同构：mMiuiFreeFormManagerService -> getMiuiFreeFormActivityStack -> getStackPackageName。
        IMethodHook launchMiniHandler = new IMethodHook() {
            @Override
            public void after(HookParam param) {
                int taskId = (int) param.getArgs()[0];
                Object mMiuiFreeFormManagerService = getObjectField(param.getThisObject(), "mMiuiFreeFormManagerService");
                if (mMiuiFreeFormManagerService == null) return;
                Object miuiFreeFormActivityStack = callMethod(mMiuiFreeFormManagerService, "getMiuiFreeFormActivityStack", taskId);
                if (miuiFreeFormActivityStack == null) return;
                String pkgName;
                try {
                    pkgName = (String) callMethod(miuiFreeFormActivityStack, "getStackPackageName");
                } catch (Throwable ignore) {
                    return;
                }
                if (pkgName == null || fwBlackList.contains(pkgName)) return;
                if (!fwApps.containsKey(pkgName)) {
                    fwApps.put(pkgName, new Pair<>(0f, null));
                    Context mContext = (Context) getObjectField(param.getThisObject(), "mContext");
                    storeFwAppsInSetting(mContext);
                }
            }
        };
        hookAllMethods("com.android.server.wm.ActivityTaskManagerService", "launchMiniFreeFormWindowVersion2", launchMiniHandler);
        hookAllMethods("com.android.server.wm.ActivityTaskManagerService", "launchMiniFreeFormWindowTest", launchMiniHandler);
        // 兼容旧形状（若存在则生效，缺失时为空钩子）
        hookAllMethods("com.android.server.wm.ActivityTaskManagerService", "launchSmallFreeFormWindow", new IMethodHook() {
            @Override
            public void after(HookParam param) {
                Object taskId = getObjectField(param.getArgs()[0], "taskId");
                Object mMiuiFreeFormManagerService = getObjectField(param.getThisObject(), "mMiuiFreeFormManagerService");
                Object miuiFreeFormActivityStack = callMethod(mMiuiFreeFormManagerService, "getMiuiFreeFormActivityStack", taskId);
                String pkgName = (String) callMethod(miuiFreeFormActivityStack, "getStackPackageName");
                if (fwBlackList.contains(pkgName)) return;
                if (!fwApps.containsKey(pkgName)) {
                    fwApps.put(pkgName, new Pair<>(0f, null));
                    Context mContext = (Context) getObjectField(param.getThisObject(), "mContext");
                    storeFwAppsInSetting(mContext);
                }
            }
        });

        findAndHookMethod("com.android.server.wm.ActivityTaskManagerService", "onSystemReady", new IMethodHook() {
            @Override
            public void after(HookParam param) {
                Context mContext = (Context) getObjectField(param.getThisObject(), "mContext");
                initializeSystemReady(param.getThisObject(), mContext);
            }
        });

        hookAllMethods("com.android.server.wm.ActivityTaskManagerService", "resizeTask", new IMethodHook() {
            @Override
            public void before(HookParam param) {
                String pkgName = getTaskPackageName(param.getThisObject(), (int) param.getArgs()[0]);
                if (pkgName != null) {
                    Object skipClear = getAdditionalInstanceField(param.getThisObject(), "skipFreeFormStateClear");
                    boolean skipFreeFormStateClear = false;
                    if (skipClear != null) {
                        skipFreeFormStateClear = (boolean) skipClear;
                    }
                    if (skipFreeFormStateClear) {
                        setAdditionalInstanceField(param.getThisObject(), "skipFreeFormStateClear", false);
                    } else {
                        if (fwBlackList.contains(pkgName)) return;
                        Object mMiuiFreeFormManagerService = getObjectField(param.getThisObject(), "mMiuiFreeFormManagerService");
                        Object miuiFreeFormActivityStack = callMethod(mMiuiFreeFormManagerService, "getMiuiFreeFormActivityStack", param.getArgs()[0]);
                        if (fwApps.containsKey(pkgName)) {
                            Context mContext = (Context) getObjectField(param.getThisObject(), "mContext");
                            float sScale = (float) callMethod(miuiFreeFormActivityStack, "getFreeFormScale");
                            fwApps.put(pkgName, new Pair<>(sScale, new Rect((Rect) param.getArgs()[1])));
                            storeFwAppsInSetting(mContext);
                        }
                    }
                }
            }
        });
    }


    public static String getTaskPackageName(Object thisObject, int taskId) {
        return getTaskPackageName(thisObject, taskId, false, null);
    }

    public static String getTaskPackageName(Object thisObject, int taskId, ActivityOptions options) {
        return getTaskPackageName(thisObject, taskId, true, options);
    }

    public static String getTaskPackageName(Object thisObject, int taskId, boolean withOptions, ActivityOptions options) {
        Object mRootWindowContainer = getObjectField(thisObject, "mRootWindowContainer");
        if (mRootWindowContainer == null) return null;
        Object task = withOptions ?
                callMethod(mRootWindowContainer, "anyTaskForId", taskId, 2, options, true) :
                callMethod(mRootWindowContainer, "anyTaskForId", taskId, 0);
        if (task == null) return null;
        Intent intent = (Intent) getObjectField(task, "intent");
        return intent == null ? null : intent.getComponent().getPackageName();
    }

    public static String serializeFwApps() {
        StringBuilder data = new StringBuilder();
        for (Map.Entry<String, Pair<Float, Rect>> entry : fwApps.entrySet()) {
            Pair<Float, Rect> val = entry.getValue();
            data.append(entry.getKey());
            data.append(":");
            data.append(val.first);
            data.append(":");
            data.append(val.second == null ? "-" : val.second.flattenToString());
            data.append("|");
        }
        return data.toString().replaceFirst("\\|$", "");
    }

    public static void unserializeFwApps(String data) {
        fwApps.clear();
        if (data == null || data.isEmpty()) return;
        String[] dataArr = data.split("\\|");
        for (String appData : dataArr) {
            if ("".equals(appData)) continue;
            String[] appDataArr = appData.split(":");
            fwApps.put(appDataArr[0], new Pair<>(Float.parseFloat(appDataArr[1]), "-".equals(appDataArr[2]) ? null : Rect.unflattenFromString(appDataArr[2])));
        }
    }

    public static void syncFwApps(Context context) {
        if (context == null) return;
        Intent intent = new Intent(ACTION_PREFIX + "syncFwApps");
        intent.putExtra("fwApps", serializeFwApps());
        context.sendBroadcast(intent);
    }

    public static void storeFwAppsInSetting(Context context) {
        syncFwApps(context);
        Settings.Global.putString(context.getContentResolver(), ProjectApi.mAppModulePkg + ".fw.apps", serializeFwApps());
    }

    public static void restoreFwAppsInSetting(Context context) {
        unserializeFwApps(Settings.Global.getString(context.getContentResolver(), ProjectApi.mAppModulePkg + ".fw.apps"));
    }

    @SuppressWarnings("unchecked")
    private void initializeSystemReady(Object activityTaskManagerService, Context context) {
        if (context == null || activityTaskManagerService == null || mSystemReadyInitialized) {
            return;
        }
        restoreFwAppsInSetting(context);
        Class<?> miuiMultiWindowAdapter = findClass("android.util.MiuiMultiWindowAdapter");
        List<String> blackList = (List<String>) getStaticObjectField(
            miuiMultiWindowAdapter, "FREEFORM_BLACK_LIST");
        blackList.clear();

        BroadcastReceiver fullscreenReceiver = new BroadcastReceiver() {
            @Override
            public void onReceive(Context receiverContext, Intent intent) {
                String action = intent.getAction();
                if ("miui.intent.action_launch_fullscreen_from_freeform".equals(action)) {
                    setAdditionalInstanceField(activityTaskManagerService, "skipFreeFormStateClear", true);
                }
            }
        };
        context.registerReceiver(fullscreenReceiver,
            new IntentFilter("miui.intent.action_launch_fullscreen_from_freeform"),
            Context.RECEIVER_EXPORTED);
        registerReceiverHotReloadCleanup(context, fullscreenReceiver);

        IntentFilter filter = new IntentFilter();
        filter.addAction(ACTION_PREFIX + "updateFwApps");
        filter.addAction(ACTION_PREFIX + "getFwApps");
        filter.addAction(ACTION_PREFIX + "removeFwApps");
        BroadcastReceiver updateReceiver = new BroadcastReceiver() {
            @Override
            public void onReceive(Context receiverContext, Intent intent) {
                String pkgName = intent.getStringExtra("package");
                String action = intent.getAction();
                if ((ACTION_PREFIX + "updateFwApps").equals(action)) {
                    float scale = intent.getFloatExtra("scale", 0f);
                    Rect rect = intent.getParcelableExtra("rect");
                    if (!fwApps.containsKey(pkgName)) {
                        fwApps.put(pkgName, new Pair<>(scale, rect));
                        storeFwAppsInSetting(receiverContext);
                        return;
                    }
                    Pair<Float, Rect> oldPair = fwApps.get(pkgName);
                    if (scale == 0f) {
                        scale = oldPair.first;
                    }
                    if (rect == null) {
                        rect = oldPair.second;
                    }
                    fwApps.put(pkgName, new Pair<>(scale, rect));
                    storeFwAppsInSetting(receiverContext);
                } else if ((ACTION_PREFIX + "getFwApps").equals(action)) {
                    syncFwApps(receiverContext);
                } else if ((ACTION_PREFIX + "removeFwApps").equals(action)
                    && pkgName != null && fwApps.remove(pkgName) != null) {
                    storeFwAppsInSetting(receiverContext);
                }
            }
        };
        context.registerReceiver(updateReceiver, filter, Context.RECEIVER_EXPORTED);
        registerReceiverHotReloadCleanup(context, updateReceiver);

        mSystemReadyInitialized = true;
        putHotReloadRuntimeState(HOT_RELOAD_CONTEXT_KEY, context);
        putHotReloadRuntimeState(HOT_RELOAD_ATMS_KEY, activityTaskManagerService);
        registerHotReloadCleanup(() -> mSystemReadyInitialized = false);
    }

    static ActivityOptions patchActivityOptions(Context mContext, ActivityOptions options, String pkgName, Class<?> MiuiMultiWindowUtils) {
        if (options == null) options = ActivityOptions.makeBasic();
        callMethod(options, "setLaunchWindowingMode", 5);
        callMethod(options, "setMiuiConfigFlag", 2);

        Float scale;
        Rect rect;
        Pair<Float, Rect> values = fwApps.get(pkgName);
        if (values == null || values.first == 0f || values.second == null) {
            scale = 0.7f;
            rect = (Rect) callStaticMethod(MiuiMultiWindowUtils, "getFreeformRect", mContext);
        } else {
            scale = values.first;
            rect = values.second;
        }
        options.setLaunchBounds(rect);
        try {
            Object injector = callMethod(options, "getActivityOptionsInjector");
            callMethod(injector, "setFreeformScale", scale);
        } catch (Throwable ignore) {
        }
        return options;
    }
}
