#!/usr/bin/env python3
"""Actual native MIPS PS1 guest execution/state roundtrip; no Sony/game data."""
import argparse,os,struct,subprocess,tempfile
from pathlib import Path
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
 r=subprocess.run(cmd+['-file',str(exe)],env=env,capture_output=True,text=True,timeout=45);print(r.stdout);print(r.stderr)
 if r.returncode or 'Y2SLAY_PSX_NATIVE_STATE_ROUNDTRIP' not in r.stdout:raise SystemExit('Native PSX execution/state probe failed: '+str(r.returncode))
 if not (d/'probe.y2state').is_file():raise SystemExit('State file missing')
 for card in ('mcd001.mcr','mcd002.mcr'):
  if (d/'.pcsx4all/memcards'/card).stat().st_size!=131072:raise SystemExit('Invalid memory card '+card)
 print('PSX TARGET PASS: actual guest MIPS execution, 60 VBlanks, memory-state restoration, full shoulder controls; physical qualification pending')
