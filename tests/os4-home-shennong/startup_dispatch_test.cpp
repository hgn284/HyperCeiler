/* SPDX-License-Identifier: AGPL-3.0-or-later */
// Isolate the plan selector. The linked test has no runtime hook backend.
#include "home_startup.cpp"
#include <cassert>
#include <fstream>
#include <iostream>
#include <vector>

using namespace home_startup;

template<class Word>
static void check_guards(const std::vector<unsigned char>& image) {
    using P = plan_of<Word>;
    assert(image.size() >= sizeof(P::identity));
    assert(!std::memcmp(image.data(), P::identity, sizeof(P::identity)));
    for (const auto& g : P::guards) {
        assert(size_t(g.va) + g.size <= image.size());
        assert(size_t(g.offset) + g.size <= sizeof(P::guard_bytes));
        assert(!std::memcmp(image.data() + g.va, P::guard_bytes + g.offset, g.size));
    }
    std::cout << "startup_guard_regions=" << std::size(P::guards) << '\n';
}

int main(int argc, char **argv) {
    image_identity::Identity identity;
    assert(select_variant(identity) == PlanVariant::Unknown);
    identity.label = "device";
    identity.resolved = true;
    assert(select_variant(identity) == PlanVariant::Unknown);
    for (const auto& item : image_identity::kKnown) {
        std::memcpy(identity.sha, item.sha, sizeof(identity.sha));
        auto expected = std::strcmp(item.label, "device") == 0 ? PlanVariant::Device
            : std::strcmp(item.label, "s44") == 0 ? PlanVariant::S44
            : std::strcmp(item.label, "402") == 0 ? PlanVariant::V402 : PlanVariant::V405;
        assert(select_variant(identity) == expected);
        identity.sha[0] = 'z';
        assert(select_variant(identity) == PlanVariant::Unknown);
    }
    static_assert(((FolderSpacing | Workspace | FolderGeometry) & ~kUnsupported) == FolderSpacing);
    static_assert(declined_error(Workspace | FolderGeometry) == Error::UnsupportedConfiguration);
    static_assert(declined_error(PhoneGridRust) == Error::EarlierRustDeadline);
    static_assert(declined_error(IconScale) == Error::LateConfiguration);
    static_assert(declined_error(0) == Error::None);
    if (argc != 3 || std::strlen(argv[2]) != 64) return 2;
    std::memcpy(identity.sha, argv[2], sizeof(identity.sha));
    std::ifstream stream(argv[1],std::ios::binary | std::ios::ate);
    if (!stream || stream.tellg() <= 0 || stream.tellg() > 128 * 1024 * 1024) return 2;
    std::vector<unsigned char> bytes(static_cast<size_t>(stream.tellg()));
    stream.seekg(0);
    if (!stream.read(reinterpret_cast<char*>(bytes.data()),bytes.size())) return 2;
    switch (select_variant(identity)) {
        case PlanVariant::Device: check_guards<plan::Word>(bytes); break;
        case PlanVariant::S44: check_guards<plan_s44::Word>(bytes); break;
        case PlanVariant::V402: check_guards<plan_402::Word>(bytes); break;
        case PlanVariant::V405: check_guards<plan_405::Word>(bytes); break;
        case PlanVariant::Unknown: std::cout << "startup_guard_regions=unrecognised\n"; break;
    }
}
