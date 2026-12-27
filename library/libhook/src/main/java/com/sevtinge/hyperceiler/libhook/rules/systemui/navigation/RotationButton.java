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
package com.sevtinge.hyperceiler.libhook.rules.systemui.navigation;

import android.content.Context;
import android.content.pm.ActivityInfo;
import android.database.ContentObserver;
import android.net.Uri;
import android.os.Handler;
import android.provider.Settings;
import android.view.Display;
import android.view.Surface;
import android.view.View;

import androidx.annotation.Nullable;

import com.sevtinge.hyperceiler.common.log.XposedLog;
import com.sevtinge.hyperceiler.common.utils.PrefsBridge;
import com.sevtinge.hyperceiler.libhook.base.BaseHook;
import io.github.lingqiqi5211.ezhooktool.xposed.java.IMethodHook;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;

import io.github.lingqiqi5211.ezhooktool.xposed.common.HookParam;
import io.github.libxposed.api.XposedInterface;

public class RotationButton extends BaseHook {
    private static final ThreadLocal<Boolean> sForceAttachedToWindow = new ThreadLocal<>();
    private static final String STATE_NAVIGATION_BAR = "RotationButton.navigationBar";
    private static final String STATE_CONTEXT = "RotationButton.context";

    /**
     * NavigationBar / NavigationBarView 在较新的系统里被挪到了 views 子包下。
     * 这里不按版本判断，而是把两个候选路径都试一遍，谁真的存在就用谁，
     * 因此同一份产物在挪包前后的系统上都能拿到同一个类。
     */
    private static final String[] NAV_BAR_CANDIDATES = {
        "com.android.systemui.navigationbar.views.NavigationBar",
        "com.android.systemui.navigationbar.NavigationBar",
    };
    private static final String[] NAV_BAR_VIEW_CANDIDATES = {
        "com.android.systemui.navigationbar.views.NavigationBarView",
        "com.android.systemui.navigationbar.NavigationBarView",
    };
    private static final String ROTATION_CONTROLLER =
        "com.android.systemui.shared.rotation.RotationButtonController";
    /** 脱糖（desugar）类的编号上界：只用于限制穷举范围，不作为任何版本判据 */
    private static final int MAX_LAMBDA_INDEX = 64;
    boolean isListen = false;
    boolean enable = PrefsBridge.getStringAsInt("system_framework_other_rotation_button_int", 0) != 1;

    @Override
    public void init() {
        if (enable) {
            Object restoredNavigationBar = getHotReloadRuntimeState(
                STATE_NAVIGATION_BAR, Object.class
            );
            Context restoredContext = getHotReloadRuntimeState(STATE_CONTEXT, Context.class);
            if (restoredNavigationBar != null && restoredContext != null) {
                ensureRotationObserver(restoredNavigationBar, restoredContext);
            }
        }

        Class<?> navigationBarClass = findFirstClass(NAV_BAR_CANDIDATES);
        if (navigationBarClass != null) {
            hookAllConstructors(navigationBarClass,
                new IMethodHook() {
                    @Override
                    public void after(HookParam param) {
                        if (!enable) return;
                        Context mContext = (Context) getObjectField(param.getThisObject(), "mContext");
                        ensureRotationObserver(param.getThisObject(), mContext);
                    }
                }
            );
        }

        hookOrientationSupplier();

        try {
            findAndHookMethod("com.android.systemui.statusbar.CommandQueue",
                "onProposedRotationChanged", int.class, boolean.class,
                new IMethodHook() {
                    @Override
                    public void before(HookParam param) {
                        if (!enable) return;
                        Object mDumpHandler = getObjectField(param.getThisObject(), "mDumpHandler");
                        Context context = (Context) getObjectField(mDumpHandler, "context");
                        setData(context, param.getArgs()[0] + "," + param.getArgs()[1]);
                        if (enable) param.setResult(null);
                    }
                }
            );

            findAndChainMethod(View.class, "isAttachedToWindow",
                chain -> {
                    if (Boolean.TRUE.equals(sForceAttachedToWindow.get())) {
                        return true;
                    }
                    return chain.proceed();
                }
            );

            findAndChainMethod(navigationBarClass,
                "onRotationProposal", int.class, boolean.class,
                (XposedInterface.Hooker) chain -> {
                    if (!enable) {
                        return null;
                    }
                    sForceAttachedToWindow.set(true);
                    try {
                        return chain.proceed();
                    } finally {
                        sForceAttachedToWindow.remove();
                    }
                }
            );
        } catch (Throwable e) {
            findAndHookMethod("com.android.systemui.shared.rotation.RotationButtonController",
                "onRotationProposal", int.class, boolean.class,
                new IMethodHook() {
                    @Override
                    public void before(HookParam param) {
                        if (!enable) {
                            param.setResult(null);
                            // return;
                        }
                    }
                }
            );

            if (navigationBarClass != null) {
                findAndHookMethod(navigationBarClass,
                    "onRotationProposal", int.class, boolean.class,
                    new IMethodHook() {
                        @Override
                        public void before(HookParam param) {
                            if (enable) param.setResult(null);
                        }
                });
            }
        }

        hookRotateSuggestionClick();
    }

    /**
     * 方向建议按钮的取值来自一个 lambda。编译器可能把它内联回宿主类（形如 lambda$new$N），
     * 也可能脱糖成独立的 $$ExternalSyntheticLambdaN 类，两种形态的编号都会随版本漂移，
     * 所以两种形态都按结构特征去找，而不是写死某一个名字或编号。
     */
    private void hookOrientationSupplier() {
        IMethodHook forceOrientation = new IMethodHook() {
            @Override
            public void before(HookParam param) {
                if (!enable) {
                    return;
                }
                Context lightContext = (Context) getObjectField(param.getThisObject(), "mLightContext");
                Integer intValue = switch (getScreenOrientation(lightContext)) {
                    case 0 -> 1;
                    case 1 -> 0;
                    default -> -1;
                };
                if (intValue == -1) {
                    XposedLog.e(TAG, "Unknown parameters, unable to continue execution, execute the original method!");
                    return;
                }
                param.setResult(intValue);
            }
        };

        // 形态一：lambda 仍留在宿主类里，特征是没有参数、返回 int 的合成方法
        for (String candidate : NAV_BAR_VIEW_CANDIDATES) {
            Class<?> viewClass = findClassIfExists(candidate);
            if (viewClass == null) {
                continue;
            }
            boolean hooked = false;
            for (Method method : viewClass.getDeclaredMethods()) {
                // 内联形态下 lambda 的返回类型既可能是原始类型 int，也可能是装箱后的 Integer / Object，
                // 只认 int 会漏，所以三种都收
                Class<?> returnType = method.getReturnType();
                if (method.getParameterTypes().length == 0
                        && (returnType == int.class
                            || returnType == Integer.class
                            || returnType == Object.class)
                        // 不猜编号：名字带 lambda$ 前缀才算内联 lambda，避免误挂普通 getter
                        && method.getName().startsWith("lambda$")) {
                    hookMethod(method, forceOrientation);
                    hooked = true;
                }
            }
            if (hooked) {
                return;
            }
            // 形态二：脱糖成独立类，特征是唯一无参的 get()，且捕获字段 f$0 就是宿主类实例
            if (hookDesugaredSupplier(viewClass, "get")) {
                return;
            }
        }
    }

    /**
     * 逐个试出那个脱糖（desugar）出来的 lambda 类：
     * 它必须只有一个无参 get()，并且第一个捕获字段 f$0 的类型就是宿主类本身。
     * 两条结构特征同时成立才挂，所以编号怎么变都能找到，也不会挂错类。
     */
    private boolean hookDesugaredSupplier(Class<?> ownerClass, String methodName) {
        ClassLoader classLoader = ownerClass.getClassLoader();
        if (classLoader == null) {
            return false;
        }
        String ownerName = ownerClass.getName();
        for (int index = 0; index < MAX_LAMBDA_INDEX; index++) {
            Class<?> lambdaClass;
            try {
                lambdaClass = Class.forName(ownerName + "$$ExternalSyntheticLambda" + index, false, classLoader);
            } catch (Throwable ignored) {
                continue;
            }
            Method target = null;
            for (Method method : lambdaClass.getDeclaredMethods()) {
                if (method.getName().equals(methodName) && method.getParameterTypes().length == 0) {
                    target = method;
                }
            }
            if (target == null) {
                continue;
            }
            // 捕获字段不一定排在 f$0，按类型找出持有宿主实例的那个
            String capturedFieldName = findCapturedField(lambdaClass, ownerClass);
            if (capturedFieldName == null) {
                continue;
            }
            IMethodHook viaCapturedField = new IMethodHook() {
                @Override
                public void before(HookParam param) {
                    Object owner = getObjectField(param.getThisObject(), capturedFieldName);
                    if (owner == null) {
                        return;
                    }
                    Context lightContext = (Context) getObjectField(owner, "mLightContext");
                    if (lightContext == null) {
                        return;
                    }
                    Integer intValue = switch (getScreenOrientation(lightContext)) {
                        case 0 -> 1;
                        case 1 -> 0;
                        default -> -1;
                    };
                    if (intValue == -1) {
                        XposedLog.e(TAG, "Unknown parameters, unable to continue execution, execute the original method!");
                        return;
                    }
                    param.setResult(intValue);
                }
            };
            hookMethod(target, viaCapturedField);
            return true;
        }
        return false;
    }

    /**
     * 旋转建议按钮的点击回调：先按方法名前缀找宿主类里的真实方法，
     * 找不到再退回脱糖出来的 onClick。两边都不写死参数表与编号。
     */
    private void hookRotateSuggestionClick() {
        Class<?> controllerClass = findClassIfExists(ROTATION_CONTROLLER);
        if (controllerClass == null) {
            return;
        }

        IMethodHook afterClick = new IMethodHook() {
            @Override
            public void after(HookParam param) {
                if (enable) {
                    callMethod(param.getThisObject(), "setRotateSuggestionButtonState", false);
                }
            }
        };

        boolean hooked = false;
        for (Method method : controllerClass.getDeclaredMethods()) {
            if (method.getName().startsWith("onRotateSuggestionClick")
                    && method.getParameterTypes().length > 0
                    && method.getParameterTypes()[0] == View.class) {
                hookMethod(method, afterClick);
                hooked = true;
            }
        }
        if (hooked) {
            return;
        }

        for (int index = 0; index < MAX_LAMBDA_INDEX; index++) {
            Class<?> lambdaClass;
            try {
                lambdaClass = Class.forName(controllerClass.getName() + "$$ExternalSyntheticLambda" + index,
                    false, controllerClass.getClassLoader());
            } catch (Throwable ignored) {
                continue;
            }
            String capturedFieldName = findCapturedField(lambdaClass, controllerClass);
            if (capturedFieldName == null) {
                continue;
            }
            for (Method method : lambdaClass.getDeclaredMethods()) {
                if (method.getName().equals("onClick")
                        && method.getParameterTypes().length == 1
                        && method.getParameterTypes()[0] == View.class) {
                    IMethodHook clickOnLambda = new IMethodHook() {
                        @Override
                        public void before(HookParam param) {
                            if (!enable) {
                                return;
                            }
                            Object controller = getObjectField(param.getThisObject(), capturedFieldName);
                            if (controller != null) {
                                callMethod(controller, "setRotateSuggestionButtonState", false, true);
                            }
                        }
                    };
                    hookMethod(method, clickOnLambda);
                    return;
                }
            }
        }
    }

    /** 找出脱糖（desugar）出来的 lambda 类里持有宿主实例的那个字段名（f$0、f$1 都可能是） */
    private String findCapturedField(Class<?> lambdaClass, Class<?> ownerClass) {
        for (Field field : lambdaClass.getDeclaredFields()) {
            if (field.getType().equals(ownerClass)) {
                return field.getName();
            }
        }
        return null;
    }

    private Class<?> findFirstClass(String... candidateNames) {
        for (String name : candidateNames) {
            Class<?> clazz = findClassIfExists(name);
            if (clazz != null) {
                return clazz;
            }
        }
        return null;
    }

    private void ensureRotationObserver(Object navigationBar, Context context) {
        if (isListen) return;
        if (context == null) {
            XposedLog.e(TAG, "context can't is null!");
            return;
        }
        ContentObserver contentObserver = new ContentObserver(new Handler(context.getMainLooper())) {
            @Override
            public void onChange(boolean selfChange, @Nullable Uri uri) {
                boolean isShow = getBoolean(context);
                int rotation = getInt(context);
                callMethod(navigationBar, "onRotationProposal", rotation, isShow);
            }
        };
        context.getContentResolver().registerContentObserver(
            Settings.System.getUriFor("rotation_button_data"), false, contentObserver
        );
        isListen = true;
        registerContentObserverHotReloadCleanup(context.getContentResolver(), contentObserver);
        putHotReloadRuntimeState(STATE_NAVIGATION_BAR, navigationBar);
        putHotReloadRuntimeState(STATE_CONTEXT, context);
    }

    public int getScreenOrientation(Context context) {
        Display display = context.getDisplay();
        int rotation = display.getRotation();
        // 获取屏幕方向
        return switch (rotation) {
            case Surface.ROTATION_0, Surface.ROTATION_180 ->
                ActivityInfo.SCREEN_ORIENTATION_PORTRAIT; // 1 竖屏
            case Surface.ROTATION_90, Surface.ROTATION_270 ->
                ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE; // 0 横屏
            default -> ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED;
        };
    }

    private void setData(Context context, String value) {
        Settings.System.putString(context.getContentResolver(), "rotation_button_data", value);
    }

    private String getData(Context context) {
        return Settings.System.getString(context.getContentResolver(), "rotation_button_data");
    }

    private boolean getBoolean(Context context) {
        String data = getData(context);
        if (data == null) return false;
        String[] sp = data.split(",");
        String s = new ArrayList<>(Arrays.asList(sp)).get(1);
        return s.contains("true");
    }

    private int getInt(Context context) {
        String data = getData(context);
        if (data == null) return -1;
        String[] sp = data.split(",");
        return Integer.parseInt(new ArrayList<>(Arrays.asList(sp)).get(0));
    }
}
