#!/system/bin/sh
# HyperCeiler HYOS companion v0.1.3 capture assist.
# Enlarge logd rings at post-fs-data (before zygote) so boot-time module
# lines (e.g. "Hyos API 1 registration=..." and "diag ..." entry-chain
# diagnostics) survive the default 2 MiB ring rotation until the first adb
# dump. Idempotent and harmless on every boot.
logcat -G 16M 2>/dev/null
log -t HyperCeiler.PostFsData -p i "post-fs-data ring enlarge issued (v0.1.3)" 2>/dev/null
