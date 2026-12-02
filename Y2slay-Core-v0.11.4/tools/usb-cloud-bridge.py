#!/usr/bin/env python3
"""Run on the USB-connected Mac. SSH reaches the Codex Cloud, never the console."""
import argparse,importlib.util,json,re,subprocess,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location('y2dev',Path(__file__).with_name('y2dev.py'));dev=importlib.util.module_from_spec(spec);spec.loader.exec_module(dev)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--environment',required=True);p.add_argument('--user',required=True);p.add_argument('--transport',type=Path,default=Path(__file__).with_name('y2mtp'));a=p.parse_args()
    if not re.fullmatch('[A-Za-z0-9_]+',a.environment) or not re.fullmatch('[a-z_][a-z0-9_-]*',a.user):p.error('Invalid Cloud SSH identity')
    command=['ssh','-T','-o','ProxyCommand=codex tcp-tunnel --environment-id %n',a.user+'@'+a.environment,'python3 /workspace/Y2Slay/Y2slay-Core-v0.11.4/tools/console-link.py serve-stdio']
    with subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as link:
        try:
            for line in link.stdout:
                q={}
                try:
                    if len(line)>2048:raise ValueError('Oversized Cloud request')
                    q=json.loads(line)
                    if set(q)!=set(('action','id')) or q['action'] not in dev.ACTIONS or not re.fullmatch('[0-9a-f]{32}',q['id']):raise ValueError('Unsupported request')
                    print('Console request:',q['action'],file=sys.stderr,flush=True)
                    result=dev.request(a.transport.resolve(),q['action'])
                    reply={'id':q['id'],'result':result}
                except Exception as e:
                    reply={'id':q.get('id') if isinstance(locals().get('q'),dict) else None,'error':str(e)}
                link.stdin.write(json.dumps(reply)+'\n');link.stdin.flush()
        except KeyboardInterrupt:pass
        finally:link.terminate()
if __name__=='__main__':main()
