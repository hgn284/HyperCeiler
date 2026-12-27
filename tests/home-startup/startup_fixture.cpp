/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include "startup_fixture.h"
#include "targets/home/home_startup_plan.generated.h"
#include "targets/home/home_startup_plan_s44.generated.h"
#include "targets/home/home_startup_plan_402.generated.h"
#include "targets/home/home_startup_plan_405.generated.h"
#include "targets/home/home_image_identity.h"
#include "nativehook/elf_image.h"
#include <algorithm>
#include <atomic>
#include <cstring>
#include <fcntl.h>
#include <fstream>
#include <iterator>
#include <string>
#include <sys/mman.h>
#include <unistd.h>
extern "C" uint64_t hc_layout_startup_epoch_gate;
namespace startup_fixture {
namespace {
// WP2 step 2: the image is a private file mapping, so image_identity::resolve()
// observes the same named libapp.so mapping a production Dart load creates.
// Plan selection mirrors the executor's select_variant(): labels s44/402/405
// select the matching pinned plan; anything unresolved falls back to Device.
enum class PlanSelection { Device, S44, V402, V405 };
char *image_data = nullptr;
size_t image_size = 0;
PlanSelection plan_selection = PlanSelection::Device;
uintptr_t image_base = 0;
void *originals[15]{};
unsigned hooks = 0;
std::atomic<uint64_t> publish_mask{0};
void (*hook_event)(unsigned) = nullptr;
void (*publish_event)() = nullptr;

template<typename WordT> struct fixture_plan_of;
template<> struct fixture_plan_of<home_startup::plan::Word> {
    static constexpr const auto &guards = home_startup::plan::kGuards;
    static constexpr const auto &guard_bytes = home_startup::plan::kGuardBytes;
    static constexpr const auto &hooks = home_startup::plan::kHooks;
    static constexpr const auto &words = home_startup::plan::kWords;
    static constexpr const auto &capacity = home_startup::plan::kCapacity;
};
template<> struct fixture_plan_of<home_startup::plan_s44::Word> {
    static constexpr const auto &guards = home_startup::plan_s44::kGuards;
    static constexpr const auto &guard_bytes = home_startup::plan_s44::kGuardBytes;
    static constexpr const auto &hooks = home_startup::plan_s44::kHooks;
    static constexpr const auto &words = home_startup::plan_s44::kWords;
    static constexpr const auto &capacity = home_startup::plan_s44::kCapacity;
};
template<> struct fixture_plan_of<home_startup::plan_402::Word> {
    static constexpr const auto &guards = home_startup::plan_402::kGuards;
    static constexpr const auto &guard_bytes = home_startup::plan_402::kGuardBytes;
    static constexpr const auto &hooks = home_startup::plan_402::kHooks;
    static constexpr const auto &words = home_startup::plan_402::kWords;
    static constexpr const auto &capacity = home_startup::plan_402::kCapacity;
};
template<> struct fixture_plan_of<home_startup::plan_405::Word> {
    static constexpr const auto &guards = home_startup::plan_405::kGuards;
    static constexpr const auto &guard_bytes = home_startup::plan_405::kGuardBytes;
    static constexpr const auto &hooks = home_startup::plan_405::kHooks;
    static constexpr const auto &words = home_startup::plan_405::kWords;
    static constexpr const auto &capacity = home_startup::plan_405::kCapacity;
};

template<typename WordT>
int unhook_plan(void *target) {
    using P = fixture_plan_of<WordT>;
    const auto address = reinterpret_cast<uintptr_t>(target);
    if (!contains(address)) return -1;
    const uint32_t va = address - image_base;
    for (const auto &g : P::guards) if (g.va <= va && va + 16 <= g.va + g.size) {
        std::memcpy(target, P::guard_bytes + g.offset + va - g.va, 16); return 0;
    }
    return -1;
}
template<typename WordT>
bool all_words_original_plan() noexcept {
    using P = fixture_plan_of<WordT>;
    for (const auto &w : P::words) {
        uint32_t v = 0; std::memcpy(&v, image_data + w.va, 4); if (v != w.original) return false;
    }
    for (const auto &w : P::capacity) {
        uint32_t v = 0; std::memcpy(&v, image_data + w.va, 4); if (v != w.original) return false;
    }
    for (const auto &h : P::hooks) for (const auto &g : P::guards)
        if (g.va <= h.va && h.va + 16 <= g.va + g.size
            && std::memcmp(image_data + h.va, P::guard_bytes + g.offset + h.va - g.va, 16)) return false;
    return true;
}
}
bool load(const char *path) {
    std::ifstream file(path, std::ios::binary); if (!file) return false;
    std::string raw(std::istreambuf_iterator<char>{file}, {});
    std::span<const std::byte> bytes(reinterpret_cast<const std::byte *>(raw.data()), raw.size());
    const auto segments = nhk::elf::parse_program_segments(bytes); if (!segments) return false;
    uint64_t extent = 0;
    for (const auto &s : *segments) if (s.type == 1) {
        if (s.vaddr + s.memsz > (1u << 28) || !nhk::in_image(bytes.size(), s.offset, s.filesz)) return false;
        if (s.offset != s.vaddr) return false; // file mapping only matches vaddr when p_offset == p_vaddr
        extent = std::max(extent, s.vaddr + s.memsz);
    }
    const size_t page = static_cast<size_t>(sysconf(_SC_PAGESIZE));
    const size_t mapped = (extent + page - 1) / page * page;
    const int fd = ::open(path, O_RDONLY); if (fd < 0) return false;
    void *mapping = ::mmap(nullptr, mapped, PROT_READ | PROT_WRITE, MAP_PRIVATE, fd, 0);
    ::close(fd);
    if (mapping == MAP_FAILED) return false;
    // Reproduce the previous zero-filled image byte-for-byte: bss tails and
    // inter-segment gaps read as zeros; segment contents come from the file.
    std::memset(mapping, 0, mapped);
    for (const auto &s : *segments) if (s.type == 1)
        std::memcpy(static_cast<char *>(mapping) + s.vaddr, raw.data() + s.offset, s.filesz);
    image_data = static_cast<char *>(mapping);
    image_base = reinterpret_cast<uintptr_t>(mapping);
    image_size = extent;
    const auto identity = home_startup::image_identity::resolve(image_base);
    plan_selection = !identity.resolved ? PlanSelection::Device
        : std::strcmp(identity.label, "s44") == 0 ? PlanSelection::S44
        : std::strcmp(identity.label, "402") == 0 ? PlanSelection::V402
        : std::strcmp(identity.label, "405") == 0 ? PlanSelection::V405
        : PlanSelection::Device;
    return true;
}
uintptr_t base() noexcept { return image_base; }
bool contains(uintptr_t a) noexcept { return image_base && a >= image_base && a - image_base < image_size; }
int hook(void *target, void *, void **original) {
    const auto address = reinterpret_cast<uintptr_t>(target);
    if (!contains(address) || address - image_base + 16 > image_size || !original) return -1;
    ++hooks;
    if (hook_event) hook_event(hooks);
    *original = reinterpret_cast<void *>(uintptr_t(0xab000000 + hooks * 16));
    const uint32_t words[] = {0x58000050, 0xd61f0200, hooks, 0xf001cafe};
    std::memcpy(target, words, sizeof(words)); return 0;
}
int unhook(void *target) {
    switch (plan_selection) {
    case PlanSelection::S44: return unhook_plan<home_startup::plan_s44::Word>(target);
    case PlanSelection::V402: return unhook_plan<home_startup::plan_402::Word>(target);
    case PlanSelection::V405: return unhook_plan<home_startup::plan_405::Word>(target);
    default: return unhook_plan<home_startup::plan::Word>(target);
    }
}
bool all_words_original() noexcept {
    switch (plan_selection) {
    case PlanSelection::S44: return all_words_original_plan<home_startup::plan_s44::Word>();
    case PlanSelection::V402: return all_words_original_plan<home_startup::plan_402::Word>();
    case PlanSelection::V405: return all_words_original_plan<home_startup::plan_405::Word>();
    default: return all_words_original_plan<home_startup::plan::Word>();
    }
}
bool gate_enabled() noexcept { return __atomic_load_n(&hc_layout_startup_epoch_gate, __ATOMIC_ACQUIRE) & 1; }
unsigned hook_count() noexcept { return hooks; }
uint64_t published_mask() noexcept { return publish_mask.load(); }
void set_hook_event(void (*event)(unsigned)) noexcept { hook_event = event; }
void set_publish_event(void (*event)()) noexcept { publish_event = event; }
}
bool home_startup_test_read(uintptr_t at, void *out, size_t size) noexcept {
    if (!startup_fixture::contains(at) || size > startup_fixture::image_size - (at - startup_fixture::base())) return false;
    std::memcpy(out, reinterpret_cast<void *>(at), size); return true;
}
bool home_startup_test_write(uintptr_t at, const void *from, size_t size) noexcept {
    if (!startup_fixture::contains(at) || size > startup_fixture::image_size - (at - startup_fixture::base())) return false;
    std::memcpy(reinterpret_cast<void *>(at), from, size); return true;
}
int home_startup_test_protect(uintptr_t, size_t, int) noexcept { return 0; }
namespace home_startup::detail {
HookBinding binding(unsigned i) noexcept {
    return i < 15 ? HookBinding{reinterpret_cast<void *>(uintptr_t(0x1000 + i * 16)), &startup_fixture::originals[i]}
        : HookBinding{};
}
void initialize_consumers(uintptr_t, uintptr_t, uintptr_t, uintptr_t, uintptr_t, const uint32_t *) noexcept {}
void publish_consumers(const home_layout::Config &, uint64_t applied) noexcept {
    startup_fixture::publish_mask.store(applied);
    if (startup_fixture::publish_event) startup_fixture::publish_event();
}
void clear_consumers() noexcept { startup_fixture::publish_mask.store(0); }
}
