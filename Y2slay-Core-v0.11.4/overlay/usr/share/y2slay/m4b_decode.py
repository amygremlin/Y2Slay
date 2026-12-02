#!/usr/bin/env python3
"""Stream AAC/ALAC MP4 through bounded remux windows, never a full sample index.

FFmpeg's ordinary MOV demuxer expands every compressed sample into a large
AVIndexEntry array. Long audiobooks exceed the RG280V's memory even when the
encoded media is never loaded. Read the original compact tables in pages and
present FFmpeg with one small self-contained audio window at a time instead.
"""
import argparse,array,bisect,os,struct,subprocess,sys,tempfile
from pathlib import Path

MAX_ATOMS=30000
MAX_SAMPLES=60000000
WINDOW_SECONDS=20
WINDOW_BYTES=8*1024*1024

def atom(kind,data=b''):
    return struct.pack('>I4s',len(data)+8,kind)+data

def u32(data):return struct.unpack('>I',data)[0]
def u64(data):return struct.unpack('>Q',data)[0]

class MP4Error(ValueError):pass
class UnsupportedMP4(MP4Error):pass

class Table:
    def __init__(self,path,offset,count,width):
        self.f=open(path,'rb');self.offset=offset;self.count=count;self.width=width;self.page=-1;self.raw=b'';self.prefix={0:0};self.prefix_keys=[0]
    def get(self,index):
        if not 0<=index<self.count:raise MP4Error('Sample table index is outside its bounds')
        page=index//1024
        if page!=self.page:
            self.f.seek(self.offset+page*1024*self.width);self.raw=self.f.read(min(1024,self.count-page*1024)*self.width);self.page=page
        at=(index%1024)*self.width
        if at+self.width>len(self.raw):raise MP4Error('Truncated sample table')
        return int.from_bytes(self.raw[at:at+self.width],'big')
    def total(self,start,end):
        if self.width!=4 or not 0<=start<=end<=self.count:raise MP4Error('Invalid sample sum')
        result=0
        for at in range(start,end,16384):
            n=min(16384,end-at);self.f.seek(self.offset+at*4);raw=self.f.read(n*4)
            if len(raw)!=n*4:raise MP4Error('Truncated sample sizes')
            values=array.array('I');values.frombytes(raw)
            if sys.byteorder!='big':values.byteswap()
            result+=sum(values)
        return result
    def sum_to(self,end):
        if not 0<=end<=self.count:raise MP4Error('Invalid sample offset')
        start=self.prefix_keys[bisect.bisect_right(self.prefix_keys,end)-1];result=self.prefix[start]
        while start<end:
            stop=min(end,((start//16384)+1)*16384);result+=self.total(start,stop);start=stop
            if start not in self.prefix:self.prefix_keys.insert(bisect.bisect_left(self.prefix_keys,start),start)
            self.prefix[start]=result
        if len(self.prefix)>8192:
            self.prefix={k:v for k,v in self.prefix.items() if k%16384==0 or k==end};self.prefix_keys=sorted(self.prefix)
        return result
    def close(self):self.f.close()

class Reader:
    def __init__(self,path):
        self.file=None;self.tables=[]
        try:self.parse(path)
        except BaseException:self.close();raise
    def parse(self,path):
        self.path=Path(path);self.file=open(path,'rb');self.size=os.fstat(self.file.fileno()).st_size;self.tables=[];self.budget=MAX_ATOMS;self.media_start=0;self.presentation_ticks=None
        top=list(self.atoms(0,self.size));moov=next((a for a in top if a[0]==b'moov'),None)
        if moov is None:raise MP4Error('M4B has no movie metadata (incomplete transfer?)')
        movie=list(self.atoms(moov[1],moov[2]));mvhd=next((a for a in movie if a[0]==b'mvhd'),None)
        if mvhd is None:raise MP4Error('M4B has no movie clock')
        self.movie_scale=self.clock(mvhd)[0]
        if not 0<self.movie_scale<=1000000000:raise MP4Error('Invalid movie clock')
        selected=None
        for track in (a for a in movie if a[0]==b'trak'):
            children=list(self.atoms(track[1],track[2]));mdia=next((a for a in children if a[0]==b'mdia'),None)
            if not mdia:continue
            md=list(self.atoms(mdia[1],mdia[2]));hdlr=next((a for a in md if a[0]==b'hdlr'),None)
            if hdlr and self.read(hdlr[1]+8,4)==b'soun':selected=(children,md);break
        if selected is None:raise MP4Error('M4B has no audio track')
        track,md=selected;mdhd=next((a for a in md if a[0]==b'mdhd'),None)
        if not mdhd:raise MP4Error('M4B has no audio clock')
        self.scale,self.media_ticks=self.clock(mdhd)
        if self.media_ticks==0:raise UnsupportedMP4('Fragmented M4B uses the legacy decoder path')
        if not 1<=self.scale<=768000 or not 0<self.media_ticks<=self.scale*864000:raise MP4Error('Invalid or unsupported M4B duration')
        edts=next((a for a in track if a[0]==b'edts'),None)
        if edts:
            elst=next((a for a in self.atoms(edts[1],edts[2]) if a[0]==b'elst'),None)
            if elst:self.edits(elst)
        minf=next((a for a in md if a[0]==b'minf'),None)
        stbl=next((a for a in self.atoms(minf[1],minf[2]) if a[0]==b'stbl'),None) if minf else None
        if not stbl:raise MP4Error('M4B has no audio sample tables')
        boxes={a[0]:a for a in self.atoms(stbl[1],stbl[2])}
        if b'ctts' in boxes:raise UnsupportedMP4('Audio composition offsets use the legacy decoder path')
        for name in (b'stsd',b'stsz',b'stsc',b'stts'):
            if name not in boxes:raise MP4Error('Missing audio sample table '+name.decode())
        stsd=boxes[b'stsd'];raw=self.read(stsd[1],stsd[2]-stsd[1],1024*1024)
        if len(raw)>=8 and u32(raw[4:8])!=1:raise UnsupportedMP4('Multiple audio descriptions use the legacy decoder path')
        if len(raw)<16 or raw[12:16] not in (b'mp4a',b'alac'):raise MP4Error('Only one AAC or ALAC audio description is supported')
        self.codec=raw[12:16].decode();self.stsd=atom(b'stsd',raw)
        sizes=boxes[b'stsz'];self.fixed_size=u32(self.read(sizes[1]+4,4));self.count=u32(self.read(sizes[1]+8,4))
        if not 0<self.count<=MAX_SAMPLES:raise MP4Error('Empty, fragmented or excessively large audio sample table')
        self.sizes=None if self.fixed_size else self.table(sizes,12,self.count,4)
        self.stsc=self.entries(boxes[b'stsc'],12);self.stts=self.entries(boxes[b'stts'],8)
        offsets=boxes.get(b'stco') or boxes.get(b'co64')
        if offsets is None:raise MP4Error('No audio chunk offsets')
        self.chunks=self.entries(offsets,8 if offsets[0]==b'co64' else 4)
        self.duration_ticks=self.presentation_ticks if self.presentation_ticks is not None else self.media_ticks-self.media_start
        if self.duration_ticks<=0:raise MP4Error('Audio edit list has no playable duration')
        self.time_samples=array.array('Q');self.time_ticks=array.array('Q');self.time_stride=max(1,(self.stts.count//2+4095)//4096)
        count=tick=0
        for i in range(self.stts.count//2):
            if i%self.time_stride==0:self.time_samples.append(count);self.time_ticks.append(tick)
            n,d=self.stts.get(i*2),self.stts.get(i*2+1)
            if not n or not d:raise MP4Error('Zero-duration/count audio run')
            count+=n;tick+=n*d
        if count!=self.count:raise MP4Error('Audio time/sample count mismatch')
    def read(self,offset,n,limit=65536):
        if n<0 or n>limit or offset<0 or offset+n>self.size:raise MP4Error('MP4 metadata exceeds file or memory bounds')
        self.file.seek(offset);raw=self.file.read(n)
        if len(raw)!=n:raise MP4Error('Incomplete M4B data')
        return raw
    def atoms(self,start,end):
        while start+8<=end:
            self.budget-=1
            if self.budget<0:raise MP4Error('Excessive MP4 nesting/atoms')
            raw=self.read(start,8);n=u32(raw[:4]);kind=raw[4:8];header=8
            if n==1:n=u64(self.read(start+8,8));header=16
            elif n==0:n=end-start
            if n<header or n>end-start:raise MP4Error('Broken MP4 atom size (incomplete transfer?)')
            yield kind,start+header,start+n
            start+=n
    def clock(self,box):
        version=self.read(box[1],1)[0]
        if version==0:return u32(self.read(box[1]+12,4)),u32(self.read(box[1]+16,4))
        if version==1:return u32(self.read(box[1]+20,4)),u64(self.read(box[1]+24,8))
        raise MP4Error('Unsupported MP4 clock version')
    def edits(self,box):
        p=box[1];version=self.read(p,1)[0];n=u32(self.read(p+4,4));width=20 if version==1 else 12
        if version not in (0,1) or n>2 or p+8+n*width>box[2]:raise UnsupportedMP4('Complex audio edits use the legacy decoder path')
        for i in range(n):
            raw=self.read(p+8+i*width,width);duration=int.from_bytes(raw[:8 if version else 4],'big');at=8 if version else 4;media=int.from_bytes(raw[at:at+(8 if version else 4)],'big',signed=True)
            if raw[-4:]!=b'\0\1\0\0' or media<0:raise UnsupportedMP4('Empty/rate-changing audio edits use the legacy decoder path')
            if i:raise UnsupportedMP4('Multiple audio edits use the legacy decoder path')
            self.media_start=media;self.presentation_ticks=duration*self.scale//self.movie_scale
    def table(self,box,skip,count,width):
        if count<0 or count*width>box[2]-box[1]-skip:raise MP4Error('Truncated MP4 table')
        t=Table(self.path,box[1]+skip,count,width);self.tables.append(t);return t
    def entries(self,box,width):
        entries=u32(self.read(box[1]+4,4))
        if entries>MAX_SAMPLES:raise MP4Error('Too many audio table entries')
        # stsc/stts tuples are read as flat uint32 words; offsets retain 64 bits.
        word=8 if box[0]==b'co64' else 4
        return self.table(box,8,entries*(width//word),word)
    def sample_time(self,index):
        checkpoint=bisect.bisect_right(self.time_samples,index)-1
        sample=self.time_samples[checkpoint];tick=self.time_ticks[checkpoint]
        for i in range(checkpoint*self.time_stride,self.stts.count//2):
            count,delta=self.stts.get(i*2),self.stts.get(i*2+1)
            if not delta:raise MP4Error('Zero-duration audio sample')
            if index<sample+count:return tick+(index-sample)*delta,delta
            sample+=count;tick+=count*delta
        raise MP4Error('Sample time is missing')
    def sample_at(self,tick):
        checkpoint=max(0,bisect.bisect_right(self.time_ticks,tick)-1)
        sample=self.time_samples[checkpoint];elapsed=self.time_ticks[checkpoint]
        for i in range(checkpoint*self.time_stride,self.stts.count//2):
            count,delta=self.stts.get(i*2),self.stts.get(i*2+1)
            if not delta:raise MP4Error('Zero-duration audio sample')
            if tick<elapsed+count*delta:return min(self.count-1,sample+(tick-elapsed)//delta)
            sample+=count;elapsed+=count*delta
        return self.count-1
    def packet(self,index):
        before=0
        for i in range(self.stsc.count//3):
            first,per,description=[self.stsc.get(i*3+j) for j in range(3)]
            next_chunk=self.stsc.get((i+1)*3) if i+1<self.stsc.count//3 else self.chunks.count+1
            if first<1 or next_chunk<=first or not per or description!=1:raise MP4Error('Invalid audio chunk map')
            samples=(next_chunk-first)*per
            if index<before+samples:
                chunk=first-1+(index-before)//per;chunk_sample=before+((index-before)//per)*per
                size=self.fixed_size or self.sizes.get(index)
                offset=self.chunks.get(chunk)+(index-chunk_sample)*self.fixed_size if self.fixed_size else self.chunks.get(chunk)+self.sizes.sum_to(index)-self.sizes.sum_to(chunk_sample)
                if not 0<size<=WINDOW_BYTES or offset<0 or offset+size>self.size:raise MP4Error('Audio packet exceeds file or memory bounds')
                return offset,size
            before+=samples
        raise MP4Error('Audio packet has no chunk')
    def window(self,presentation_tick,limit=None):
        target=self.media_start+presentation_tick;first=max(0,self.sample_at(target)-(2 if self.codec=='mp4a' else 0));start,_=self.sample_time(first)
        end=min(self.media_start+self.duration_ticks,target+WINDOW_SECONDS*self.scale,self.media_start+limit if limit is not None else self.media_start+self.duration_ticks);samples=[];tick=start;size=0;index=first
        while index<self.count and tick<end:
            offset,n=self.packet(index);_,delta=self.sample_time(index)
            if samples and size+n>WINDOW_BYTES:end=min(end,tick);break
            samples.append((offset,n,delta));size+=n;tick+=delta;index+=1
        if not samples or end<=target:raise MP4Error('No decodable audio window')
        header=self.header(samples);temp=tempfile.TemporaryFile()
        try:
            temp.write(header)
            for offset,n,_ in samples:
                self.file.seek(offset)
                while n:
                    block=self.file.read(min(n,65536))
                    if not block:raise MP4Error('Truncated media packet')
                    temp.write(block);n-=len(block)
            temp.seek(0);return temp,(target-start)/self.scale,(end-target)/self.scale,end-self.media_start
        except BaseException:temp.close();raise
    def header(self,samples):
        count=len(samples);ticks=sum(s[2] for s in samples);ms=ticks*1000//self.scale
        matrix=struct.pack('>9I',0x10000,0,0,0,0x10000,0,0,0,0x40000000)
        mvhd=atom(b'mvhd',b'\0'*12+struct.pack('>II',1000,ms)+struct.pack('>IHH',0x10000,0x100,0)+b'\0'*8+matrix+b'\0'*24+struct.pack('>I',2))
        tkhd=atom(b'tkhd',b'\0\0\0\7'+b'\0'*8+struct.pack('>III',1,0,ms)+b'\0'*8+struct.pack('>4H',0,0,0x100,0)+matrix+b'\0'*8)
        mdhd=atom(b'mdhd',b'\0'*12+struct.pack('>IIHH',self.scale,ticks,0x55c4,0))
        hdlr=atom(b'hdlr',b'\0'*8+b'soun'+b'\0'*12+b'Y2slay audio\0')
        smhd=atom(b'smhd',b'\0'*8);dinf=atom(b'dinf',atom(b'dref',b'\0'*4+struct.pack('>I',1)+atom(b'url ',b'\0\0\0\1')))
        runs=[]
        for _,_,delta in samples:
            if runs and runs[-1][1]==delta:runs[-1][0]+=1
            else:runs.append([1,delta])
        stts=atom(b'stts',b'\0'*4+struct.pack('>I',len(runs))+b''.join(struct.pack('>II',*run) for run in runs))
        stsc=atom(b'stsc',b'\0'*4+struct.pack('>4I',1,1,count,1))
        stsz=atom(b'stsz',b'\0'*8+struct.pack('>I',count)+b''.join(struct.pack('>I',s[1]) for s in samples))
        ftyp=atom(b'ftyp',b'isom\0\0\2\0isommp42')
        def movie(offset):
            stco=atom(b'stco',b'\0'*4+struct.pack('>II',1,offset));stbl=atom(b'stbl',self.stsd+stts+stsc+stsz+stco)
            return atom(b'moov',mvhd+atom(b'trak',tkhd+atom(b'mdia',mdhd+hdlr+atom(b'minf',smhd+dinf+stbl))))
        moov=movie(0);moov=movie(len(ftyp)+len(moov)+8)
        return ftyp+moov+struct.pack('>I4s',8+sum(s[1] for s in samples),b'mdat')
    def close(self):
        for t in self.tables:t.close()
        if self.file is not None:self.file.close()


def legacy_stream(path,start,decoder,duration):
    args=decoder+['-nostdin','-v','error','-max_alloc','33554432','-protocol_whitelist','file,pipe','-threads','1','-ss',str(start),'-ignore_chapters','1','-i',str(path)]
    if duration is not None:args += ['-t',str(duration)]
    args += ['-map','0:a:0','-vn','-sn','-dn','-ac','2','-ar','32000','-c:a','pcm_s16le','-f','s16le','pipe:1']
    count=0
    with subprocess.Popen(args,stdout=subprocess.PIPE) as child:
        try:
            for raw in iter(lambda:child.stdout.read(65536),b''):
                sys.stdout.buffer.write(raw);count+=len(raw)
            code=child.wait(timeout=3)
        except BaseException:
            if child.poll() is None:child.kill()
            child.wait();raise
    if code or count==0:raise MP4Error('Legacy M4B layout failed to produce audio under the memory bound')
    sys.stdout.buffer.flush()


def stream(path,start,decoder,duration=None):
    try:reader=Reader(path)
    except UnsupportedMP4:
        legacy_stream(path,start,decoder,duration);return
    try:
        current=max(0,min(reader.duration_ticks,int(round(start*reader.scale))))
        limit=reader.duration_ticks if duration is None else min(reader.duration_ticks,current+int(round(duration*reader.scale)))
        while current<limit:
            window,skip,seconds,end=reader.window(current,limit)
            args=decoder+['-nostdin','-v','error','-max_alloc','33554432','-protocol_whitelist','file,pipe','-threads','1','-i','pipe:0','-ss','%.9f'%skip,'-t','%.9f'%seconds,'-map','0:a:0','-vn','-sn','-dn','-ac','2','-ar','32000','-c:a','pcm_s16le','-f','s16le','pipe:1']
            count=0
            try:
                with subprocess.Popen(args,stdin=window,stdout=subprocess.PIPE) as child:
                    try:
                        while True:
                            raw=child.stdout.read(65536)
                            if not raw:break
                            sys.stdout.buffer.write(raw);count+=len(raw)
                        code=child.wait(timeout=3)
                    except BaseException:
                        if child.poll() is None:child.kill()
                        child.wait();raise
                if code or count==0:raise MP4Error('M4B window decoder failed or returned no audio')
            finally:window.close()
            if end<=current:raise MP4Error('Audio window did not advance')
            current=end
        sys.stdout.buffer.flush()
    finally:reader.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--start',type=float,default=0);p.add_argument('--duration',type=float);p.add_argument('--decoder',default='/usr/share/y2slay/media/ffmpeg');p.add_argument('--qemu');p.add_argument('--sysroot');p.add_argument('--inspect',action='store_true');p.add_argument('--window-output');p.add_argument('--metrics');p.add_argument('path');a=p.parse_args()
    if not 0<=a.start<=864000:p.error('invalid start position')
    if a.duration is not None and not 0<a.duration<=864000:p.error('invalid duration')
    if a.inspect or a.window_output:
        import json,shutil
        r=Reader(a.path)
        try:
            index=r.sample_at(r.media_start+int(a.start*r.scale));result={'codec':r.codec,'samples':r.count,'duration':r.duration_ticks/r.scale,'packet':r.packet(index),'max_window_bytes':WINDOW_BYTES,'python_pointer_bits':struct.calcsize('P')*8}
            if a.window_output:
                window,skip,duration,end=r.window(int(a.start*r.scale),int((a.start+a.duration)*r.scale) if a.duration else None)
                try:
                    with open(a.window_output,'wb') as out:shutil.copyfileobj(window,out,65536)
                finally:window.close()
                result.update(skip=skip,window_seconds=duration,window_end=end/r.scale)
            print(json.dumps(result))
        finally:r.close()
        return
    decoder=[a.decoder]
    if a.qemu:
        if not a.sysroot:p.error('--qemu requires --sysroot')
        decoder=[a.qemu,'-cpu','XBurstR2','-L',a.sysroot,a.decoder]
    try:
        stream(a.path,a.start,decoder,a.duration)
        if a.metrics:
            import json,resource
            Path(a.metrics).write_text(json.dumps({'reader_peak_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'decoder_peak_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'max_window_bytes':WINDOW_BYTES,'input_bytes':os.stat(a.path).st_size})+'\n')
    except BrokenPipeError:
        try:sys.stdout.close()
        except BrokenPipeError:pass
    except (OSError,ValueError) as e:print('M4B_STREAM_ERROR '+str(e),file=sys.stderr);raise SystemExit(1)

if __name__=='__main__':main()
