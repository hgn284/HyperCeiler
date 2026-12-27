/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
#include "nativehook/native_image.h"
#include <array>
#include <cstring>
#include <sstream>

namespace home_layout {
inline constexpr size_t kLayoutInventoryBlockBytes=8192;

// Each stable read still takes two independent, complete inventories. A line
// that could belong to either container must end with its exact path (optionally
// followed by the kernel deletion marker). Keep every possible row, including
// writable/duplicate/sibling mappings. Only the normal NHK parser and image
// windows decide ownership. No state is reused across reads.
inline std::vector<nhk::FileMapping> layout_inventory(std::istream& maps,
    std::string_view native_path, std::string_view dart_path) {
    std::string candidates, partial;
    size_t lines=0, bytes=0;
    const auto consume=[&](std::string_view line) {
        if (++lines>nhk::kMaxFileInventoryLines) return false;
        const auto normalized=nhk::strip_deleted(line);
        if ((!native_path.empty() && normalized.ends_with(native_path))
            || (!dart_path.empty() && normalized.ends_with(dart_path))) {
            candidates.append(line.data(),line.size());
            candidates.push_back('\n');
        }
        return true;
    };
    // A debug libc++ getline may invoke several out-of-line functions per
    // character. Read whole blocks and only copy a row if it crosses a block
    // boundary or could belong to one of the two containers.
    std::array<char,kLayoutInventoryBlockBytes> block;
    for (;;) {
        maps.read(block.data(),block.size());
        const auto n=maps.gcount();
        if (maps.bad() || (maps.fail()&&!maps.eof()) || n<0 || size_t(n)>block.size()
            || size_t(n)>nhk::kMaxFileInventoryBytes-bytes) return {};
        bytes+=size_t(n);
        const char* p=block.data();
        const char* end=p+n;
        while (p<end) {
            const auto* nl=static_cast<const char*>(std::memchr(p,'\n',size_t(end-p)));
            if (!nl) {
                partial.append(p,size_t(end-p));
                break;
            }
            if (partial.empty()) {
                if (!consume({p,size_t(nl-p)})) return {};
            } else {
                partial.append(p,size_t(nl-p));
                if (!consume(partial)) return {};
                partial.clear();
            }
            p=nl+1;
        }
        if (maps.eof()) break;
        if (!n) return {};
    }
    // As in parse_file_mappings, charge a virtual newline even for an
    // unterminated final row. Never return an earlier valid prefix on overflow.
    if (!partial.empty() && (bytes>=nhk::kMaxFileInventoryBytes || !consume(partial))) return {};
    if (candidates.empty()) return {};
    std::istringstream selected(std::move(candidates));
    return nhk::parse_file_mappings(selected);
}

// The caller does not know which APK contains the launcher yet. Keep all
// candidates in file order, including deleted, duplicate and writable rows.
// Only FindImageFromMappedApks and the subsequent cross-check choose a source.
inline std::vector<nhk::FileMapping> launcher_apk_inventory(std::istream& maps) {
    return layout_inventory(maps, ".apk", {});
}
} // namespace home_layout
