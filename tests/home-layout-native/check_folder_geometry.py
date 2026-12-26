#!/usr/bin/env python3
"""Guard the original-body folder animation path, including partial install fallback."""
from pathlib import Path
import re,sys
root=Path(__file__).resolve().parents[2]
h=(root/'app/src/main/cpp/targets/home/home_folder_geometry.h').read_text()
a=(root/'app/src/main/cpp/targets/home/home_layout_dart_arm64.S').read_text()
c=(root/'app/src/main/cpp/targets/home/home_layout_hooks.cpp').read_text(encoding='utf-8')
assert len(re.findall(r'\{"(?:WidgetPositionUtil.getCellPosition|FolderIconGetxController.calOriginPreviewIconLoc)"',h))==10  # 5 baseline + 5 device-family sites
stub=a[a.index('.macro folder_geometry_splice'):a.index('/* Both finished animation branches')]
assert 'sub sp, sp, #704' in stub and 'add sp, sp, #704' in stub
assert 'mov x2, sp' in stub and 'bl hc_layout_folder_body' in stub
assert 'hc_layout_folder_resume' in stub and 'hc_layout_folder_original' in stub
assert 'ldar w10, [x9]' in stub and 'cbz w10, 2f' in stub
assert 'str x16, [sp, #144]' in stub and 'ldr x16, [sp, #144]' in stub
assert 'mov x4, x27' in stub
assert 'adrp x17, hc_layout_folder_resume' in stub and 'br x17' in stub
assert 'adrp x16, hc_layout_folder_original' in stub
assert 'candidates[i].address + 16' in c and 'full_words' in c
assert 'unsigned kind, uintptr_t root' in c
assert 'frame[2] != body[2]' in c
assert 'workspace_write(fp, -0x18, workspace_read<double>(fp, -0x30))' in h
assert 'workspace_read<double>(fp, -0x18)' in h
assert 'top & 7' in (root/'app/src/main/cpp/targets/home/home_indicator_pair.h').read_text()
assert 'thread_local home_layout::WorkspaceRenderSnapshot rendered_workspace' in c
assert 'folder_ready || g_knobs[2]' in c
assert c.count('&rendered_workspace') == 2
assert 'rendered->begin_preview(fp, valid ? g[1] : 0)' in h
assert 'rendered->finish_preview(fp, top)' in h
assert 'd(1, workspace_read<double>(fp, -0x20), false)' in h
assert 'static_cast<int64_t>(workspace_read<uintptr_t>(fp, -8))' in h
assert 'workspace_read<uint32_t>(preview, 0x83)' in h
assert 'workspace_read<uintptr_t>(root, 0x40)' in h
assert 'workspace_read<uintptr_t>(root, 0x70)' in h
assert '"WidgetPositionUtil.getCellPosition", 0x270, 0x1b0' in h
print('folder original-body guards: PASS (10 windows; baseline+device whole bodies; +16 outside patches; partial install stock fallback; outgoing argument overwrite; rendered/off-state snapshots; thread-local cache; SP16/Dart8; device site4 +0x1b0; x16 spill@144; root=x27; x17 resume branch; column*stride re-arm; kind2 x0/x16 and kind4 x4 reproduction)')
if len(sys.argv)>1:
 from dart_dump import Elf,Symbols,engine
 e=Elf(sys.argv[1]);s=Symbols(sys.argv[2]);windows=[]
 base_section=h[:h.index('kFolderGeometrySitesDevice')]
 for name,size,offset,words in re.findall(r'\{"([^"]+)", (0x\w+), (0x\w+),\s*\{([^}]+)\}\}',base_section):
  va,z=max([(v,z) for v,z,n in s.entries if n==name],key=lambda t:t[1]);assert z==int(size,16)
  off=int(offset,16);expect=b''.join(int(w.strip(),16).to_bytes(4,'little') for w in words.split(','));assert e.read(va+off,16)==expect
  assert all(i.mnemonic not in ['bl','blr','b','ret'] for i in engine().disasm(expect,va+off))
  windows.append((va+off,va+off+16));print(f'fixture {name}+{off:#x}: exact 4 instructions; no relocated Dart call')
 assert all(not any(a<=b<b2 for a,b2 in windows) for _,b in windows)
 for name,label in [('WidgetPositionUtil.getCellPosition','kFolderPositionOriginal'),('FolderIconGetxController.calOriginPreviewIconLoc','kFolderSizeOriginal')]:
  text=h.split(label+'[] = {')[1].split('};')[0];expect=b''.join(int(w,16).to_bytes(4,'little') for w in re.findall('0x[0-9a-f]+',text))
  va,z=max([(v,z) for v,z,n in s.entries if n==name],key=lambda t:t[1]);assert len(expect)==z
  variant=bytearray(expect)
  calls=h.split(label.replace('Original','Calls7719')+'[] = {')[1].split('};')[0]
  for offset,word in re.findall(r'\{(0x[0-9a-f]+), (0x[0-9a-f]+)\}',calls):
   at=int(offset,16);variant[at:at+4]=int(word,16).to_bytes(4,'little')
  assert e.read(va,z) in (expect,variant)
 print('launcher 7719/7722 exact full bodies: PASS (129 + 169 original instructions)')
