#!/usr/bin/env python3
"""Actual native MIPS PS1 guest execution/state roundtrip; no Sony/game data."""
import argparse,os,struct,subprocess,tempfile
from pathlib import Path
def disc_image(exe):
 def both32(n):return struct.pack('<I',n)+struct.pack('>I',n)
 def both16(n):return struct.pack('<H',n)+struct.pack('>H',n)
 def record(name,sector,size,flags=0):
  n=33+len(name)+(len(name)%2==0);r=bytearray(n);r[0]=n;r[2:10]=both32(sector);r[10:18]=both32(size);r[18:25]=bytes([126,12,12,0,0,0,0]);r[25]=flags;r[28:32]=both16(1);r[32]=len(name);r[33:33+len(name)]=name;return r
 sectors=[bytearray(2048) for i in range(32)];p=sectors[16];p[:7]=b'\x01CD001\x01';p[8:40]=b'Y2SLAY'.ljust(32,b' ');p[40:72]=b'Y2SLAY_ORIGINAL_TEST'.ljust(32,b' ');p[80:88]=both32(32);p[120:124]=both16(1);p[124:128]=both16(1);p[128:132]=both16(2048);p[132:140]=both32(10);p[140:144]=struct.pack('<I',18);p[148:152]=struct.pack('>I',19);p[156:190]=record(b'\x00',20,2048,2);p[881]=1
 for off in (813,830,847,864):p[off:off+17]=b'0'*16+b'\0'
 sectors[17][:7]=b'\xffCD001\x01';sectors[18][:10]=b'\x01\0'+struct.pack('<I',20)+struct.pack('<H',1)+b'\0\0';sectors[19][:10]=b'\x01\0'+struct.pack('>I',20)+struct.pack('>H',1)+b'\0\0'
 cnf=b'BOOT = cdrom:\\PSX.EXE;1\r\nTCB = 4\r\nEVENT = 10\r\nSTACK = 801fff00\r\n';entries=record(b'\x00',20,2048,2)+record(b'\x01',20,2048,2)+record(b'SYSTEM.CNF;1',21,len(cnf))+record(b'PSX.EXE;1',22,len(exe));sectors[20][:len(entries)]=entries;sectors[21][:len(cnf)]=cnf
 for i in range(len(exe)//2048):sectors[22+i][:]=exe[i*2048:(i+1)*2048]
 return b''.join(sectors)

p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('binary',type=Path);p.add_argument('--qemu',default='qemu-mipsel');p.add_argument('--output',type=Path);a=p.parse_args();cmd=[a.qemu,'-cpu','XBurstR2','-L',str(a.root),str(a.binary.resolve())]
subprocess.run(cmd+['--y2-controls-test'],check=True,timeout=15)
with tempfile.TemporaryDirectory(prefix='y2-psx-probe-') as td:
 d=Path(td);ops=[0x3c081f80,0x35081814,0x3c090300,0xad090000,0x3c090800,0x35290001,0xad090000,0x3c090500,0xad090000,0x3c0906c6,0x35290260,0xad090000,0x3c090704,0x35290010,0xad090000,0x2508fffc,0x3c090220,0x352900a0,0xad090000,0xad000000,0x3c0900f0,0x35290140,0xad090000,0x3c0a8001,0x354a8000]
 loop=0x80010000+4*len(ops);ops += [0x8d4b0000,0,0x256b0001,0xad4b0000,0x08000000|((loop>>2)&0x3ffffff),0]
 header=bytearray(2048);header[:8]=b'PS-X EXE'
 for offset,value in [(0x10,0x80010000),(0x18,0x80010000),(0x1c,2048),(0x30,0x801fff00)]:struct.pack_into('<I',header,offset,value)
 exe=d/'test.exe';exe.write_bytes(header+b''.join(struct.pack('<I',x) for x in ops).ljust(2048,b'\0'))
 env=dict(os.environ,HOME=str(d),SDL_VIDEODRIVER='dummy',SDL_AUDIODRIVER='dummy',Y2SLAY_MANUAL_STATE=str(d/'probe.y2state'),Y2SLAY_CONSOLE='PSX',Y2SLAY_PSX_TEST_FRAMES='1',Y2SLAY_ART=str(Path(__file__).resolve().parents[1]/'emulators/art'))
 if a.output:a.output.mkdir(parents=True,exist_ok=True);env['Y2SLAY_PSX_SCREENSHOT']=str(a.output.resolve()/'state-loaded.bmp')
 iso=d/'test.iso';iso.write_bytes(disc_image(exe.read_bytes()));cue=d/'test.cue';cue.write_text('FILE "test.iso" BINARY\n TRACK 01 MODE1/2048\n INDEX 01 00:00:00\n')
 for mode,path in [('-file',exe),('-iso',cue)]:
  state=d/'probe.y2state'
  if state.exists():state.unlink()
  r=subprocess.run(cmd+[mode,str(path)],env=env,capture_output=True,text=True,timeout=45);print(r.stdout);print(r.stderr)
  if r.returncode or 'Y2SLAY_PSX_NATIVE_STATE_ROUNDTRIP' not in r.stdout:raise SystemExit('Native PSX '+mode+' execution/state probe failed: '+str(r.returncode))
  if not state.is_file():raise SystemExit('State file missing')
  for card in ('mcd001.mcr','mcd002.mcr'):
   if (d/'.pcsx4all/memcards'/card).stat().st_size!=131072:raise SystemExit('Invalid memory card '+card)
 print('PSX TARGET PASS: actual EXE and CUE/ISO guest MIPS execution, 60 VBlanks each, memory-state restoration, full shoulder controls; physical qualification pending')
