/* SPDX-License-Identifier: AGPL-3.0-or-later */
// WP2 step 2 dispatch matrix. The actual production executor runs over named
// file mappings: four standalone libapp.so copies (extracted-library stage)
// and one synthetic stored-zip container (launcher-APK stage). Real
// process_vm_readv/mprotect syscalls; the ROM is data, never executed.
//
// The discriminating evidence is which plan namespace initialize_consumers()
// was fed (each variant carries distinct indicator/folder tables). Guard
// bytes alone cannot discriminate: device guards also pass on S44 images.
// Each test forks, so recorded state never leaks between tests.
#include "targets/home/home_startup.h"
#include "targets/home/home_startup_plan.generated.h"
#include "targets/home/home_startup_plan_s44.generated.h"
#include "targets/home/home_startup_plan_402.generated.h"
#include "targets/home/home_startup_plan_405.generated.h"
#include "nativehook/elf_image.h"
#include "nativehook/native_image.h"
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <iterator>
#include <string>
#include <utility>
#include <vector>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

using namespace home_startup;
static size_t page_size=0;
static void *originals[64];
struct SavedPatch { uintptr_t addr=0; std::array<uint32_t,4> original{}; bool used=false; };
static SavedPatch saved[64];
static unsigned hooks=0;
struct Recorded {
    bool called=false;
    uintptr_t base=0;
    uintptr_t indicator[4]={0,0,0,0};
    uint32_t folder[5]={0,0,0,0,0};
};
static Recorded recorded;

namespace home_startup::detail {
HookBinding binding(unsigned i) noexcept {
    return i<64 ? HookBinding{reinterpret_cast<void *>(uintptr_t(0x10000+16*i)),&originals[i]} : HookBinding{};
}
void initialize_consumers(uintptr_t b,uintptr_t a,uintptr_t c,uintptr_t d,uintptr_t e,const uint32_t *f) noexcept {
    recorded.called=true;recorded.base=b;
    recorded.indicator[0]=a;recorded.indicator[1]=c;recorded.indicator[2]=d;recorded.indicator[3]=e;
    for(unsigned i=0;i<5;++i)recorded.folder[i]=f[i];
}
void publish_consumers(const home_layout::Config&,uint64_t) noexcept {}
void clear_consumers() noexcept {}
}
static bool auth(void *) { return true; }
static bool write16(void *target,const void *bytes) {
    const auto page=reinterpret_cast<uintptr_t>(target)&~(page_size-1);
    if(mprotect(reinterpret_cast<void *>(page),page_size,PROT_READ|PROT_WRITE|PROT_EXEC))return false;
    std::memcpy(target,bytes,16);
    return mprotect(reinterpret_cast<void *>(page),page_size,PROT_READ|PROT_EXEC)==0;
}
static int fake_hook(void *target,void *,void **original) {
    // Keep the pre-patch bytes so unhook is variant-independent.
    for(auto &s:saved)if(!s.used){s.used=true;s.addr=uintptr_t(target);std::memcpy(s.original.data(),target,16);break;}
    ++hooks;
    *original=reinterpret_cast<void *>(uintptr_t(0xab000000+hooks*16));
    const uint32_t code[]={0x58000050,0xd61f0200,hooks,0xf001cafe};
    return write16(target,code)?0:-1;
}
static int fake_unhook(void *target) {
    for(auto &s:saved)if(s.used&&s.addr==uintptr_t(target)){s.used=false;return write16(target,s.original.data())?0:-1;}
    return -1;
}
static home_layout::Config all_config() {
    home_layout::Config c;c.grid_enabled=true;c.cell_x=6;c.cell_y=7;
    for(auto &k:c.knobs){k.enabled=true;k.delta_dp=12;}
    c.knobs[6].delta_dp=2;c.knobs[7].delta_dp=1;
    auto &t=c.tweaks;t.folder_enabled=t.pad_enabled=t.fold_enabled=t.icon_scale_enabled=true;
    t.folder_cols=5;t.pad_major=9;t.pad_minor=6;t.fold_major=9;t.fold_minor=6;
    t.recents_no_clear=true;t.hotseat_unlimited=true;t.animation_open_enabled=t.animation_recents_enabled=true;
    t.animation_open_rate_percent=140;t.animation_recents_rate_percent=80;
    return c;
}
static Result apply(uintptr_t base) {
    const auto config=all_config();
    return execute({base,fake_hook,fake_unhook,&config,auth,nullptr});
}
static bool recorded_matches(const Recorded &r,uintptr_t base,
    const uint32_t *indicator,const uint32_t *folder) {
    return r.called&&r.base==base
        &&r.indicator[0]==indicator[0]&&r.indicator[1]==indicator[1]
        &&r.indicator[2]==indicator[2]&&r.indicator[3]==indicator[3]
        &&std::memcmp(r.folder,folder,sizeof(r.folder))==0;
}
static std::string read_file(const std::string &path) {
    std::ifstream input(path,std::ios::binary);assert(input);
    return std::string(std::istreambuf_iterator<char>{input},{});
}
static size_t image_extent(const std::string &raw) {
    const std::span<const std::byte> bytes(reinterpret_cast<const std::byte *>(raw.data()),raw.size());
    const auto segments=nhk::elf::parse_program_segments(bytes);assert(segments);
    size_t extent=0;
    for(const auto &s:*segments)if(s.type==1)extent=std::max(extent,size_t(s.vaddr+s.memsz));
    return (extent+page_size-1)&~(page_size-1);
}
// Maps a standalone image file. All four pinned images have p_offset==p_vaddr
// for every PT_LOAD segment (verified 2026-12-27), so the mapping start is
// the Dart load bias and base+va addresses the image's own bytes.
static uintptr_t map_named_image(const std::string &path) {
    const auto raw=read_file(path);
    const int fd=open(path.c_str(),O_RDONLY);assert(fd>=0);
    const void *mapped=mmap(nullptr,image_extent(raw),PROT_READ,MAP_PRIVATE,fd,0);
    assert(mapped!=MAP_FAILED);
    close(fd);
    return reinterpret_cast<uintptr_t>(mapped);
}
// Maps the synthetic stored-zip container. The bias is the stored entry's
// data offset inside the mapping, which is what resolve()'s container stage
// hashes and what the plan addresses must line up with.
static uintptr_t map_container(const std::string &path) {
    const auto raw=read_file(path);
    const auto entry=nhk::zip_stored_entry(path,"libapp.so");
    assert(entry);
    const int fd=open(path.c_str(),O_RDONLY);assert(fd>=0);
    const void *mapped=mmap(nullptr,raw.size(),PROT_READ,MAP_PRIVATE,fd,0);
    assert(mapped!=MAP_FAILED);
    close(fd);
    return reinterpret_cast<uintptr_t>(mapped)+entry->first;
}
// First byte at or after the 512-byte identity window that no device table
// touches: guards, words, capacity words and hook patches alike. Flipping it
// leaves the device plan byte-identical evidence while breaking the hash.
static size_t undiscovered_device_offset() {
    std::vector<std::pair<uint32_t,uint32_t>> spans;
    for(const auto &g:plan::kGuards)spans.emplace_back(g.va,g.va+g.size);
    for(const auto &w:plan::kWords)spans.emplace_back(w.va,w.va+4);
    for(const auto &w:plan::kCapacity)spans.emplace_back(w.va,w.va+4);
    for(const auto &h:plan::kHooks)spans.emplace_back(h.va,h.va+16);
    std::sort(spans.begin(),spans.end());
    uint32_t cursor=512;
    for(const auto &s:spans){
        if(s.first>cursor)return cursor;
        cursor=std::max(cursor,s.second);
    }
    return cursor;
}
static unsigned tests=0,failed=0;
static void test(const char *name,const std::function<void()> &fn) {
    ++tests;std::fflush(nullptr);
    const pid_t child=fork();assert(child>=0);
    if(child==0){fn();_exit(0);}
    int status=0;assert(waitpid(child,&status,0)==child);
    const bool ok=WIFEXITED(status)&&WEXITSTATUS(status)==0;
    if(!ok)++failed;
    std::printf("%s %s\n",ok?"PASS":"FAIL",name);
}
int main(int argc,char **argv) {
    assert(argc==7);
    page_size=sysconf(_SC_PAGESIZE);assert(page_size>0);
    {   // Prepare the unknown-image input once, before any fork: one byte of
        // a private S44 copy, outside every device table, changes only the hash.
        auto raw=read_file(argv[5]);
        const auto at=undiscovered_device_offset();
        assert(at<raw.size());
        raw[at]=static_cast<char>(static_cast<unsigned char>(raw[at])^1u);
        std::ofstream output(argv[5],std::ios::binary|std::ios::trunc);assert(output);
        output.write(raw.data(),static_cast<std::streamsize>(raw.size()));assert(output);
    }
    const uintptr_t device=map_named_image(argv[1]);
    const uintptr_t s44=map_named_image(argv[2]);
    const uintptr_t v402=map_named_image(argv[3]);
    const uintptr_t v405=map_named_image(argv[4]);
    const uintptr_t flipped=map_named_image(argv[5]);
    const uintptr_t container=map_container(argv[6]);
    test("dispatch device image keeps device plan",[device]{
        assert(prepare_for_child());
        const auto r=apply(device);
        assert(r.outcome==Outcome::Applied&&hooks==15);
        assert(recorded_matches(recorded,device,plan::kIndicatorBranches,plan::kFolderResume));
    });
    test("dispatch s44 image selects s44 plan",[s44]{
        assert(prepare_for_child());
        const auto r=apply(s44);
        assert(r.outcome==Outcome::Applied&&hooks==15);
        assert(recorded_matches(recorded,s44,plan_s44::kIndicatorBranches,plan_s44::kFolderResume));
        // Revoke dispatch follows the recorded variant: the S44 word journal
        // is exactly what service_revoke restores.
        request_revoke();
        const auto sr=service_revoke();
        assert(sr.error==Error::Revoked);
        for(const auto &w:plan_s44::kWords){
            uint32_t value=0;std::memcpy(&value,reinterpret_cast<void *>(s44+w.va),4);
            assert(value==w.original);
        }
    });
    test("dispatch 402 image selects 402 plan",[v402]{
        assert(prepare_for_child());
        const auto r=apply(v402);
        assert(r.outcome==Outcome::Applied&&hooks==15);
        assert(recorded_matches(recorded,v402,plan_402::kIndicatorBranches,plan_402::kFolderResume));
    });
    test("dispatch 405 image selects 405 plan",[v405]{
        assert(prepare_for_child());
        const auto r=apply(v405);
        assert(r.outcome==Outcome::Applied&&hooks==15);
        assert(recorded_matches(recorded,v405,plan_405::kIndicatorBranches,plan_405::kFolderResume));
    });
    test("dispatch unknown image falls back to device plan",[flipped]{
        assert(prepare_for_child());
        const auto r=apply(flipped);
        // The flipped byte sits outside every device table, so the device
        // plan still applies; the discriminator is that the device
        // indicator/folder tables were consumed, not the S44 ones.
        assert(recorded_matches(recorded,flipped,plan::kIndicatorBranches,plan::kFolderResume));
        assert(recorded.indicator[0]!=plan_s44::kIndicatorBranches[0]);
        assert(r.outcome==Outcome::Applied&&hooks==15);
    });
    test("dispatch stored zip container selects s44 plan",[container]{
        assert(prepare_for_child());
        const auto r=apply(container);
        assert(r.outcome==Outcome::Applied&&hooks==15);
        assert(recorded_matches(recorded,container,plan_s44::kIndicatorBranches,plan_s44::kFolderResume));
    });
    std::printf("{\"tests\":%u,\"passed\":%u,\"failed\":%u}\n",tests,tests-failed,failed);
    return failed?1:0;
}
