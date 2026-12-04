"""Bounded ZIP/tar.gz access, without extractall or archive-created links."""
import stat,tarfile,zipfile
from pathlib import PurePosixPath
from types import SimpleNamespace
class BoundedTarInfo(tarfile.TarInfo):
 def _proc_pax(self,tarfile):
  if self.size>65536:raise ValueError('Oversized tar metadata')
  return super()._proc_pax(tarfile)
 def _proc_gnulong(self,tarfile):
  if self.size>4096:raise ValueError('Oversized tar name')
  return super()._proc_gnulong(tarfile)
class PetArchive:
 def __init__(self,path):
  self.tar=None;self.zip=None
  if not str(path).lower().endswith(('.tar.gz','.tgz')):self.zip=zipfile.ZipFile(path);return
  self.tar=tarfile.open(path,'r:gz',tarinfo=BoundedTarInfo);self.items={};total=0
  try:
   for member in self.tar:
    name=member.name;p=PurePosixPath(name)
    if len(self.items)>=32048 or len(name)>1024:raise ValueError('Excessive tar entries')
    if p.is_absolute() or '..' in p.parts or '\\' in name or any(ord(c)<32 for c in name):raise ValueError('Unsafe tar path')
    if not (member.isfile() or member.isdir()) or member.sparse is not None:raise ValueError('Special/linked/sparse tar entry')
    key=p.as_posix()
    if key in self.items:raise ValueError('Duplicate tar path')
    total+=member.size
    if member.size<0 or total>576*1024*1024:raise ValueError('Excessive expanded archive')
    self.items[key]=member
   tail=0
   while True:
    block=self.tar.fileobj.read(65536)
    if not block:break
    tail+=len(block)
    if tail>1024*1024:raise ValueError('Excess tar trailer')
  except BaseException:self.tar.close();raise
 def __enter__(self):return self
 def __exit__(self,*args):(self.tar or self.zip).close()
 def namelist(self):return list(self.items) if self.tar else self.zip.namelist()
 def getinfo(self,name):
  if self.zip:return self.zip.getinfo(name)
  m=self.items[name];return SimpleNamespace(filename=name,file_size=m.size,external_attr=((stat.S_IFDIR if m.isdir() else stat.S_IFREG)|0o644)<<16,flag_bits=0,is_dir=lambda:m.isdir())
 def infolist(self):return [self.getinfo(n) for n in self.namelist()]
 def open(self,name):
  if self.zip:return self.zip.open(name)
  m=self.items[name]
  if not m.isfile():raise ValueError('Nonregular member')
  return self.tar.extractfile(m)
 def read(self,item):
  if self.zip:return self.zip.read(item)
  with self.open(item if isinstance(item,str) else item.filename) as f:return f.read()
