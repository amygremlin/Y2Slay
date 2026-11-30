#!/usr/bin/env python3
import pathlib,struct,sys
p=pathlib.Path(sys.argv[1]); loader=pathlib.Path(sys.argv[2]).read_bytes()
assert p.stat().st_size==3200*1024*1024
with p.open('rb') as f:
 m=f.read(512); assert m[510:]==b'\x55\xaa'
 for idx,(typ,start,size) in enumerate([(0x0b,32,819168),(0x83,819200,3200*2048-819200)]):
  ent=m[446+16*idx:462+16*idx]; assert ent[4]==typ and struct.unpack_from('<II',ent,8)==(start,size)
 assert f.read(len(loader))==loader
 f.seek(32*512+82); assert f.read(8)==b'FAT32   '
 f.seek(819200*512+1024+56); assert f.read(2)==b'\x53\xef'
print('PASS: image size, MBR, bootloader, FAT32 and ext4 signatures')
