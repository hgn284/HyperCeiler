/* SPDX-License-Identifier: AGPL-3.0-or-later */
// WP2 step 1 (2026-12-27): runtime image identity detection.
//
// Resolves the Dart image file backing the current libapp.so mapping, hashes
// it once, and reports which pinned plan variant (if any) the hash matches.
// Detection only: the single compiled plan, its A-gate and every write path
// are untouched by this header. A later WP2 step dispatches on the label.
#pragma once
#include "targets/systemui/ambient_sha256.h"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#ifdef __ANDROID__
#include <android/log.h>
#define HOME_IMAGE_LOG(...) \
    __android_log_print(ANDROID_LOG_INFO, "HyperCeiler.HomeLayout", __VA_ARGS__)
#else
#define HOME_IMAGE_LOG(...) ((void)0)
#endif

namespace home_startup {
namespace image_identity {
namespace {

struct KnownImage {
    const char *label;
    char sha[65];
};

// Pinned variants observed to date. Extend when a new launcher image is
// pinned; an unmatched hash logs match=unknown and changes no behavior.
constexpr KnownImage kKnown[] = {
    {"device", "83b9b818ca00f896edffee283e77cf2ec165e1e86b95b50922475a1f2235e3d0"},
    {"s44", "a37339e922e0dbebda37d0e10aba599bdec449a0bb8d170305b6cb7d5cfec992"},
    {"402", "c68b62dd4cbceb89b26e21ba7eb030a4422392da45cf40c21fae0c6d1d72085a"},
    {"405", "1b3b5425aa91db4d296ca021cf836749a2a2acf74f3b8bb636609a924f21ce01"},
};

// The Dart load bias is the libapp.so load base, so the mapping containing it
// is the image's first file-backed segment. Return that segment's file path.
bool find_image_path(uintptr_t bias, char *out, size_t capacity) {
    FILE *maps = std::fopen("/proc/self/maps", "re");
    if (maps == nullptr) return false;
    bool found = false;
    char line[1024];
    while (!found && std::fgets(line, sizeof(line), maps) != nullptr) {
        char *newline = std::strchr(line, '\n');
        if (newline != nullptr) *newline = '\0';
        unsigned long long begin = 0, end = 0, offset = 0, inode = 0;
        int position = 0;
        char perms[8] = {0}, device[32] = {0};
        // Layout: "start-end perms offset dev inode path"; dev holds no space.
        if (std::sscanf(line, "%llx-%llx %7s %llx %31s %llu %n",
                &begin, &end, perms, &offset, device, &inode, &position) < 6) continue;
        (void)offset;
        (void)inode;
        char *path = line + position;
        while (*path == ' ') ++path;
        if (*path == '\0') continue;  // anonymous mapping
        if (bias < begin || bias >= end) continue;
        const size_t length = std::strlen(path);
        if (length < 10 || std::strcmp(path + length - 10, "libapp.so") != 0) continue;
        if (length + 1 > capacity) break;
        std::memcpy(out, path, length + 1);
        found = true;
    }
    std::fclose(maps);
    return found;
}

// One-shot whole-file SHA-256. Pinned images are 29-33 MB; the buffer is
// transient and released before returning.
const char *hash_file(const char *path, char out_sha[65], long long *out_size) {
    FILE *file = std::fopen(path, "rb");
    if (file == nullptr) return "open-failed";
    std::fseek(file, 0, SEEK_END);
    const long long size = std::ftell(file);
    std::fseek(file, 0, SEEK_SET);
    if (size <= 0 || size > (128LL * 1024 * 1024)) { std::fclose(file); return "bad-size"; }
    uint8_t *buffer = static_cast<uint8_t *>(std::malloc(static_cast<size_t>(size)));
    if (buffer == nullptr) { std::fclose(file); return "oom"; }
    const size_t read = std::fread(buffer, 1, static_cast<size_t>(size), file);
    std::fclose(file);
    if (read != static_cast<size_t>(size)) { std::free(buffer); return "short-read"; }
    const auto digest = ambient_os4::sha256(buffer, static_cast<size_t>(size));
    std::free(buffer);
    static const char kHex[] = "0123456789abcdef";
    for (int i = 0; i < 32; ++i) {
        const uint8_t byte = digest[static_cast<size_t>(i)];
        out_sha[2 * i] = kHex[byte >> 4];
        out_sha[2 * i + 1] = kHex[byte & 0xf];
    }
    out_sha[64] = '\0';
    *out_size = size;
    return nullptr;
}

const char *match_label(const char sha[65]) {
    for (const auto &known : kKnown)
        if (std::strcmp(known.sha, sha) == 0) return known.label;
    return "unknown";
}

// Called at most once per process from execute() after the load bias is
// bound. Logs the runtime identity; never changes plan selection or outcome.
void report(uintptr_t bias) noexcept {
    char path[768] = {0};
    if (!find_image_path(bias, path, sizeof(path))) {
        HOME_IMAGE_LOG("image identity stage=lookup reason=no-named-libapp-mapping bias=0x%llx",
            static_cast<unsigned long long>(bias));
        return;
    }
    char sha[65] = {0};
    long long size = 0;
    const char *failure = hash_file(path, sha, &size);
    if (failure != nullptr) {
        HOME_IMAGE_LOG("image identity stage=hash reason=%s path=%s", failure, path);
        return;
    }
    HOME_IMAGE_LOG("image identity sha256=%s size=%lld match=%s path=%s",
        sha, size, match_label(sha), path);
}

} // namespace
} // namespace image_identity
} // namespace home_startup
