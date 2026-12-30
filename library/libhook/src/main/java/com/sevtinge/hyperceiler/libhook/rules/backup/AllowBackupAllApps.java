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
package com.sevtinge.hyperceiler.libhook.rules.backup;

import android.content.Context;

import com.sevtinge.hyperceiler.libhook.base.BaseHook;

import org.luckypray.dexkit.query.FindMethod;
import org.luckypray.dexkit.query.matchers.MethodMatcher;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.List;

public class AllowBackupAllApps extends BaseHook {
    private static final String CUSTOMIZATION = "com.miui.backup.Customization";
    private Method skipData;

    @Override
    protected boolean useDexKit() {
        // 旧版接口仍在时直接复用，不启动字节码扫描。
        Class<?> owner = findClassIfExists(CUSTOMIZATION);
        Method legacy = owner == null ? null : findMethodExactIfExists(owner, "isSkipDataApp", String.class);
        if (legacy == null || legacy.getReturnType() != boolean.class) return true;
        skipData = legacy;
        return false;
    }

    @Override
    protected boolean initDexKit() {
        // 新版有多个同签名的名单判断。只选同时决定详情文案和任务类型
        // （100 仅程序、102 程序和数据）的判断，避免干扰应用筛选和平板规则。
        List<Method> matches = optionalMemberList("SkipAppDataByTask", bridge ->
            bridge.findMethod(FindMethod.create().matcher(MethodMatcher.create()
                .declaredClass(CUSTOMIZATION)
                .modifiers(Modifier.STATIC)
                .paramTypes(String.class)
                .returnType(boolean.class)
                .addInvoke("Ljava/util/ArrayList;->contains(Ljava/lang/Object;)Z")
                .addCaller(MethodMatcher.create()
                    .paramTypes(Context.class, String.class, int.class)
                    .returnType(String.class)
                    .addInvoke("Landroid/content/Context;->getString(I)Ljava/lang/String;"))
                .addCaller(MethodMatcher.create()
                    .paramTypes(List.class)
                    .returnType(List.class)
                    .usingNumbers(100, 102)))));
        if (matches.size() != 1) return false;
        skipData = matches.get(0);
        return true;
    }

    @Override
    public void init() {
        hookMethod(skipData, returnConstant(false));
    }
}
