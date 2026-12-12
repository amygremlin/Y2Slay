/* GPL-2.0-or-later. Bounded RGB565 LCD pass; no GPU, frames of history or menus. */
#ifndef Y2SLAY_LCD_H
#define Y2SLAY_LCD_H
#include <SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static void y2_power_wait(void) {
 static Uint32 checked=0;Uint32 now=SDL_GetTicks();if((Uint32)(now-checked)<200)return;checked=now;
 Uint32 health=0;
 while(access("/run/y2slay/power/button-locked",F_OK)==0){
  SDL_PumpEvents();SDL_Delay(50);now=SDL_GetTicks();
  if((Uint32)(now-health)>=500){health=now;double uptime=0,beat=0;FILE *f=fopen("/proc/uptime","r");if(f){if(fscanf(f,"%lf",&uptime)!=1)uptime=0;fclose(f);}f=fopen("/run/y2slay/power/heartbeat","r");if(f){if(fscanf(f,"%lf",&beat)!=1)beat=0;fclose(f);}
   if(!beat||!uptime||uptime<beat||uptime-beat>4){system("/usr/sbin/y2slay-power --restore");break;}
  }
 }
}
static void y2_lcd_pixels(uint16_t *pixels,int width,int height,int pitch,int profile) {
    static uint16_t normal[65536],grid[65536];static int last=-1;
    if(!pixels||width<1||height<1||width>640||height>480||pitch<width*2)return;
    if(profile!=last) {
        unsigned c;for(c=0;c<65536;c++) {
            unsigned r=(c>>11)&31,g=(c>>5)&63,b=c&31;
            if(profile==0) { unsigned l=(r*2+g+b*2)/6;r=l*25/31;g=l*2;b=l*20/31; }
            else if(profile==2) { r=(r*29+16)/31;g=(g*60+32)/63;b=(b*29+16)/31; }
            normal[c]=(uint16_t)((r<<11)|(g<<5)|b);
            grid[c]=(uint16_t)(((r*15/16)<<11)|((g*15/16)<<5)|(b*15/16));
        }last=profile;
    }
    int srcw=profile==3?320:profile==2?240:160,srch=profile==3?240:profile==2?160:144;
    int w=width,h=height,x0=0,y0=0;
    if(profile!=3&&width==320&&height==240) { if(profile==2){h=213;y0=13;}else{w=266;x0=27;} }
    /* Old notification pixels outside the game image must not survive expiry. */
    int border;
    for(border=0;border<height;border++) {
        unsigned char *row=(unsigned char *)pixels+border*pitch;
        if(border<y0||border>=y0+h)memset(row,0,(size_t)width*2);
        else if(x0){memset(row,0,(size_t)x0*2);memset(row+(x0+w)*2,0,(size_t)(width-x0-w)*2);}
    }
    unsigned char maskx[640],masky[480];int x,y;
    for(x=0;x<w;x++)maskx[x]=(unsigned char)(profile==3?(x&1):x>0&&(x*srcw/w!=(x-1)*srcw/w));
    for(y=0;y<h;y++)masky[y]=(unsigned char)(profile==3?(y&1):y>0&&(y*srch/h!=(y-1)*srch/h));
    for(y=0;y<h;y++) { uint16_t *row=(uint16_t *)((unsigned char *)pixels+(y+y0)*pitch)+x0;
        for(x=0;x<w;x++)row[x]=(maskx[x]&&masky[y]?grid:normal)[row[x]];
    }
}
static void y2_lcd(SDL_Surface *surface) {
    if(!surface||!surface->format||surface->format->BitsPerPixel!=16||surface->format->Rmask!=0xf800||surface->format->Gmask!=0x07e0||surface->format->Bmask!=0x001f)return;
    const char *sys=getenv("Y2SLAY_CONSOLE");int p=sys&&!strcmp(sys,"PSX")?3:sys&&!strcmp(sys,"GB")?0:sys&&!strcmp(sys,"GBA")?2:1;
    if(SDL_MUSTLOCK(surface)&&SDL_LockSurface(surface))return;
    y2_lcd_pixels((uint16_t *)surface->pixels,surface->w,surface->h,surface->pitch,p);
    if(SDL_MUSTLOCK(surface))SDL_UnlockSurface(surface);
}
#endif
