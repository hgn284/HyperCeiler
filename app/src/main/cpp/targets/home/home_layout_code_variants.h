/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <span>

namespace home_layout {
// Exact call-word alternatives from a separately inspected launcher image.
// These are guard expectations only: no instruction is written or relocated here.
struct CallWordVariant {
    uint32_t byte_offset;
    uint32_t instruction;
};

inline bool exact_call_variant(std::span<const uint32_t> actual,
    std::span<const uint32_t> original, std::span<const CallWordVariant> calls) {
    if (actual.size() != original.size()) return false;
    size_t previous = 0;
    bool first = true;
    for (const auto &call : calls) {
        const size_t index = call.byte_offset / sizeof(uint32_t);
        if ((call.byte_offset & 3) || index >= original.size()
            || (!first && index <= previous)
            || (original[index] & 0xfc000000u) != 0x94000000u
            || (call.instruction & 0xfc000000u) != 0x94000000u) return false;
        previous = index;
        first = false;
    }
    size_t replacement = 0;
    for (size_t i = 0; i < original.size(); ++i) {
        uint32_t expected = original[i];
        if (replacement < calls.size() && calls[replacement].byte_offset / 4 == i) {
            expected = calls[replacement++].instruction;
        }
        if (actual[i] != expected) return false;
    }
    return replacement == calls.size();
}

// Per-image splice offset for the hotseat horizontal geometry patch. The
// production predicate accepts exactly these sizes; each matched window set
// carries the final Dock ParentData.offset.x store at the same relative slot
// (word index 7): 7722, 7719 and 405 keep it at plus 0x568, the 402
// re-encoded image moved it to plus 0x4f8 and the device OS4.0.2.0 image to
// plus 0x4c0. The runtime and the offline fixture both derive the bind
// address from this single source. Guard expectation only: no instruction is
// written or relocated here.
inline constexpr uint32_t hotseat_store_offset(uint32_t size) {
    if (size == 0x72c) return 0x568;
    if (size == 0x6a4) return 0x4f8;
    if (size == 0x680) return 0x4c0;
    return 0;
}
} // namespace home_layout
