// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <chrono>
#include <cstddef>
#include <initializer_list>
#include <span>

namespace home_layout {
// A cold OS4 runtime inventory can finish hundreds of milliseconds after
// discovery. Only the layout worker may wait once for the current owner.
// Never wait on the loader or start a second installation on timeout.
enum class GuardStatus { blocked, installing, published };
inline constexpr std::chrono::milliseconds kGuardJoinBudget{400};

template<class Read, class Wait>
bool await_existing_guard(bool worker, Read read, Wait wait) {
    if (!worker || read() == GuardStatus::blocked) return false;
    // Publication can precede the owner's unlock. Recheck under the lock
    // because the current generation may have been retired in the meantime.
    return wait(kGuardJoinBudget) && read() == GuardStatus::published;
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
// A clean refusal of either optional pair must not suppress unrelated
// first-frame controls. Never advance past an unsettled installation.
template<class Ensure, class Publish, class Settled>
bool install_first_order(std::span<const std::size_t> slots, std::size_t workspace_end,
                         std::size_t dock_end, Ensure ensure, Publish publish, Settled settled) {
    if (!workspace_end && !dock_end) return ensure(slots);
    const auto first_end = workspace_end ? workspace_end : dock_end;
    if (first_end < 2 || first_end > slots.size() || dock_end > slots.size()) return false;
    if (workspace_end && dock_end && (dock_end < 2 || dock_end - 2 != workspace_end)) return false;
    const auto prefix = first_end - 2;
    if (prefix && !ensure(slots.first(prefix))) return false;
    bool ready = true;
    for (const auto end : {workspace_end,dock_end}) {
        if (!end) continue;
        const auto pair = slots.subspan(end - 2, 2);
        if (ensure(pair)) publish(pair);
        else {
            if (!settled(pair)) return false;
            ready = false;
        }
    }
    const auto remaining = slots.subspan(dock_end ? dock_end : workspace_end);
    const bool rest = remaining.empty() || ensure(remaining);
    return ready && rest;
}
} // namespace home_layout
