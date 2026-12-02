"""Real cumulative pet package via native adapter; SDL rect calls mocked on host."""
import ctypes as C, importlib.util, json, tempfile, unittest
from pathlib import Path
from unittest import mock
from test_m11_integration import m, FakeClock, PACKAGE, P
spec=importlib.util.spec_from_file_location('front',P/'pet-frontend.py');front=importlib.util.module_from_spec(spec);spec.loader.exec_module(front)
RC=bool(PACKAGE and (Path(PACKAGE)/'pet/daynight.lua').is_file())
class NativeClipTests(unittest.TestCase):
    def test_signed_viewport(self):
        self.assertEqual(front.clip_image(-759,30,1072,134),(759,0,313,134,0,30))
        self.assertEqual(front.clip_image(8,30,1072,134),(0,0,312,134,8,30))
        self.assertEqual(front.clip_image(-448,-160,768,512),(448,160,320,240,0,0))
        self.assertIsNone(front.clip_image(-400,0,100,100))
        self.assertIsNone(front.clip_image(320,0,100,100))
        r=front.Renderer.__new__(front.Renderer);r.canvas=C.pointer(front.Surface(w=320,h=240));src=C.pointer(front.Surface(w=1072,h=134));r.sdl=mock.Mock();r.sdl.SDL_UpperBlit.return_value=0
        r.blit(src,-759,30);args=r.sdl.SDL_UpperBlit.call_args.args
        a=C.cast(args[1],C.POINTER(front.Rect)).contents;b=C.cast(args[3],C.POINTER(front.Rect)).contents
        self.assertEqual((a.x,a.y,a.w,a.h,b.x,b.y),(759,0,313,134,0,30))
    def test_foreground_only_cadence(self):
        self.assertEqual(front.frame_period({'fast_redraw':True}),.05)
        self.assertEqual(front.frame_period({'fast_redraw':False}),.075)
        self.assertEqual(front.frame_period({'fast_redraw':True},True),.075)
        self.assertEqual(front.frame_period(None),.075)
    def test_select_event_mapping(self):
        r=front.Renderer.__new__(front.Renderer);r.sdl=mock.Mock()
        def event(b):
            b[0]=b"\x02";C.c_int.from_buffer(b,8).value=27;return 1
        r.sdl.SDL_PollEvent.side_effect=[1,0]
        # PollEvent normally writes the raw SDL keyboard event before returning.
        calls=iter([True,False]);r.sdl.SDL_PollEvent.side_effect=lambda b:event(b) if next(calls) else 0
        self.assertEqual(r.keys(),['select'])
@unittest.skipUnless(RC,'RC1.5 package required')
class RC15Tests(unittest.TestCase):
    def fixture(self,root,region,index,utc,offset=0):
        package=Path(PACKAGE).resolve();(root/'PokemonPet').symlink_to(package);(root/'PetData').mkdir();run=root/'run';run.mkdir();save=root/'PetData/journey.save'
        l=m.Lua(package);blob=l.eval('''local J=require('pet.journey');local S=require('pet.store');local utc,region,index,offset='''+','.join(map(m.literal,[utc,region,index,offset]))+''';local t=utc-600;local s=assert(J.action(J.new(42,t),'start_journey','start',{region_id=region},t,true));for i=1,3 do s=assert(J.action(s,'warm_egg','warm'..i,{},t+(i-1)*60,true)) end;s=J.tick(s,utc,true);s.team[1].species_id=447;s.team[1].care.sleeping=false;for i=1,index-1 do s.campaign.unlocks[region..'_'..i]=true end;s=assert(J.set_timezone(s,offset));s=assert(J.action(s,'expedition_start','trip',{route_id=region..'_'..index,ball='pokeball'},utc,true));return S.pack(s)''');save.write_bytes(blob);return m.Owner(root,run,FakeClock(utc)),save
    def test_six_biomes_scroll_and_no_save_mutation(self):
        fixtures=[('sinnoh',1,'meadow'),('sinnoh',2,'woodland'),('switzerland',1,'village'),('johto',3,'garden'),('switzerland',3,'highland'),('alola',1,'coast')]
        for region,index,biome in fixtures:
            with self.subTest(biome=biome), tempfile.TemporaryDirectory() as d:
                o,save=self.fixture(Path(d),region,index,1796126400);token=o.handle('ui_open',{})['token'];before=save.read_bytes()
                def frame(t,key=''):
                    return json.loads(o.lua.call('pet_dispatch','ui_frame',{'key':key,'operation_id':'test'},o.clock.utc,True,t))
                for i in range(3):frame(i+1,'r')
                a,b=frame(31.99),frame(32.0)
                for v in (a,b):
                    self.assertTrue(v['fast_redraw']);cmd=next(c for c in v['commands'] if c[0]=='I' and c[1]=='expedition_'+biome);self.assertEqual(cmd[3],30);self.assertIn(['R',0,30,8,134,'e7eff9'],v['commands']);self.assertIn(['R',312,30,8,134,'e7eff9'],v['commands']);self.assertTrue(any(c[0]=='S' and c[-1]==32 for c in v['commands']))
                self.assertEqual(next(c[2] for c in a['commands'] if c[:2]==['I','expedition_'+biome]),-759);self.assertEqual(next(c[2] for c in b['commands'] if c[:2]==['I','expedition_'+biome]),8)
                self.assertEqual(save.read_bytes(),before);self.assertFalse(frame(33,'r')['fast_redraw']);o.handle('ui_close',{'token':token})
    def test_lighting_and_clock_confirmation(self):
        with tempfile.TemporaryDirectory() as d:
            o,save=self.fixture(Path(d),'sinnoh',1,1796126400,360);token=o.handle('ui_open',{})['token']
            def frame(k):return o.handle('ui_frame',{'token':token,'key':k,'operation_id':'test-'+k})
            for _ in range(3):r=frame('r')
            self.assertEqual(o.handle('snapshot',{})['local_time']['phase'],'night');self.assertTrue(any(c[:2]==['I','expedition_meadow_night'] for c in r['commands']))
            o.clock.step(1,wall=-60);o.advance();self.assertFalse(frame('y')['clock_valid']);self.assertFalse(frame('a')['clock_valid']);self.assertFalse(frame('b')['clock_valid']);self.assertFalse(frame('y')['clock_valid']);self.assertFalse(frame('a')['clock_valid']);self.assertTrue(frame('y')['clock_valid']);self.assertFalse(frame('')['fast_redraw']);self.assertEqual(o.handle('snapshot',{})['expedition_result']['reason'],'clock_reset')
            o.handle('ui_close',{'token':token})
