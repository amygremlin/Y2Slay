#!/usr/bin/env python3
"""Cloud-side USB relay endpoint; only fixed Developer Link actions, same-user socket."""
import argparse,json,os,secrets,socket,sys,tempfile,select
from pathlib import Path
ACTIONS=('snapshot','system','usb','power','logs','self-test','media-test','display-test','screenshot')
LIMIT=512*1024
DEFAULT=Path('/tmp')/('y2slay-console-'+str(os.getuid())+'.sock')
def serve(path):
    if path.exists():raise RuntimeError('Relay socket already exists; inspect before removing')
    old=os.umask(0o077);server=socket.socket(socket.AF_UNIX)
    try:
        server.bind(str(path));os.chmod(path,0o600);server.listen(1)
        print('USB_RELAY_READY',file=sys.stderr,flush=True)
        with sys.stdin.buffer as replies:
            while True:
                ready,_,_=select.select([server,replies],[],[],1)
                if replies in ready:
                    if not replies.readline(LIMIT+1):return
                    raise ValueError('Unsolicited USB host message')
                if server not in ready:continue
                conn,_=server.accept()
                with conn:
                    conn.settimeout(90);line=conn.makefile('rb').readline(2049)
                    try:
                        q=json.loads(line)
                        if set(q)!=set(('action','id')) or q['action'] not in ACTIONS or not isinstance(q['id'],str) or len(q['id'])!=32:raise ValueError('Invalid relay request')
                        print(json.dumps(q),flush=True)
                        raw=replies.readline(LIMIT+1)
                        if not raw:raise EOFError('USB host disconnected')
                        if len(raw)>LIMIT:raise ValueError('Invalid host reply')
                        r=json.loads(raw)
                        if r.get('id')!=q['id']:raise ValueError('Host identity mismatch')
                        conn.sendall(raw)
                    except (ValueError,OSError) as e:conn.sendall((json.dumps({'error':str(e)})+'\n').encode())
    finally:
        server.close();path.unlink(missing_ok=True);os.umask(old)
def request(path,action):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(90);s.connect(str(path));s.sendall((json.dumps({'action':action,'id':secrets.token_hex(16)})+'\n').encode())
        raw=s.makefile('rb').readline(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('Oversized reply')
    return json.loads(raw)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('serve-stdio',)+ACTIONS);p.add_argument('--socket',type=Path,default=DEFAULT);p.add_argument('--output',type=Path);a=p.parse_args()
    if a.action=='serve-stdio':serve(a.socket);return
    r=request(a.socket,a.action)
    if a.output:
        with a.output.open('x') as f:json.dump(r,f,indent=2);f.write('\n')
    else:print(json.dumps(r,indent=2))
if __name__=='__main__':main()
