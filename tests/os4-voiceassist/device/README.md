# 在真机上核对小爱屏幕翻译接口

测试包有独立的应用标识，不申请权限，不启动小爱、屏幕翻译服务或微信。仅加载摘要已核对的小爱原装包与本机可信构建的 HyperCeiler。已核对的小爱版本为 8.2.100.12415（508002100）和 8.4.31.1515（508004031）。

设置 ANDROID_HOME，通过 ANDROID_SERIAL 选择测试设备，HC_APK 指向设备现装模块对应的本地 APK。构建脚本使用 Android SDK 37.0、JDK 17 或更新版本和本机标准调试签名。

```sh
apk=$(bash build.sh)
adb install -t "$apk"
sha=$(sha256sum "$HC_APK" | cut -d' ' -f1)
adb shell am instrument -w -r -e hcSha256 "$sha" org.hyperceiler.tests.voice/.VoiceCheck
adb uninstall org.hyperceiler.tests.voice
```

该测试检查实际服务的方法签名、只读集合和模块中的判断逻辑，使用模拟前台包名，对比默认、自动、手动、退出和停用状态，并核对集合未被替换。端到端验证需另用不含个人信息的普通页面，由用户主动触发翻译并观察译文。
