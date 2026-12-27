/* SPDX-License-Identifier: AGPL-3.0-or-later */
// Isolate the plan selector. The linked test has no runtime hook backend.
#include "home_startup.cpp"
#include "home_binding_retry.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <vector>

using namespace home_startup;

static void check_workspace_mapping_retry() {
    for(unsigned mask=0;mask<256;++mask) {
        home_layout::Config config;
        for(unsigned i=0;i<config.knobs.size();++i)config.knobs[i].enabled=mask&(1u<<i);
        for(unsigned available:{0u,1u,2u,4u,5u}) {
            unsigned attempts=0;
            home_layout::retry_workspace_mapping(config.knobs,
                [&]{return attempts<available;},[&]{++attempts;});
            // Once the image exists its contract is final, even if the
            // first-render binder refused a malformed or unknown image.
            assert(attempts==((mask&0x1c)?std::min(4u,available):0u));
        }
    }
    std::cout<<"workspace_mapping_retry_cases=1280\n";
}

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
    check_workspace_mapping_retry();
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
