"""Fixed on-demand USB tests. No shell commands or caller-selected paths."""
import base64,fcntl,json,os,struct,subprocess,tempfile,time,sys,math,signal
from pathlib import Path
from battery_sample import sample


def media(root):
    try:
        state=root/'music-session.txt'
        if state.stat().st_size>8192:raise ValueError('Oversized music session')
        lines=state.read_text().splitlines();rel=lines[1]
        p=(root/rel).resolve();p.relative_to(root.resolve())
        if not p.is_file() or p.suffix.lower()!='.m4b':return {'tested':False,'reason':'Select the failing M4B first'}
        try:start=float(lines[2]);start=max(0,start-.25) if math.isfinite(start) and 0<=start<=864000 else 0
        except (ValueError,IndexError):start=0
        with tempfile.TemporaryFile() as errors,tempfile.TemporaryFile() as pcm:
            command=[sys.executable,'/usr/share/y2slay/m4b_decode.py','--start',str(start),'--duration','0.5','--',str(p)]
            child=subprocess.Popen(command,stdout=pcm,stderr=errors,start_new_session=True)
            try:code=child.wait(timeout=12)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL);child.wait();raise
            errors.seek(0,2);errors.seek(max(0,errors.tell()-4096));message=errors.read().decode(errors='replace');pcm.seek(0,2);n=pcm.tell()
        return {'tested':True,'decoder_exit':code,'decoded_pcm_bytes':n,'decoded_audio':code==0 and n>0 and n%4==0,'seek_seconds':start,'stderr':message,'audio_backend':'Bounded-window decoder check; does not prove speaker output'}

    except (OSError,ValueError,IndexError,subprocess.TimeoutExpired) as e:return {'tested':False,'reason':str(e)}


def display(root,power=Path('/run/y2slay/power'),backlight=Path('/sys/class/backlight/backlight/brightness')):
    request=power/'request';token=str(2000000000+os.getpid()%1000000)
    if request.exists() or (power/'saved').exists() or (power/'button-locked').exists():return {'tested':False,'reason':'Display already has a lease'}
    before=backlight.read_text().strip();locked=False;restored=False
    if not before.isdigit() or int(before)<=0:return {'tested':False,'reason':'Display already off or brightness unavailable'}
    try:
        stamp=int(float(Path('/proc/uptime').read_text().split()[0]));request.write_text('lock %s %d\n'%(token,stamp))
        end=time.monotonic()+2
        while time.monotonic()<end:
            state=(power/'state').read_text().split()
            if state[:2]==['locked',token]:locked=backlight.read_text().strip()=='0';break
            time.sleep(.1)
    finally:
        try:
            if request.read_text().split()[1]==token:request.unlink()
        except (OSError,IndexError):pass
    end=time.monotonic()+3
    while time.monotonic()<end:
        if backlight.read_text().strip()==before:restored=True;break
        time.sleep(.1)
    return {'tested':True,'blank_readback':locked,'restored_readback':restored,'brightness_before':before,'kernel_suspend_tested':False}


def screenshot():
    fd=os.open('/dev/fb0',os.O_RDONLY|os.O_CLOEXEC)
    try:
        v=bytearray(160);fcntl.ioctl(fd,0x4600,v,True);values=struct.unpack('40I',v)
        w,h,vw,vh,xoff,yoff,bpp=values[:7]
        if bpp!=16 or not 0<w<=640 or not 0<h<=480 or vw>1024 or vh>1440:raise ValueError('Unsupported framebuffer')
        if values[8:11]!=(11,5,0) or values[11:14]!=(5,6,0) or values[14:17]!=(0,5,0):raise ValueError('Framebuffer is not RGB565')
        # Linux fb_fix_screeninfo: native unsigned long gives the target ABI.
        import ctypes as C
        class Fixed(C.Structure):
            _fields_=[('id',C.c_char*16),('smem',C.c_ulong),('length',C.c_uint32),('type',C.c_uint32),('aux',C.c_uint32),('visual',C.c_uint32),('xpan',C.c_uint16),('ypan',C.c_uint16),('ywrap',C.c_uint16),('stride',C.c_uint32)]
        f=bytearray(80);fcntl.ioctl(fd,0x4602,f,True);stride=Fixed.from_buffer_copy(f).stride
        if not w*2<=stride<=4096 or xoff+w>vw or yoff+h>vh:raise ValueError('Invalid framebuffer geometry')
        raw=os.pread(fd,stride*(yoff+h),0);scale=max(1,(w+159)//160);ow=(w+scale-1)//scale;oh=(h+scale-1)//scale
        rgb=bytearray()
        for y in range(0,h,scale):
            for x in range(0,w,scale):
                pixel=struct.unpack_from('<H',raw,(y+yoff)*stride+(x+xoff)*2)[0]
                rgb.extend((((pixel>>11)&31)*255//31,((pixel>>5)&63)*255//63,(pixel&31)*255//31))
        ppm=('P6\n%d %d\n255\n'%(ow,oh)).encode()+rgb
        return {'width':ow,'height':oh,'ppm_base64':base64.b64encode(ppm).decode(),'source':'actual framebuffer readback'}
    finally:os.close(fd)


def run(root,action):
    try:
        if action=='media-test':return media(root)
        if action=='display-test':return display(root)
        if action=='screenshot':return screenshot()
        if action=='self-test':
            files=['/usr/share/y2slay/media/ffmpeg','/usr/share/y2slay/power-input','/usr/share/y2slay/emulators/pilot/regba/regba.elf','/usr/share/y2slay/emulators/pilot/gambatte/gambatte-dms']
            return {'executables':{p:os.access(p,os.X_OK) for p in files},'battery':sample(),'power_button_reader':Path('/run/y2slay/power/input.log').read_text()[-2048:] if Path('/run/y2slay/power/input.log').is_file() else 'not running','hardware_qualification':False}
        raise ValueError('Unsupported test')
    except (OSError,ValueError,struct.error) as e:return {'tested':False,'error':str(e)}
