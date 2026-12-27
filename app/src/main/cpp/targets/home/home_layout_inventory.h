/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
#include "nativehook/native_image.h"
#include <sstream>

namespace home_layout {
// Each stable read still takes two independent, complete inventories. A line
// that could belong to either container must end with its exact path (optionally
// followed by the kernel deletion marker). Keep every possible row, including
// writable/duplicate/sibling mappings. Only the normal NHK parser and image
// windows decide ownership. No state is reused across reads.
inline std::vector<nhk::FileMapping> layout_inventory(std::istream& maps,
    std::string_view native_path, std::string_view dart_path) {
    std::string candidates;
    std::string line;
    size_t lines=0, bytes=0;
    while (std::getline(maps,line)) {
        if (++lines>nhk::kMaxFileInventoryLines || line.size()>=nhk::kMaxFileInventoryBytes-bytes)
            return {};
        bytes+=line.size()+1;
        const auto normalized=nhk::strip_deleted(line);
        if ((!native_path.empty() && normalized.ends_with(native_path))
            || (!dart_path.empty() && normalized.ends_with(dart_path))) {
            candidates.append(line);
            candidates.push_back('\n');
        }
    }
    if (maps.bad() || !maps.eof() || candidates.empty()) return {};
    std::istringstream selected(std::move(candidates));
    return nhk::parse_file_mappings(selected);
}
} // namespace home_layout
