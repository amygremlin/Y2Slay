import importlib.util,os,shutil,struct,subprocess,tempfile,unittest
from pathlib import Path
from test_core import BASE
spec=importlib.util.spec_from_file_location('windowed_m4b',BASE/'overlay/usr/share/y2slay/m4b_decode.py');decoder=importlib.util.module_from_spec(spec);spec.loader.exec_module(decoder)

@unittest.skipUnless(shutil.which('ffmpeg'),'Real audio fixture generator required')
class WindowedM4BTests(unittest.TestCase):
 def test_real_codecs_seek_and_cross_window_boundary(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   for codec in ('aac','alac'):
    path=root/(codec+'.m4b');subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','lavfi','-i','sine=frequency=440:duration=21','-c:a',codec,'-f','mp4',str(path)],check=True)
    reader=decoder.Reader(path)
    try:
     self.assertEqual(reader.codec,'mp4a' if codec=='aac' else 'alac');self.assertAlmostEqual(reader.duration_ticks/reader.scale,21,places=2)
     one,skip,duration,end=reader.window(0);self.assertLessEqual(one.seek(0,2),decoder.WINDOW_BYTES+1024*1024);one.close();self.assertGreater(end,0)
    finally:reader.close()
    # A 21-second output must span the bounded 20-second remux boundary.
    for start,expected in [(0,21*32000*4),(.5,int(20.5*32000*4))]:
     r=subprocess.run(['python3',str(BASE/'overlay/usr/share/y2slay/m4b_decode.py'),'--decoder',shutil.which('ffmpeg'),'--start',str(start),str(path)],capture_output=True,timeout=20)
     self.assertEqual(r.returncode,0,r.stderr);self.assertLess(abs(len(r.stdout)-expected),2048);self.assertTrue(any(r.stdout));self.assertEqual(len(r.stdout)%4,0)
     # Check there is no silent decoder restart at the 20s boundary.
     if start==0:
      samples=struct.unpack('<'+'h'*(len(r.stdout)//2),r.stdout)
      seam=samples[20*32000*2-128:20*32000*2+128];self.assertGreater(max(seam)-min(seam),100)
 def test_truncated_movie_is_rejected_without_loading_payload(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'broken.m4b';path.write_bytes(struct.pack('>I4s',2**31,b'mdat'))
   with self.assertRaises(decoder.MP4Error):decoder.Reader(path)

class TableTests(unittest.TestCase):
 def test_paged_sizes_and_64bit_offsets_have_bounded_prefix_cache(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'sizes';path.write_bytes(b''.join(struct.pack('>I',i) for i in range(20000)))
   t=decoder.Table(path,0,20000,4)
   try:
    self.assertEqual(t.sum_to(19000),18999*19000//2);self.assertEqual(t.sum_to(33),32*33//2)
    for i in range(10000):t.sum_to(i)
    self.assertLessEqual(len(t.prefix),8192)
   finally:t.close()
   path.write_bytes(struct.pack('>QQ',2**32+33,2**40+7));t=decoder.Table(path,0,2,8)
   try:self.assertEqual(t.get(1),2**40+7)
   finally:t.close()
