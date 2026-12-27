// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <cstddef>
#include <span>

namespace home_layout {
// The normal first-render probe never waits on the loader. A worker may
// briefly join a concurrent installation, but may not start a second one.
enum class GuardStatus { blocked, installing, published };

template<class Read, class Wait>
bool await_existing_guard(bool worker, Read read, Wait wait) {
    if (!worker) return false;
    for (unsigned retry = 0; ; ++retry) {
        const auto state = read();
        if (state != GuardStatus::installing) return state == GuardStatus::published;
        if (retry == 4) return false;
        wait();
    }
}

// Keep an existing first-render record intact, especially after a partially
// completed installation. The original descriptor must still match exactly.
template<class Slot>
bool prepare_layout_slot(Slot& slot, const Slot& wanted, bool pending) {
    if (!wanted.address || pending) return false;
    if (slot.address == 0) {
        if (slot.backend_owned || slot.registered || slot.patch_known) return false;
        slot = wanted;
        return true;
    }
    return slot.address == wanted.address && slot.source == wanted.source &&
           slot.replacement == wanted.replacement && slot.original == wanted.original &&
           slot.original_words == wanted.original_words;
}

// Caller validates the complete order first. Grid persistence is mandatory.
// A clean refusal of the optional workspace pair must not suppress unrelated
// first-frame controls. Never advance past an unsettled installation.
template<class Ensure, class Publish, class Settled>
bool install_first_order(std::span<const std::size_t> slots, std::size_t workspace_end,
                         Ensure ensure, Publish publish, Settled settled) {
    if (!workspace_end) return ensure(slots);
    if (workspace_end < 2 || workspace_end > slots.size()) return false;
    const auto prefix = workspace_end - 2;
    if (prefix && !ensure(slots.first(prefix))) return false;
    const auto pair = slots.subspan(prefix, 2);
    const bool ready = ensure(pair);
    if (ready) publish();
    else if (!settled(pair)) return false;
    const auto remaining = slots.subspan(workspace_end);
    const bool rest = remaining.empty() || ensure(remaining);
    return ready && rest;
}
} // namespace home_layout
