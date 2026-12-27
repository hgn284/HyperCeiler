#!/bin/sh
# Assemble the HyperCeiler HYOS KernelSU module zip from a built
# libHyperCeilerHyos.so (NDK raw-cmake output, unstripped).
#
# Usage:
#   package_module.sh <path-to-libHyperCeilerHyos.so> [output-dir]
#
# - Reads id/version/versionCode from module.prop in this directory.
# - Strips the library with NDK llvm-strip (override toolchain root via $NDK).
# - Zip layout: root-level entries only, NO META-INF (matches the wadb-proven
#   layout accepted by KSU-Next FlashModule):
#     module.prop zn_modules.txt customize.sh README.md post-fs-data.sh lib/
# - The unstripped copy is kept beside the zip under archive/ on disk only;
#   it is NOT part of the zip.
#
# Version bumps: edit module.prop (version/versionCode) AND the version strings
# embedded in customize.sh / post-fs-data.sh / README.md before packaging.
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
LIB_IN=${1:?usage: package_module.sh <libHyperCeilerHyos.so> [output-dir]}
OUT=${2:-$HERE/dist}
NDK=${NDK:-/home/hgn284/android-sdk/ndk/28.2.13676358}
STRIP="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip"

[ -f "$LIB_IN" ] || { echo "package: missing input lib: $LIB_IN" >&2; exit 1; }
[ -f "$HERE/module.prop" ] || { echo "package: missing module.prop" >&2; exit 1; }
if [ ! -x "$STRIP" ]; then
    echo "package: llvm-strip not found at $STRIP; falling back to strip" >&2
    STRIP=strip
fi

VERSION=$(sed -n 's/^version=//p' "$HERE/module.prop" | head -1)
[ -n "$VERSION" ] || { echo "package: cannot read version from module.prop" >&2; exit 1; }

STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/lib/arm64-v8a"
cp "$HERE/module.prop" "$HERE/customize.sh" "$HERE/post-fs-data.sh" \
   "$HERE/README.md" "$HERE/zn_modules.txt" "$STAGE/"
chmod 755 "$STAGE/customize.sh" "$STAGE/post-fs-data.sh"
chmod 644 "$STAGE/module.prop" "$STAGE/README.md" "$STAGE/zn_modules.txt"

mkdir -p "$STAGE/archive"
"$STRIP" -o "$STAGE/lib/arm64-v8a/libHyperCeilerHyos.so" "$LIB_IN"
cp "$LIB_IN" "$STAGE/archive/libHyperCeilerHyos.unstripped.so"

mkdir -p "$OUT"
ZIP="$OUT/hyperceiler_hyos_${VERSION}.zip"
rm -f "$ZIP"
cd "$STAGE"
zip -qr "$ZIP" module.prop zn_modules.txt customize.sh README.md post-fs-data.sh lib

echo "package: wrote $ZIP"
unzip -l "$ZIP" | tail -3
sha256sum "$ZIP" "$STAGE/lib/arm64-v8a/libHyperCeilerHyos.so"
# Keep the stripped lib next to the zip for audit; archive/ copy stays in dist too.
cp "$STAGE/lib/arm64-v8a/libHyperCeilerHyos.so" "$OUT/libHyperCeilerHyos.stripped.so"
cp "$STAGE/archive/libHyperCeilerHyos.unstripped.so" "$OUT/libHyperCeilerHyos.unstripped.so" 2>/dev/null || true
