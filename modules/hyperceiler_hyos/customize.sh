#!/system/bin/sh
# Sourced by the KernelSU / KernelSU Next installer after extraction.
if [ "${KSU:-}" != true ] && [ "${KSU_NEXT:-}" != true ] && [ -z "${KSU_VER_CODE:-}" ]; then
    abort "Install from the KernelSU / KernelSU Next manager."
fi
if [ -f "$MODPATH/zn_modules.txt" ] && [ -f "$MODPATH/lib/arm64-v8a/libHyperCeilerHyos.so" ]; then
    set_perm "$MODPATH/lib/arm64-v8a/libHyperCeilerHyos.so" 0 0 0644
    ui_print "- HyperCeiler HYOS companion v0.1.3 installed."
    ui_print "- Injection target: /system_ext/bin/hyos_spawner (zn_modules.txt)."
    ui_print "- Device runtime guard regenerated for OS4.0.2.0 shennong images."
    ui_print "- Reboot the device to activate."
else
    abort "Module incomplete: missing zn_modules.txt or libHyperCeilerHyos.so."
fi
