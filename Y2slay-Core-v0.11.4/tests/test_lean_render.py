"""Baked UI geometry is identical to source and used by real launcher."""
import hashlib
import subprocess
import sys
import unittest
from test_library import LibraryTests, BASE, HARNESS

class LeanRenderTests(unittest.TestCase):
    def test_baked_geometry_matches_original(self):
        subprocess.run([sys.executable,str(BASE/'scripts/bake-launcher-atlas.py'),'--check'],check=True)
    def test_native_home_and_both_grid_sizes_use_baked_shapes(self):
        t=LibraryTests();t.setUp()
        try:
            p=t.d/'software.lua';s=p.read_text()
            # Raise if the original supersampling path executes at known sizes.
            s=s.replace('local function coverage(x,y,left,top,w,h,rad)','local function coverage(x,y,left,top,w,h,rad) error("unexpected runtime tile supersampling")')
            s=s.replace('if not sprites[id] then local raw={}; for yy=0,h-1','if not sprites[id] then error("unexpected runtime bracket supersampling");local raw={}; for yy=0,h-1')
            p.write_text(s)
            h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==0 and flips>=4 and seen["62x65"] and seen["48x51"] and seen["70x70"] and seen["54x54"] and seen["68x68"])')
            h=h.replace('function sd.SDL_CreateRGBSurfaceFrom(b,w,h,depth) return {w=w,h=h,depth=depth} end','local seen={}\nfunction sd.SDL_CreateRGBSurfaceFrom(b,w,h,depth) assert(#b.raw==w*h*(depth/8));seen[w.."x"..h]=true;return {w=w,h=h,depth=depth} end')
            t.lua('local scenario="unavailable";local events={{300,306},{700,32},{1100,308},{1500,0,12}}\n'+h)
        finally:t.tearDown()
    def test_hex_lookup_all_bytes_and_mixed_case(self):
        t=LibraryTests();t.setUp()
        try:
            p=t.d/'software.lua';s=p.read_text();a=s.index('polish.hexBytes={}');b=s.index('\nlocal function sprite',a)
            t.lua('local polish={}\n'+s[a:b]+'''\nfor i=0,255 do local h=string.format('%02x',i);assert(unhex(h)==string.char(i));assert(unhex(h:upper())==string.char(i));assert(unhex(h:sub(1,1):upper()..h:sub(2))==string.char(i));assert(unhex(h:sub(1,1)..h:sub(2):upper())==string.char(i)) end\nassert(unhex('0001ff')==string.char(0,1,255))''')
        finally:t.tearDown()
    def test_prior_shell_migration(self):
        session=(BASE/'overlay/usr/sbin/y2slay-session').read_text()
        for h in ('1259307be2af139baff1d9b6c27b0e36c6d1a234f6c32a2396a3fcf0511b796c','0522f5656c54ffcf063d1c0b7e77f98cc734187bd1f2695ea8363b0252c5e374'):
            self.assertIn('[ "$installed" = "'+h+'" ]',session)
