#!/usr/bin/env python3
"""Execute the actual patched receive operation on MIPS with faulted I/O."""
import argparse,hashlib,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('harness',type=Path);p.add_argument('--qemu',default='qemu-mipsel');a=p.parse_args()
with tempfile.TemporaryDirectory() as td:
 d=Path(td);n=65537;payload=bytes(range(251))*(n//251)+bytes(range(n%251));old=b'previous-good-file'
 for mode in range(7):
  path=d/'game.gba';path.write_bytes(old)
  r=subprocess.run([a.qemu,'-cpu','XBurstR2','-L',str(a.root),str(a.harness),str(path),str(mode),str(n)],capture_output=True,text=True,check=True,timeout=30)
  response=int(r.stdout.split()[0]);actual=path.read_bytes()
  if mode in (0,1,2):assert response==0x2001 and hashlib.sha256(actual).digest()==hashlib.sha256(payload).digest()
  else:assert response!=0x2001 and actual==old
  assert not list(d.glob('.y2slay-mtp-*'))
 print('NATIVE MTP RECEIVE PASS: fragments, EINTR, partial writes, disk-full, early EOF, cancel, fsync failure; exact byte hashes and old-file preservation')
