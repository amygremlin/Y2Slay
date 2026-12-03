#!/usr/bin/env python3
"""Verify real RSA signatures with the native MIPS/LibreSSL helper."""
import argparse,os,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('verifier',type=Path);p.add_argument('--qemu',default='qemu-mipsel');a=p.parse_args()
with tempfile.TemporaryDirectory() as td:
 d=Path(td);key=d/'ephemeral-private.pem';pub=d/'public.pem';manifest=d/'manifest';sig=d/'signature'
 def host(*args):subprocess.run(list(map(str,args)),check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 host('openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:3072','-out',key);key.chmod(0o600);host('openssl','pkey','-in',key,'-pubout','-out',pub)
 manifest.write_bytes(b'{"target":"RG280V","version":"1.0.1","test":true}\n');host('openssl','dgst','-sha256','-sign',key,'-out',sig,manifest)
 def verify():return subprocess.run([a.qemu,'-cpu','XBurstR2','-L',str(a.root),str(a.verifier),str(pub),str(manifest),str(sig)],capture_output=True,timeout=15).returncode
 assert verify()==0,'Native valid signature rejected'
 original=manifest.read_bytes();manifest.write_bytes(original.replace(b'1.0.1',b'1.0.2'));assert verify()!=0,'Native tamper accepted';manifest.write_bytes(original)
 raw=sig.read_bytes();sig.write_bytes(raw[:-1]);assert verify()!=0,'Native truncated signature accepted';sig.write_bytes(bytes([raw[0]^1])+raw[1:]);assert verify()!=0,'Native signature corruption accepted'
 print('NATIVE UPDATE SIGNATURE PASS: valid, modified manifest, truncated/corrupted signature; ephemeral test key only')
