"""Extend a generated MP4's final media atom sparsely, keeping sample offsets valid.

This exercises large-file seeks and a moov beyond 700 MiB without distributing
an audiobook or spending CI time encoding hours of audio.
"""
import struct,sys
from pathlib import Path

def expand(source,target,minimum=700*1024*1024):
    raw=Path(source).read_bytes();pos=0;media=None
    while pos+8<=len(raw):
        size,kind=struct.unpack_from('>I4s',raw,pos)
        if size<8 or pos+size>len(raw):raise ValueError('Unexpected fixture atom')
        if kind==b'mdat':media=(pos,size)
        if kind==b'moov':
            if media is None or media[0]+media[1]!=pos:raise ValueError('Fixture moov must follow mdat')
            start,size=media;new_end=max(minimum,pos)
            if new_end-start>=2**32:raise ValueError('Fixture atom too large')
            with Path(target).open('wb') as out:
                out.write(raw[:start]);out.write(struct.pack('>I4s',new_end-start,b'mdat'));out.write(raw[start+8:pos]);out.seek(new_end);out.write(raw[pos:])
            return
        pos+=size
    raise ValueError('Missing fixture moov')

if __name__=='__main__':expand(sys.argv[1],sys.argv[2])
