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
package com.sevtinge.hyperceiler.libhook.rules.browser;

import static com.sevtinge.hyperceiler.libhook.utils.hookapi.tool.AppsTool.getPackageVersionCode;

import com.sevtinge.hyperceiler.libhook.base.BaseHook;

import org.luckypray.dexkit.query.FindMethod;
import org.luckypray.dexkit.query.matchers.MethodMatcher;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.LinkedHashSet;
import java.util.Set;

public class DebugMode extends BaseHook {
    private Method mDebugGetter;
    private Method mEnvironmentFlagMethod;
    private final Set<Method> mLegacyGetters = new LinkedHashSet<>();

    // 新版浏览器把键名拼上版本号，偏好变更监听也引用同一个键。
    // 优先按无参布尔读取方法定位，避免把监听器或另一个阅读器的同名设置改掉。
    static Method debugGetter(Class<?> settings) {
        if (settings == null) return null;
        try {
            Method method = settings.getDeclaredMethod("getDebugMode");
            return method.getReturnType() == boolean.class && !Modifier.isAbstract(method.getModifiers())
                ? method : null;
        } catch (NoSuchMethodException | LinkageError | SecurityException ignored) {
            return null;
        }
    }

    @Override
    protected boolean useDexKit() {
        mDebugGetter = debugGetter(findClassIfExists("com.android.browser.BrowserSettings"));
        return mDebugGetter == null;
    }

    private void addLegacyGetter(String id, String key) {
        Method method = optionalMember(id, bridge -> bridge.findMethod(FindMethod.create()
            .matcher(MethodMatcher.create()
                .usingStrings(key)
                .paramCount(0)
                .returnType(boolean.class)
            )).singleOrNull());
        if (method != null && method.getParameterCount() == 0 && method.getReturnType() == boolean.class) {
            mLegacyGetters.add(method);
        }
    }

    @Override
    protected boolean initDexKit() {
        // 旧版按实际存在的键分别适配。多个键命中同一读取方法只注册一次。
        addLegacyGetter("DebugModeNewGetter", "pref_key_debug_mode_new");
        addLegacyGetter("DebugModeLegacyGetter", "pref_key_debug_mode");
        addLegacyGetter("DebugModeVersionGetter", "pref_key_debug_mode_" + getPackageVersionCode(getLpparam()));
        if (mLegacyGetters.isEmpty()) return false;
        mEnvironmentFlagMethod = optionalMember("EnvironmentFlag", bridge -> bridge.findMethod(FindMethod.create()
            .matcher(MethodMatcher.create()
                .usingStrings("environment_flag")
                .returnType(String.class)
            )).singleOrNull());
        return true;
    }

    @Override
    public void init() {
        if (mDebugGetter != null) {
            hookMethod(mDebugGetter, returnConstant(true));
            return;
        }
        if (mEnvironmentFlagMethod != null) hookMethod(mEnvironmentFlagMethod, returnConstant("1"));
        for (Method method : mLegacyGetters) hookMethod(method, returnConstant(true));
    }
}
