# 小米桌面可见区域测量

在已授权的测试机上对照桌面边距。探针只读取当前桌面可见的工作区、文件夹、组件、图标和底栏矩形，不读取名称或保存截图。目标是探针自身，无需给桌面重新签名。运行前需解锁、回到桌面并等待动画结束。

在 Linux 或 WSL 中使用 Android SDK 37.0、Build Tools 37.0.0、JDK 17 或更高版本，并准备本机默认的 Android 调试签名。将 ANDROID_HOME 设为 SDK 目录，SERIAL 设为已核对型号的测试机序列号。

```sh
bash tests/os4-device/launcher/build.sh
# 将输出的临时 APK 路径填入 APK
adb -s "$SERIAL" install -t "$APK"
adb -s "$SERIAL" shell am instrument -w -r org.hyperceiler.tests.launcher/.Inspect
adb -s "$SERIAL" uninstall org.hyperceiler.tests.launcher
```

逐项记录关闭、开启、恢复原值并分别重启桌面后的同一页。每行 view 后依次为控件类型和屏幕像素坐标 left、top、right、bottom。dock_icon 属于底栏，应与工作区 icon_icon 分开比较。仅在返回 INSTRUMENTATION_CODE 为 -1、页序和控件数量相同且布局稳定时比较。无工作区、其他前台应用、隐藏控件或动画中途的结果均不能判定通过。涉及文件夹时还要打开、关闭后再次测量。坐标一致仅能证明可见布局归位，拖放命中和动画仍需单独验证。
