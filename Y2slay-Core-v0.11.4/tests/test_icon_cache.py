import struct,tempfile,unittest
from pathlib import Path
from test_device_polish import art

class IconCacheTests(unittest.TestCase):
 def setup_files(self,root):
  (root/'icons/GBA').mkdir(parents=True);source=root/'icons/GBA/Game.png';source.write_bytes(b'\x89PNG\r\n\x1a\n'+b'\0'*8+struct.pack('>II',48,48)+b'\0'*8)
  (root/'one').mkdir();(root/'two').mkdir();return source
 def test_cached_decode_survives_new_ipc_and_invalidates_changed_source(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);source=self.setup_files(root);games=['roms/GBA/Game.gba']
   art.index(root,games,root/'one');key=(root/'one/artwork-cache.tsv').read_text().strip().split('\t')[1]
   raw=bytes([33,44,55,255])*(48*48);(root/'.art-cache/thumbs'/str(key+'.rgba')).write_bytes(raw)
   art.index(root,games,root/'two');self.assertEqual((root/'two/thumbs/game1').read_bytes(),raw)
   source.write_bytes(source.read_bytes()+b'changed');(root/'three').mkdir();art.index(root,games,root/'three')
   next_key=(root/'three/artwork-cache.tsv').read_text().strip().split('\t')[1];self.assertNotEqual(next_key,key);self.assertFalse((root/'three/thumbs/game1').exists())
 def test_reject_bad_cache_and_limit_reserved_future_writes(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);source=self.setup_files(root);cache=art.ThumbnailCache(root);cache.LIMIT=2;key=cache.key('icons/GBA/Game.png');(cache.directory/(key+'.rgba')).write_bytes(b'truncated')
   self.assertFalse(cache.restore(key,root/'one/thumbs/game1'))
   for i in range(4):
    p=root/'icons/GBA'/str(i);p.write_bytes(bytes([i]));cache.key(str(p.relative_to(root)))
    (cache.directory/(str(i)*64+'.rgba')).write_bytes(bytes(48*48*4))
   cache.finish();self.assertLessEqual(len(list(cache.directory.glob('*.rgba'))),2);self.assertEqual(len(cache.reserved),2)
 def test_linked_cache_does_not_write_outside_root(self):
  with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as outside:
   root=Path(d);self.setup_files(root);(root/'.art-cache').symlink_to(outside,target_is_directory=True)
   art.index(root,['roms/GBA/Game.gba'],root/'one');self.assertFalse(list(Path(outside).iterdir()));self.assertFalse((root/'one/artwork-cache.tsv').exists())
