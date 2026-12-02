import unittest, struct, subprocess, tempfile
from pathlib import Path
B=Path(__file__).resolve().parents[1]
class CartridgeTests(unittest.TestCase):
 def test_native_frame_pack(self):
  art=B/'emulators/art'
  for sys in ('GB','GBC','GBA'):
   fs=sorted(art.glob(sys+'-launch-*.bmp'))
   self.assertEqual([p.name for p in fs],[f'{sys}-launch-{i:02d}.bmp' for i in range(20)])
   self.assertLess(sum(p.stat().st_size for p in fs),1600000)
   for p in fs:
    raw=p.read_bytes(); self.assertEqual(raw[:2],b'BM'); self.assertEqual(struct.unpack_from('<iiHHI',raw,18),(320,240,1,8,0)); offset=struct.unpack_from('<I',raw,10)[0]
    self.assertEqual(len(raw)-offset,320*240)
    if p==fs[-1]:
     # Last frame is an actual black iris close, not a missing frame.
     for v in set(raw[offset:]): self.assertEqual(raw[54+v*4:57+v*4],b'\0\0\0')
   self.assertNotEqual(fs[0].read_bytes(),fs[7].read_bytes())
   self.assertTrue((B/f'assets/cartridge-originals/{sys}-console.jpg').exists())
   self.assertTrue((B/f'assets/cartridge-originals/{sys}-cartridge.jpg').exists())
 def test_frontends_use_same_header(self):
  ref=(B/'emulators/shared/y2slay-visual.h').read_bytes()
  for p in ['emulators/gambatte-dms-master/gambatte_sdl/src/y2slay-visual.h','emulators/regba-master/source/opendingux/y2slay-visual.h']:
   self.assertEqual(ref,(B/p).read_bytes())
 def test_native_sequence_audio_and_missing_art(self):
  # SDL API stub models calls and timings; does not emulate a real device/driver.
  stub=r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
typedef uint8_t Uint8; typedef uint32_t Uint32; typedef int32_t Sint32; typedef int16_t Sint16;
typedef struct {int unused;} SDL_PixelFormat;
typedef struct {int w,h; SDL_PixelFormat *format;} SDL_Surface;
typedef struct {Sint16 x,y; unsigned short w,h;} SDL_Rect;
typedef struct {int freq; unsigned short format; Uint8 channels; unsigned short samples; void (*callback)(void*,Uint8*,int); void *userdata;} SDL_AudioSpec;
#define SDL_SRCCOLORKEY 1
#define SDL_SWSURFACE 0
#define SDL_AUDIO_STOPPED 0
#define AUDIO_S16SYS 0x8010
static SDL_Surface fake={320,240,0}; static SDL_AudioSpec audio_spec;
static int loads,flips,opens,closes,plays,fail_audio,missing,active; static Uint32 ticks;
static SDL_Surface *SDL_LoadBMP(const char *p){int i;assert(sscanf(strstr(p,"-launch-")+8,"%d",&i)==1);assert(i==loads);loads++;ticks+=5;return i==missing?0:&fake;}
static int SDL_SetColorKey(SDL_Surface*s,int f,Uint32 c){return 0;}
static Uint32 SDL_MapRGB(SDL_PixelFormat*f,int r,int g,int b){return 0;}
static SDL_Surface*SDL_ConvertSurface(SDL_Surface*s,SDL_PixelFormat*f,int x){return s;}
static void SDL_FreeSurface(SDL_Surface*s){}
static int SDL_SoftStretch(SDL_Surface*s,SDL_Rect*a,SDL_Surface*t,SDL_Rect*b){return 0;}
static int SDL_BlitSurface(SDL_Surface*s,SDL_Rect*a,SDL_Surface*t,SDL_Rect*b){return 0;}
static int SDL_Flip(SDL_Surface*s){flips++;ticks+=3;return 0;}
static Uint32 SDL_GetTicks(void){return ticks;}
static void SDL_Delay(Uint32 t){ticks+=t;}
static int SDL_GetAudioStatus(void){return active;}
static int SDL_OpenAudio(SDL_AudioSpec*s,SDL_AudioSpec*o){opens++; audio_spec=*s; return fail_audio?-1:0;}
static void SDL_CloseAudio(void){closes++;}
static void SDL_PauseAudio(int pause){Uint8 buf[2200]; int i,nonzero=0; plays++;audio_spec.callback(audio_spec.userdata,buf,sizeof buf);for(i=0;i<2100;i++)nonzero|=buf[i];assert(nonzero);for(i=2100;i<2200;i++)assert(!buf[i]);}
'''
  code=r'''
#include "y2slay-pilot.h"
#include "y2slay-visual.h"
static void reset(void){loads=flips=opens=closes=plays=fail_audio=active=0;missing=-1;ticks=0;}
int main(void){setenv("Y2SLAY_ART","/fixture",1);setenv("Y2SLAY_CONSOLE","GBA",1);unsetenv("Y2SLAY_MUTE_ANIMATION");unsetenv("Y2SLAY_SKIP_ANIMATION");
reset(); y2_launch_animation(&fake);assert(loads==20&&flips==20&&ticks==800&&opens==1&&closes==1&&plays==1);
reset(); fail_audio=1;y2_launch_animation(&fake);assert(flips==20&&closes==0&&plays==0);
reset(); missing=3;y2_launch_animation(&fake);assert(flips==3&&closes==1&&plays==0);
reset(); active=1;y2_launch_animation(&fake);assert(flips==20&&opens==0);
reset(); setenv("Y2SLAY_MUTE_ANIMATION","1",1);y2_launch_animation(&fake);assert(flips==20&&opens==0);
reset(); setenv("Y2SLAY_SKIP_ANIMATION","1",1);y2_launch_animation(&fake);assert(loads==0&&opens==0&&ticks==0);
return 0;}
'''
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);(p/'SDL.h').write_text(stub);(p/'test.c').write_text(code)
   for tool,lang in [('cc','c'),('c++','c++')]:
    subprocess.run([tool,'-x',lang,'-I',tmp,'-I',str(B/'emulators/shared'),str(p/'test.c'),'-lz','-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
