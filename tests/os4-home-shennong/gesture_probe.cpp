/* SPDX-License-Identifier: AGPL-3.0-or-later */
// Read libapp_launcher.so from stdin as data. No ARM64 code is executed.
#include "home_gestures_os4.h"
#include <cassert>
#include <iostream>
#include <iterator>

int main() {
    std::string image(std::istreambuf_iterator<char>(std::cin), {});
    constexpr std::string_view old = " on_swipe_stop mid_state: mid_state_swipe_outward=";
    constexpr std::string_view current = "on_swipe_stop result: should_invoke_back=";
    const auto legacy = image.find(old), result = image.find(current);
    const auto resolve = [&] {
        return home_gestures::resolve(std::as_bytes(std::span(image)));
    };
    const auto targets = resolve();
    if (!targets) {
        std::cerr << "Gesture dispatch unresolved\n";
        return 1;
    }
    assert(targets->home && targets->back && targets->home != targets->back);
    for (auto stub : targets->imports) assert(stub);
    std::cout << (legacy == image.npos ? "result" : "legacy")
              << " home=0x" << std::hex << targets->home << " back=0x" << targets->back
              << " scene=0x" << targets->scene << " mode=" << std::dec << targets->home_mode << '\n';

    if (legacy != image.npos) {
        // S44 contains both log strings. Damage the newer one and confirm
        // that the old handler still resolves identically.
        if (result != image.npos) {
            image[result] ^= 1;
            const auto again = resolve();
            assert(again && again->home == targets->home && again->back == targets->back);
            image[result] ^= 1;
        }
    } else {
        assert(result != image.npos);
        image[result] ^= 1;
        assert(!resolve());
        image[result] ^= 1;
    }
    // An extra legacy marker in the wrong function must defeat both
    // ambiguous legacy lookup and fallback, even with a valid new marker.
    const auto other = image.find(" apply_touchable_region (local coords): left=");
    assert(other != image.npos && other + old.size() <= image.size());
    image.replace(other, old.size(), old);
    assert(!resolve());
    std::cout << "Gesture dispatch and negative controls passed\n";
}
