"""Fail the cloud build if the pinned package is not the expected GCW0 executable."""
import configparser,struct,sys
from pathlib import Path
root=Path(sys.argv[1]); meta=configparser.ConfigParser(interpolation=None);meta.read(root/'default.gcw0.desktop')
assert meta['Desktop Entry']['Exec'].strip()=='gambatte-dms.gcw0 %f', 'Unexpected GB launcher metadata'
p=root/'gambatte-dms.gcw0';data=p.read_bytes()
assert data[:6]==b'\x7fELF\x01\x01' and struct.unpack_from('<H',data,18)[0]==8, 'Expected MIPS32 little-endian executable'
assert p.stat().st_mode & 0o111, 'Missing executable bit'
print('Verified Gambatte-DMS GCW0 metadata and ELF architecture')
