# HyperCeiler HYOS companion module v0.1.3

Zygisk Next module for Xiaomi 14 Pro (shennong, OS4.0.2.0.XNBCNXM).

- Injects `libHyperCeilerHyos.so` into `/system_ext/bin/hyos_spawner`
  (HyperOS Rust runtime spawner; init service, user root).
- Declared via `zn_modules.txt`:
  `path=/system_ext/bin/hyos_spawner lib/arm64-v8a/libHyperCeilerHyos.so`
- Library: HyperCeiler p0-fix @ 43845eaa1 + device guard regeneration +
  one-shot entry-chain diagnostics, backend ON
  (`-DHYPERCEILER_HYOS_BACKEND=ON`), NDK 28 llvm-strip.
- v0.1.3 change: runtime guard header regenerated from the on-device ELF
  images (libhyper_os_app_public / libapp_launcher / libapp, full-image
  sha256 asserted) replacing the stale popsicle OS4.0.0.44 constants;
  extractor evidence in `regression_2026-12-27/device_guard_evidence_v013/`.
- WP2 logcat anchors (tag `HyperCeiler.HyosEntry`):
  `Hyos API 1 registration=1`, `diag app_specialized first/route`,
  `diag verified_runtime accept/reject`, `diag consider_entry *`,
  `verified Home app entry`.
- Unstripped library archived at `archive/libHyperCeilerHyos.unstripped.so`.

Built 2026-12-27.
