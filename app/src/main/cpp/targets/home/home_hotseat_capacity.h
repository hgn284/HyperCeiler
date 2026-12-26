/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
#include <cstdint>
#include <cstring>

namespace home_layout {
// Original control flow, never a hotSeatMaxCount/getter override. Each aligned
// instruction changes only the capacity decision. All original Dart calls,
// frames, type checks, database writes and insertion loops stay in the image.
struct CapacitySite {
    const char *symbol;
    uint32_t size, offset;
    uint32_t guard[4]; // cmp and canonical bool operands, or count+branch setup
    uint32_t replacement;
};
inline constexpr CapacitySite kCapacitySites[] = {
    // Only this division uses actual count (FP-0x10); the max-count getter stays pristine.
    {"HotseatLayerGetxController.calculatePositionX", 0x290, 0x144, {0xaa0003e1, 0xfc5c83a0, 0xfc5d83a1, 0x94000053}, 0xf85f03a0},
    {"HotseatLayerGetxController._isSeatsFull", 0x15c, 0xb8, {0xeb01001f, 0x910082d0, 0x9100c2d1, 0x9a91a202}, 0xaa1103e2},
    {"HotseatLayerGetxController._isSeatsFull", 0x15c, 0x148, {0xeb00003f, 0x910082d0, 0x9100c2d1, 0x9a91a202}, 0xaa1103e2},
    {"HotseatDragHandler._isSeatsFull", 0xa8, 0x94, {0xeb00005f, 0x910082d0, 0x9100c2d1, 0x9a91a201}, 0xaa1103e1},
    {"HotseatLayerGetxController.setHotSeatItems", 0x858, 0x28c, {0xf85d83a0, 0x93417c02, 0xeb01005f, 0x5400084d}, 0x14000042},
    {"HotseatLayerGetxController.resetAnimationAndUpdateDatabase", 0x35c, 0x15c, {0x93417c43, 0xf85e03a4, 0xeb04007f, 0x5400076d}, 0x1400003b},
    {"HotseatLayerGetxController._updateDragItemCount", 0x2b4, 0xa4, {0xaa0003e1, 0xf85f03a0, 0xeb01001f, 0x5400066b}, 0x14000033},
    {"HotseatLayerGetxController._pushDragItem", 0x98c, 0xa0, {0xaa0003e1, 0xf85e83a0, 0xeb01001f, 0x540015e1}, 0x140000af},
};
inline constexpr int kCapacitySiteCount = sizeof(kCapacitySites) / sizeof(kCapacitySites[0]);

// The 402/device re-encoding drifts three hotseat-capacity owners: the guard
// window words and the replacement stay identical to the baseline, but the
// function grows and the window shifts (calculatePositionX 0x290/0x144 ->
// 0x2dc/0x190, setHotSeatItems 0x858/0x28c -> 0x854/0x288,
// resetAnimationAndUpdateDatabase 0x35c/0x15c -> 0x360/0x160). Match a variant
// by exact (symbol, size); otherwise fall back to the caller's baseline index
// so the two same-symbol _isSeatsFull entries stay unambiguous. Callers still
// verify site.size == found size, so an unknown re-encoding refuses the whole
// feature instead of mispatching.
inline constexpr CapacitySite kCapacitySiteVariants[] = {
    {"HotseatLayerGetxController.calculatePositionX", 0x2dc, 0x190, {0xaa0003e1, 0xfc5c83a0, 0xfc5d83a1, 0x94000053}, 0xf85f03a0},
    {"HotseatLayerGetxController.setHotSeatItems", 0x854, 0x288, {0xf85d83a0, 0x93417c02, 0xeb01005f, 0x5400084d}, 0x14000042},
    {"HotseatLayerGetxController.resetAnimationAndUpdateDatabase", 0x360, 0x160, {0x93417c43, 0xf85e03a4, 0xeb04007f, 0x5400076d}, 0x1400003b},
};
inline const CapacitySite &capacity_site(const char *symbol, uint32_t size, size_t index) {
    for (const auto &variant : kCapacitySiteVariants) {
        if (std::strcmp(variant.symbol, symbol) == 0 && variant.size == size) return variant;
    }
    return kCapacitySites[index];
}

struct CapacityWord { uintptr_t address = 0; uint32_t original = 0, replacement = 0; };

// Preflight the whole bank. A failed write/readback rolls every word back to
// its previously observed state, including a writer that changed memory before
// reporting an RX/cache-flush failure. No setting is published on partial success.
template <typename Read, typename Write>
bool apply_capacity_words(CapacityWord *sites, bool enabled, Read read, Write write) {
    uint32_t before[kCapacitySiteCount]{};
    for (int i = 0; i < kCapacitySiteCount; ++i) {
        if (!sites[i].address || (sites[i].address & 3) || !read(sites[i].address, before[i])
            || (before[i] != sites[i].original && before[i] != sites[i].replacement)) return false;
    }
    for (int i = 0; i < kCapacitySiteCount; ++i) {
        const uint32_t wanted = enabled ? sites[i].replacement : sites[i].original;
        uint32_t now = 0;
        if (before[i] == wanted) continue;
        if (!write(sites[i].address, wanted) || !read(sites[i].address, now) || now != wanted) {
            for (int j = 0; j <= i; ++j) (void) write(sites[j].address, before[j]);
            return false;
        }
    }
    return true;
}
} // namespace home_layout
