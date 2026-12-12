import subprocess,tempfile,unittest
from pathlib import Path
from test_core import BASE
class LCDFilterTests(unittest.TestCase):
 def test_rgb565_pass_keeps_padding_and_clears_letterbox_and_system_profiles(self):
  stub='''#include <stdint.h>\ntypedef uint32_t Uint32;typedef struct {int BitsPerPixel;uint32_t Rmask,Gmask,Bmask;} SDL_PixelFormat;typedef struct {int w,h,pitch;void *pixels;SDL_PixelFormat *format;} SDL_Surface;\n#define SDL_MUSTLOCK(s) 0\nstatic int SDL_LockSurface(SDL_Surface*s){return 0;}static void SDL_UnlockSurface(SDL_Surface*s){}static void SDL_PumpEvents(void){}static void SDL_Delay(int n){}static Uint32 SDL_GetTicks(void){return 0;}\n'''
  source='''#include <assert.h>\n#include "y2slay-lcd.h"\nint main(void){uint16_t data[240][336];int x,y,p;for(p=0;p<4;p++){for(y=0;y<240;y++)for(x=0;x<336;x++)data[y][x]=0xffff;y2_lcd_pixels(&data[0][0],320,240,672,p);for(y=0;y<240;y++)for(x=320;x<336;x++)assert(data[y][x]==0xffff);if(p==3){assert(data[0][100]==0xffff);assert(data[101][101]!=data[101][102]);}else if(p==2)assert(data[0][100]==0);else assert(data[100][0]==0);int changed=0;for(y=20;y<220;y++)for(x=30;x<290;x++)changed+=data[y][x]!=0xffff;assert(changed>0);if(p==0)assert(((data[100][100]>>5)&63)>((data[100][100]>>11)&31));}return 0;}'''
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'SDL.h').write_text(stub);(p/'test.c').write_text(source)
   for cc,lang in [('cc','c'),('c++','c++')]:
    subprocess.run([cc,'-x',lang,'-I',str(p),'-I',str(BASE/'emulators/shared'),str(p/'test.c'),'-o',str(p/'test')],check=True);subprocess.run([str(p/'test')],check=True)
