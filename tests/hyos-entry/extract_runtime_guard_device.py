#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reproduce exact on-device OS4.0.2.0/shennong runtime entry guards.

Device-side counterpart of extract_runtime_guard.py: identical structure, but
the EXPECTED full-image identities and every asserted constant come from the
ELF images pulled from the Xiaomi shennong device running
OS4.0.2.0.XNBCNXM (libhyper_os_app_public runtime, libapp_launcher home,
libapp dart). This tool does not execute, modify or load the supplied
binaries. The default operation compares the generated text against the
production header; --write-header is an explicit developer operation.
--output must name a new evidence directory.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

SOURCE = Path(__file__).resolve().parents[2]
HEADER = SOURCE / "app/src/main/cpp/targets/hyos/hyos_runtime_guard.h"
EXPECTED = {
    "runtime": "64fa49ae1e2b89d6da54b92840a0fbbdb3e9c48d47804c88ad22dbd477c2d80c",
    "home": "f02f244d9d84748838039416ab0314ab6ed806cb1b68fd32cc7ea6487556ba0e",
    "dart": "83b9b818ca00f896edffee283e77cf2ec165e1e86b95b50922475a1f2235e3d0",
}


class Elf:
    def __init__(self, path, expected):
        self.path = path.resolve()
        self.data = path.read_bytes()
        self.sha = hashlib.sha256(self.data).hexdigest()
        if self.sha != expected:
            raise ValueError(f"Unrecognized {path.name}: {self.sha}")
        if self.data[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<H", self.data, 18)[0] != 183:
            raise ValueError("Expected little endian AArch64 ELF64")
        phoff = struct.unpack_from("<Q", self.data, 32)[0]
        phsize, phcount = struct.unpack_from("<HH", self.data, 54)
        if phsize != 56 or phoff + phsize * phcount > len(self.data):
            raise ValueError("Malformed program headers")
        self.phdrs = [struct.unpack_from("<IIQQQQQQ", self.data, phoff + i*phsize)
                      for i in range(phcount)]
        shoff = struct.unpack_from("<Q", self.data, 40)[0]
        shsize, shcount, shnames = struct.unpack_from("<HHH", self.data, 58)
        if shsize != 64 or shnames >= shcount or shoff + shsize*shcount > len(self.data):
            raise ValueError("Malformed section headers")
        self.sections = [struct.unpack_from("<IIQQQQIIQQ", self.data, shoff+i*shsize)
                         for i in range(shcount)]
        raw = self.section(self.sections[shnames])
        self.named = {self.cstr(raw, s[0]): s for s in self.sections}

    @staticmethod
    def cstr(raw, offset):
        end = raw.index(b"\0", offset)
        return raw[offset:end].decode("utf-8")

    def section(self, s):
        if s[4] + s[5] > len(self.data):
            raise ValueError("Section outside file")
        return self.data[s[4]:s[4]+s[5]]

    def read(self, va, size, executable=False):
        for typ, flags, off, start, _, filesz, _, _ in self.phdrs:
            if typ == 1 and start <= va and va + size <= start + filesz:
                if executable and not flags & 1:
                    raise ValueError("Non-executable guard region")
                return self.data[off+va-start:off+va-start+size]
        raise ValueError(f"Unmapped file VA {va:x}/{size:x}")

    def symbol(self, name):
        tab = self.named[".dynsym"]
        strings = self.section(self.sections[tab[6]])
        found = []
        for n, info, _, section, value, size in struct.iter_unpack("<IBBHQQ", self.section(tab)):
            if n and section and info & 15 == 2 and self.cstr(strings, n) == name:
                found.append((value, size))
        if len(found) != 1:
            raise ValueError(f"Expected exactly one exported {name}, got {found}")
        return found[0]

    def symbol_by_index(self, index):
        tab = self.named[".dynsym"]
        strings = self.section(self.sections[tab[6]])
        entries = list(struct.iter_unpack("<IBBHQQ", self.section(tab)))
        if index >= len(entries):
            raise ValueError(f"dynsym index {index} out of range")
        n = entries[index][0]
        return self.cstr(strings, n) if n else ""

    def note(self, va, build_id):
        s = self.named[".note.gnu.build-id"]
        raw = self.section(s)
        expected = struct.pack("<III", 4, 16, 3) + b"GNU\0" + bytes.fromhex(build_id)
        if s[3] != va or raw != expected or self.read(va, 32) != expected:
            raise ValueError("Build-id note differs from inspected ROM")
        return raw


def branch_target(va, word):
    if word & 0xfc000000 != 0x94000000:
        raise ValueError("Expected direct AArch64 BL")
    imm = word & 0x3ffffff
    if imm & 0x2000000:
        imm -= 0x4000000
    return va + 4*imm


def array(name, raw, byte=False):
    size = 1 if byte else 4
    values = list(raw) if byte else [x[0] for x in struct.iter_unpack("<I", raw)]
    typ = "uint8_t" if byte else "uint32_t"
    width = 2 if byte else 8
    rows = ["    " + ", ".join(f"0x{x:0{width}x}" + ("" if byte else "u")
            for x in values[i:i+8]) + "," for i in range(0, len(values), 8)]
    return f"inline constexpr std::array<{typ}, {len(raw)//size}> {name} = {{\n" + "\n".join(rows) + "\n};\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in EXPECTED:
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--write-header", action="store_true")
    args = parser.parse_args()
    images = {name: Elf(getattr(args, name), sha) for name, sha in EXPECTED.items()}
    runtime, home, dart = (images[k] for k in ("runtime", "home", "dart"))
    if home.symbol("app_entry_point") != (0xa236bc, 1244):
        raise ValueError("Unexpected Home export address/size")
    if runtime.symbol("launch_main_thread") != (0x81b40, 144):
        raise ValueError("Unexpected startup export")
    if runtime.symbol("run_application") != (0x8292c, 552):
        raise ValueError("Unexpected alternate startup export")
    dynamic = struct.iter_unpack("<QQ", runtime.section(runtime.named[".dynamic"]))
    if any(tag in (12, 25, 27) for tag, _ in dynamic):
        raise ValueError("Unexpected runtime DT_INIT/DT_INIT_ARRAY")
    runtime_note = runtime.note(0x2c0, "4d0a9bb84161adeae1ad8956225b1999")
    dart_note = dart.note(0x1c8, "4f1bdaedd02ab11afb2dd5ed3b6d5139")
    if runtime.read(0x39b3c, 15) != b"app_entry_point":
        raise ValueError("Unexpected requested symbol literal")
    # Independently decode the concrete direct and indirect call instructions.
    # dlsym@plt call (0x62588), dlerror@plt call (0x6257c), and the shared
    # helper branch of both startup exports (paciasp body at 0x60b04).
    for pc, target in ((0x62588, 0x85a48), (0x6257c, 0x85a30),
                       (0x81b54, 0x60b04), (0x82990, 0x60b04)):
        if branch_target(pc, struct.unpack("<I", runtime.read(pc, 4))[0]) != target:
            raise ValueError(f"Call target changed at {pc:x}")
    if runtime.read(0x62604, 4) != struct.pack("<I", 0xd63f0320):
        raise ValueError("Entry call is not BLR x25")
    if runtime.read(0x60b04, 4) != struct.pack("<I", 0xd503233f):
        raise ValueError("Shared helper does not start with paciasp")
    # The dlsym PLT stub must keep the exact adrp/ldr/add/br shape and its
    # GOT slot 0x90000 must resolve through .rela.plt to dynsym "dlsym".
    stub = struct.unpack("<4I", runtime.read(0x85a48, 16))
    if stub != (0xf0000050, 0xf9400211, 0x91000210, 0xd61f0220):
        raise ValueError(f"dlsym PLT stub shape changed: {tuple(hex(x) for x in stub)}")
    rela = runtime.named[".rela.plt"]
    got_sym = None
    for off, info, _addend in struct.iter_unpack("<QQq", runtime.section(rela)):
        if off == 0x90000:
            got_sym = runtime.symbol_by_index(info >> 32)
    if got_sym != "dlsym":
        raise ValueError(f"GOT 0x90000 does not resolve to dlsym: {got_sym!r}")
    ranges = [
        ("kDlsymWords", "runtime", 0x62548, 0xac),
        ("kEntryCallWords", "runtime", 0x625f4, 0x30),
        ("kHomeEntryWords", "home", 0xa236bc, 960),
    ]
    text = """// SPDX-License-Identifier: AGPL-3.0-or-later
// Generated by tests/hyos-entry/extract_runtime_guard_device.py from the
// on-device OS4.0.2.0.XNBCNXM (shennong) ELF images: libhyper_os_app_public
// (runtime), libapp_launcher (home) and libapp (dart); full-image sha256
// identities are asserted by the extractor.
// Exact byte guards only. No masked instructions or future-version fallback.
// app_entry_point writes a 24-byte result via x8; preserve original x0/x8/LR.
#pragma once

#include <array>
#include <cstdint>

namespace hyos_guard {
inline constexpr uintptr_t kDlsymReturnVa = 0x6258c;
inline constexpr uintptr_t kEntryReturnVa = 0x62608;
inline constexpr uintptr_t kHomeEntryVa = 0xa236bc;
inline constexpr uintptr_t kDlsymWindowVa = 0x62548;
inline constexpr uintptr_t kEntryWindowVa = 0x625f4;
inline constexpr uintptr_t kRuntimeNoteVa = 0x2c0;
inline constexpr uintptr_t kDartNoteVa = 0x1c8;
inline constexpr uintptr_t kEntryNameVa = 0x39b3c;
inline constexpr char kEntryName[] = "app_entry_point";

"""
    text += array("kRuntimeBuildIdNote", runtime_note, True) + "\n"
    text += array("kDartBuildIdNote", dart_note, True) + "\n"
    records = []
    for name, image, va, size in ranges:
        raw = images[image].read(va, size, True)
        text += array(name, raw) + "\n"
        records.append({"constant": name, "image": image, "va": va, "size": size,
                        "sha256": hashlib.sha256(raw).hexdigest(), "bytes": raw.hex()})
    text += "} // namespace hyos_guard\n"
    if args.write_header:
        HEADER.write_text(text)
    elif HEADER.read_text() != text:
        raise ValueError("Production header does not match exact ROM extraction")
    args.output.mkdir(parents=True, exist_ok=False)
    for record in records:
        (args.output / (record["constant"] + ".bin")).write_bytes(bytes.fromhex(record["bytes"]))
    report = {"status": "PASS", "header": str(HEADER),
              "header_sha256": hashlib.sha256(text.encode()).hexdigest(),
              "extractor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "images": {n: {"path": str(e.path), "sha256": e.sha} for n, e in images.items()},
              "ranges": records, "runtime_note": runtime_note.hex(), "dart_note": dart_note.hex(),
              "home_export": {"name": "app_entry_point", "va": 0xa236bc, "size": 1244,
                              "window_bytes": 960,
                              "note": "kHomeEntryWords intentionally covers the first "
                                      "960 bytes of the 1244-byte device export, "
                                      "mirroring the 240-word production window structure"},
              "call_graph": {"dlsym_call": {"pc": 0x62588, "plt": 0x85a48, "got": 0x90000,
                                            "dynsym": "dlsym"},
                             "dlerror_call": {"pc": 0x6257c, "plt": 0x85a30},
                             "startup_helper": {"launch_main_thread_pc": 0x81b54,
                                                "run_application_pc": 0x82990,
                                                "helper": 0x60b04},
                             "entry_call": {"blr_x25_pc": 0x62604, "return_va": 0x62608}},
              "assertions": ["Exact full-image hashes recognized",
                             "Export identity/VA/size checked (home export size 1244)",
                             "Runtime has no DT_INIT/DT_INIT_ARRAY",
                             "Symbol literal checked",
                             "Dlsym, dlerror and startup-helper direct BL targets decoded",
                             "Shared helper starts with paciasp",
                             "Entry BLR register checked",
                             "dlsym PLT stub shape and GOT 0x90000 -> dynsym dlsym chain checked",
                             "Generated production header byte-for-byte equal to extracted guards"],
              "limitations": ["Static on-device ROM identity and ABI evidence; no runtime "
                              "injection or device execution by this tool",
                              "No assertion that every DT_NEEDED dependency is uninitialized "
                              "before entry",
                              "Whole image SHA validates provenance offline; runtime must "
                              "validate notes and all guard ranges safely"]}
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"PASS exact device guards: {HEADER}; report: {args.output / 'report.json'}")


if __name__ == "__main__":
    main()
