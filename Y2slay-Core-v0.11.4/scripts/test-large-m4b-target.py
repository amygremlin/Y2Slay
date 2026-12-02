#!/usr/bin/env python3
"""Real dense long-book regression, native decoder and 32-bit reader evidence.

Generated AAC/ALAC audio packets fill the files; these are not sparse padding
fixtures. Keep only manifests/results in CI artifacts, never gigabytes of audio.
"""
import argparse,hashlib,json,math,shutil,subprocess,time
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
HELPER=BASE/'overlay/usr/share/y2slay/m4b_decode.py'

def run(args,**kwargs):
    return subprocess.run(list(map(str,args)),check=True,timeout=120,**kwargs)

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('decoder',type=Path);p.add_argument('work',type=Path);p.add_argument('--qemu',default=shutil.which('qemu-mipsel'));p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    a.root=a.root.resolve();a.decoder=a.decoder.resolve();a.work.mkdir(parents=True,exist_ok=True);a.work=a.work.resolve()
    report={'hardware_test':False,'fixtures':[],'tests':[],'format':'dense AAC/ALAC MP4, no sparse media padding'}
    try:
        fixtures=[]
        for codec in ('aac','alac'):
            seed=a.work/(codec+'-seed.m4b')
            args=['ffmpeg','-nostdin','-v','error','-y','-f','lavfi','-i','anoisesrc=color=white:seed=7341:sample_rate=44100:duration=30','-ac','2','-c:a',codec]
            if codec=='aac':args+=['-b:a','128k']
            else:args+=['-sample_fmt','s32p']
            run(args+['-f','mp4',seed])
            durations=(43000,72000) if codec=='aac' else (math.ceil(720*1024*1024*30/seed.stat().st_size),)
            for duration in durations:
                dest=a.work/('%s-%ds.m4b'%(codec,duration))
                run(['ffmpeg','-nostdin','-v','error','-y','-stream_loop','-1','-i',seed,'-t',duration,'-map','0:a:0','-c:a','copy','-f','mp4',dest])
                assert dest.stat().st_size>600*1024*1024,'Dense fixture did not exceed 600 MiB'
                info={'name':dest.name,'bytes':dest.stat().st_size,'sha256':digest(dest),'duration_seconds':duration,'codec':codec}
                report['fixtures'].append(info);fixtures.append((dest,info));print('DENSE_FIXTURE',json.dumps(info),flush=True)
        assert any(v['bytes']>1024**3 for v in report['fixtures']),'No genuine file exceeds 1 GiB'
        for path,info in fixtures:
            for start in (0,info['duration_seconds']/2,info['duration_seconds']-1):
                output=a.work/'decoded.raw';metrics=a.work/'memory.json';begin=time.monotonic()
                with output.open('wb') as out:
                    run(['python3',HELPER,'--qemu',a.qemu,'--sysroot',a.root,'--decoder',a.decoder,'--start',start,'--duration','.5','--metrics',metrics,path],stdout=out)
                raw=output.read_bytes();assert abs(len(raw)-64000)<=512 and len(raw)%4==0 and any(raw),'Invalid dense-book decoded PCM'
                memory=json.loads(metrics.read_text());assert memory['reader_peak_kib']+memory['decoder_peak_kib']<96*1024,'Reader/decoder memory is excessive'
                result={'file':path.name,'seek_seconds':start,'pcm_bytes':len(raw),'elapsed_seconds':round(time.monotonic()-begin,4),**memory}
                report['tests'].append(result);print('DENSE_NATIVE_DECODE_PASS',json.dumps(result),flush=True)
        # Independently exercise the real 32-bit target Python's table arithmetic,
        # large seeks and bounded MP4 remux, then decode that generated window.
        path,info=next((p,v) for p,v in fixtures if v['bytes']>1024**3)
        python=next((p for p in sorted((a.root/'usr/bin').glob('python3.*')) if p.is_file()),None)
        assert python is not None,'Native Python interpreter missing'
        window=a.work/'native-window.m4b';start=info['duration_seconds']-1
        command=[a.qemu,'-cpu','XBurstR2','-L',a.root,'-E','LD_LIBRARY_PATH=/usr/lib:/lib','-E','PYTHONHOME=/usr','-E','PYTHONPATH=',python,HELPER,'--start',start,'--duration','.5','--window-output',window,path]
        result=json.loads(run(command,capture_output=True,text=True).stdout)
        assert result['python_pointer_bits']==32 and result['packet'][0]>1024**3,'Native 32-bit large offset was not exercised'
        raw=run([a.qemu,'-cpu','XBurstR2','-L',a.root,a.decoder,'-nostdin','-v','error','-max_alloc','33554432','-protocol_whitelist','file,pipe','-threads','1','-i',window,'-ss','%.9f'%result['skip'],'-t','0.5','-map','0:a:0','-vn','-sn','-dn','-ac','2','-ar','32000','-c:a','pcm_s16le','-f','s16le','pipe:1'],capture_output=True).stdout
        assert abs(len(raw)-64000)<=512 and any(raw),'Native-reader output did not decode correctly'
        report['native_reader']={**result,'decoded_pcm_bytes':len(raw)};print('NATIVE_32BIT_READER_PASS',json.dumps(report['native_reader']),flush=True)
        report['status']='passed'
    except BaseException as e:
        report['status']='failed';report['error']=str(e);raise
    finally:
        a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
