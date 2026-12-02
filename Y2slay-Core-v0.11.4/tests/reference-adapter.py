#!/usr/bin/env python3
"""Test-only emulator peer. Serializes an incrementing counter, not a real ROM."""
import os, sys, time, hashlib, json
from pathlib import Path
# Standalone executable fixture; never installed into rootfs.
rom, directory, sid=sys.argv[1:]; ipc=Path(directory)
mode=Path(rom).read_text().strip()
count=0;paused=True;seq=0;event=0;last=time.monotonic();loaded=False;did_wake=False;did_standby=False

def put(path,obj):
    t=path.with_suffix('.tmp');t.write_text(json.dumps(obj));os.replace(t,path)
def notify(op):
    global event
    event+=1;put(ipc/'event.json',dict(session=sid,id=event,op=op))
while time.monotonic()-last<8:
    if not paused: count+=1
    try: req=json.loads((ipc/'request.json').read_text())
    except (FileNotFoundError,ValueError): req={}
    if req.get('session')==sid and req.get('id',0)>seq:
        seq=req['id'];last=time.monotonic();op=req['op'];ack=dict(session=sid,id=seq,op=op,protocol=1,ok=True)
        if op=='pause': paused=True
        elif op=='run': paused=False
        elif op=='load':
            count=int((ipc/'restore.bin').read_text());loaded=True
            (Path(rom).parent/'loaded-counter.txt').write_text(str(count))
            if mode=='reject-load': ack['ok']=False
        elif op=='save':
            if mode=='save-crash': sys.exit(2)
            data=str(count).encode('ascii');(ipc/'state.tmp').write_bytes(data)
            ack.update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),ram_flushed=True,format='counter-v1')
            if mode=='bad-digest': ack['sha256']='wrong'
            if mode=='no-flush': ack['ram_flushed']=False
            if mode=='stale': ack['id']=seq-1
        if mode=='no-hello' and op=='hello': continue
        put(ipc/'ack.json',ack)
        if op in ('quit','abort'): sys.exit(0)
        if op=='run':
            if loaded or mode=='exit': notify('exit')
            elif mode in ('standby','wake') and not did_standby: notify('standby');did_standby=True
            else: notify('save-exit')
        if op=='pause' and mode=='wake' and not did_wake:
            did_wake=True;notify('wake')
    time.sleep(.01)
sys.exit(3)
