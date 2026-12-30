/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
#include "home_big_folder_size.h"

// Feed the actual decoded offsets to all seven scalar replays. The parent
// frame and boxed input stay live across both independent preview calls.
static void check_big_folder_replay(const home_layout::GridFieldOffsets& fields,
                                    const home_layout::BigFolderSizeSites& f) {
    using namespace home_layout;
    // 全关、水平值 28、回关的对照。八个预览格不应保留未缩放的宽度。
    for(unsigned mode=0;mode<7;++mode) {
        std::array<uint64_t,1024> data{},stack{};
        std::array<uint64_t,4096> thread{},table{};
        std::array<uint64_t,88> regs{};
        const auto grid=reinterpret_cast<uintptr_t>(data.data())+1;
        const auto controller=grid+1024,rx=grid+2048,strategy=grid+3072,box=grid+4096;
        const auto folder=grid+5120,info=grid+6144,null=grid+7168,heap=grid>>32;
        const auto saved=reinterpret_cast<uintptr_t>(regs.data());
        const auto fp=reinterpret_cast<uintptr_t>(stack.data()+512),parent=fp+1024;
        const auto thr=reinterpret_cast<uintptr_t>(thread.data()),tbl=reinterpret_cast<uintptr_t>(table.data());
        const bool dock=mode==1,enabled=mode!=2;
        const double side=mode==3?81.:(mode==4||mode==6)?0.:8.;
        const double ratio=(mode==0||mode==5)?0.96:1.;
        workspace_write(thr,f.table,tbl);
        workspace_write(tbl,f.singleton,controller);
        workspace_write(tbl,f.device_singleton,rx);
        workspace_write(controller,f.config_rx,uint32_t(rx));
        workspace_write(rx,f.rx_value,uint32_t(grid));
        workspace_write(grid,fields.columns,int64_t{4});
        workspace_write(grid,fields.rows,int64_t{6});
        workspace_write(grid,fields.cell_width,100.);
        workspace_write(grid,fields.cell_height,120.);
        workspace_write(folder,f.folder_info,uint32_t(info));
        workspace_write(info,f.span_x,int64_t(dock?1:2));
        workspace_write(info,f.span_y,int64_t(dock?1:2));
        workspace_write(strategy,f.hotseat,uint32_t(null+(dock?0x20:0x30)));
        workspace_write(box,7,200.);
        workspace_write(parent,f.producer_box,box);
        workspace_write(parent,f.receiver[0],strategy);
        workspace_write(fp,0,parent);
        WorkspaceRenderSnapshot rendered;
        if(mode>=4)rendered.rendered(grid,4,6,100.,120.,side,0.,100.*ratio,120.);
        auto run=[&](unsigned kind) {
            big_folder_size_body(kind?fp:parent,heap,saved,kind,thr,null,f,fields,side,enabled,0x10000,0x20000,
                                 mode>=4?&rendered:nullptr);
        };
        auto expect=[](uintptr_t p,int32_t off,double value){
            assert(std::abs(workspace_read<double>(p,off)-value)<1e-9);
        };
        regs[2]=strategy;regs[3]=box;
        workspace_write(saved,160,240.);
        run(0);
        expect(parent,f.producer_width,200.*ratio);
        expect(parent,f.producer_height,240.*ratio);
        expect(strategy,f.strategy_width,200.*ratio);
        expect(strategy,f.strategy_height,240.*ratio);
        for(unsigned axis=0;axis<2;++axis) {
            const double value=(axis?120.:100.)*ratio;
            workspace_write(fp,8,uintptr_t(0x10000+f.base_return));
            workspace_write(fp,f.receiver[1],strategy);
            regs[0]=grid;
            run(1+axis);
            expect(fp,f.base_local[axis],value);
            assert(regs[0]==(axis?rx:controller));
            workspace_write(fp,8,uintptr_t(0)); // unrelated parent must keep raw size
            regs[0]=grid;
            run(1+axis);
            expect(fp,f.base_local[axis],axis?120.:100.);
            workspace_write(fp,f.receiver[2],folder);
            workspace_write(fp,f.size_edit,0.5);
            regs[0]=grid;
            run(3+axis);
            expect(saved,160,value);
            expect(saved,176,0.5);
            expect(saved,192,value*0.5);
            assert(regs[0]==folder);
            workspace_write(fp,8,uintptr_t(0x10000+f.helper_return[axis]));
            workspace_write(fp,f.helper_receiver[axis],strategy);
            regs[0]=box;
            workspace_write(saved,160,0.25);
            run(5+axis);
            expect(fp,f.helper_width_local[axis],200.*ratio);
            expect(saved,192,50.*ratio);
            if(axis)assert(regs[2]==strategy);else expect(saved,160,4.);
        }
        if(mode>=4) assert(rendered.hits==2);
        expect(box,7,200.);
        expect(grid,fields.cell_width,100.);
        expect(grid,fields.cell_height,120.);
    }
}

static bool check_big_folder(const home_layout::features::GridGeometryFeature& geometry,
                             const std::vector<std::byte>& image,
                             const home_layout::features::FolderFeatures* folders,
                             const home_layout::features::MediumFolderFeature* medium) {
    using namespace home_layout;
    const auto& fields=geometry.fields;
    uint32_t declared=0;
    std::array<home_dynamic::Body,5> b;
    std::array<home_dynamic::Body,2> helpers;
    uint32_t va[5]{},helper_va[2]{};
    home_dynamic::Body check;
    BigFolderDockGetter dock;
    auto read=[&](uint32_t& address,home_dynamic::Body& out) {
        size_t span,offset;
        assert(std::cin>>address>>span>>offset);
        assert(span&&span<=0x4000&&!(span&3)&&offset<=image.size()&&span<=image.size()-offset);
        out.resize(span/4);
        std::memcpy(out.data(),image.data()+offset,span);
    };
    for(unsigned i=0;i<b.size();++i) {
        read(va[i],b[i]);
        if (i==3) assert(std::cin>>declared);
    }
    read(dock.check_va,check);
    read(dock.getter_va,dock.words);
    for(unsigned i=0;i<helpers.size();++i)read(helper_va[i],helpers[i]);
    // 以原件完整输入为参照。首项缺名时可恢复同一来源，任一冲突必须拒绝。
    const uint32_t original=va[0],length=uint32_t(b[0].size()*4);
    uint32_t bytes=length;
    auto accepts=[&](const auto* full,const auto* other,uint32_t size) {
        return features::workspace_folder_source(full,other,va,helper_va,size,bytes);
    };
    assert(accepts(folders,medium,length));
    assert(accepts(static_cast<decltype(folders)>(nullptr),medium,length));
    va[0]+=4;
    if(medium)assert(!accepts(static_cast<decltype(folders)>(nullptr),medium,length));
    if(folders)assert(!accepts(folders,static_cast<decltype(medium)>(nullptr),length));
    va[0]=bytes=0;
    assert(!accepts(static_cast<decltype(folders)>(nullptr),medium,0));
    assert(!accepts(folders,static_cast<decltype(medium)>(nullptr),0));
    if (folders && medium) {
        auto wrong=*medium;
        auto reject=[&]{assert(!accepts(folders,&wrong,0) && !va[0] && !bytes);wrong=*medium;};
        wrong.producer+=4;reject();
        wrong.producer_bytes=0;reject();
        wrong.producer_bytes=3;reject();
        wrong.producer_bytes=0x4004;reject();
        wrong.base+=4;reject();
        wrong.preview+=4;reject();
        wrong.geometry.caller_return+=4;reject();
        for(auto& field:wrong.geometry.dimensions){field+=4;reject();}
        for(unsigned i:{1u,3u}){va[i]+=4;reject();va[i]-=4;}
        std::swap(helper_va[0],helper_va[1]);reject();std::swap(helper_va[0],helper_va[1]);
        assert(accepts(folders,medium,0) && va[0]==original && bytes==length);
        va[0]+=4;assert(!accepts(folders,medium,length));va[0]=original;
        bytes-=4;assert(!accepts(folders,medium,length));bytes=length;
        assert(!accepts(folders,medium,length-4));
    } else {va[0]=original;bytes=length;}
    if (!features::folder_config_body(geometry,va[3],declared,b[3])) return false;
    BigFolderSizeSites f;
    if(!big_folder_size_sites(b,check,fields,f,&dock)){std::cerr<<"Failed big folder size sites\n";return false;}
    if(!big_folder_preview_sites(b[0],va[0],helpers,helper_va,f)){std::cerr<<"Failed big folder previews\n";return false;}
    if(!big_folder_callers(b,va,f)){std::cerr<<"Failed big folder callers\n";return false;}
    auto matches=[&]{
        BigFolderSizeSites candidate;
        return big_folder_size_sites(b,check,fields,candidate,&dock)
            &&big_folder_preview_sites(b[0],va[0],helpers,helper_va,candidate)
            &&big_folder_callers(b,va,candidate);
    };
    auto reject=[&](uint32_t& word) {
        word^=1;
        assert(!matches());
        word^=1;
    };
    const unsigned owners[]={0,1,1,2,2};
    for(unsigned i=0;i<7;++i) {
        auto& body=i<5?b[owners[i]]:helpers[i-5];
        const auto at=f.site[i]/4;
        reject(body[at]);
        if(i&&i<5)reject(body[at-1]);
        // Branch into the middle of any replay must also fail.
        body.push_back(0x14000000u|((uint32_t(at+1)-uint32_t(body.size()))&0x3ffffffu));
        assert(!matches());
        body.pop_back();
    }
    int flag=0,info=0;
    const bool getter=big_folder_dock_getter(check,b[2],dock,flag,info);
    if(getter) {
        for(unsigned i:{0u,4u,5u,7u,13u,15u,19u})reject(dock.words[i]);
        for(unsigned i:{11u,15u,19u,37u,58u,61u})reject(check[i]);
        const auto saved=dock.words;
        dock.words.resize(26);
        assert(!matches());
        dock.words=saved;
        for(unsigned axis=0;axis<2;++axis) {
            const auto at=f.site[3+axis]/4;
            assert(big_folder_inline_config(b,va,f,axis));
            for(unsigned i:{25+axis,22+axis,4u,2u})reject(b[2][at-i]);
        }
    }
    assert(matches());
    check_big_folder_replay(fields,f);
    std::cout<<"big_folder_dock="<<(getter?"getter":"inline")<<" scalar_replays=7 negative_controls=passed\n";
    return true;
}
