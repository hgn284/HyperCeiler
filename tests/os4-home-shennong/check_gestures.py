"""Run on Linux/WSL with python3 tests/os4-home-shennong/check_gestures.py <launcher.apk> [...]"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
CPP = HERE.parents[1] / "app/src/main/cpp"

parser = argparse.ArgumentParser(description="检查澎湃 OS4 系统桌面手势入口")
parser.add_argument("--require-workspace-scene", action="store_true",
                    help="工作区上下滑场景入口缺失时判定检查失败")
parser.add_argument("apks", nargs="+", type=Path)
args = parser.parse_args()

with tempfile.TemporaryDirectory() as scratch:
    probe = Path(scratch) / "gesture_probe"
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2",
                    "-I", CPP, "-I", CPP / "targets/home", HERE / "gesture_probe.cpp",
                    "-o", probe], check=True)
    command = [probe, "--require-workspace-scene"] if args.require_workspace_scene else [probe]
    for apk in args.apks:
        with zipfile.ZipFile(apk) as archive:
            data = archive.read("lib/arm64-v8a/libapp_launcher.so")
        print("libapp_launcher.sha256=" + hashlib.sha256(data).hexdigest(), flush=True)
        result = subprocess.run(command, input=data)
        if result.returncode:
            print(f"{apk} 手势检查失败", file=sys.stderr)
            raise SystemExit(result.returncode if result.returncode > 0 else 1)
