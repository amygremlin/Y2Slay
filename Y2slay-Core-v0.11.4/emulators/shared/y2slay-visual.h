/* GPL-2.0-or-later; SDL 1.2 artwork, independent of GPU rendering. */
#ifndef Y2SLAY_VISUAL_H
#define Y2SLAY_VISUAL_H
#include <SDL.h>
static SDL_Surface *y2_bitmap(const char *name) {
    const char *base=getenv("Y2SLAY_ART"); char file[Y2_PATH];
    if(!base || snprintf(file,sizeof file,"%s/%s",base,name)>=(int)sizeof file) return NULL;
    return SDL_LoadBMP(file);
}
static void y2_draw_notice(SDL_Surface *screen,int kind,Uint32 until) {
    if(!screen||kind==Y2_NONE||(Sint32)(until-SDL_GetTicks())<=0) return;
    static SDL_Surface *cache[5]={NULL,NULL,NULL,NULL,NULL};
    const char *sys=getenv("Y2SLAY_CONSOLE"); char name[64];
    if(kind<Y2_SAVE||kind>Y2_FAIL||kind==Y2_EXIT)return;
    if(!cache[kind]) {
        snprintf(name,sizeof name,"%s-%s.bmp",sys?sys:"GBA",kind==Y2_SAVE?"saved":kind==Y2_LOAD?"loaded":"failed");
        cache[kind]=y2_bitmap(name);
        if(cache[kind]) SDL_SetColorKey(cache[kind],SDL_SRCCOLORKEY,SDL_MapRGB(cache[kind]->format,255,0,255));
    }
    SDL_Surface *art=cache[kind]; if(!art || art->w>screen->w || art->h>screen->h) return;
    int left=(int)(until-SDL_GetTicks()); if(left<0)return;
    int y=5-(left>1250?(left-1250)*art->h/150:left<150?(150-left)*art->h/150:0);
    SDL_Rect dest={(Sint16)((screen->w-art->w)/2),(Sint16)y,0,0}; SDL_BlitSurface(art,NULL,screen,&dest);
}
/* Short, quiet synthetic plastic click. Open only before the game audio device,
 * fail silently if unavailable, and close before emulator audio starts. */
struct y2_click { unsigned pos, noise; };
static void y2_click_audio(void *data, Uint8 *stream, int len) {
    struct y2_click *c=(struct y2_click *)data;
    int i; memset(stream,0,(size_t)len);
    for(i=0;i+1<len;i+=2) {
        unsigned p=c->pos++; if(p>=1050) continue;
        c->noise=c->noise*1664525u+1013904223u;
        int n=(int)((c->noise>>16)&65535u)-32768;
        /* Two small contact transients, decaying over about 48 ms. */
        int env=p<300?(int)(300-p):p>=340&&p<750?(int)(750-p)/2:0;
        int tone=((p/9)%2?1:-1)*1600;
        Sint16 sample=(Sint16)((n/8+tone)*env/300);
        memcpy(stream+i,&sample,2);
    }
}
static void y2_launch_animation(SDL_Surface *screen) {
    if(!screen || getenv("Y2SLAY_SKIP_ANIMATION")) return;
    const char *sys=getenv("Y2SLAY_CONSOLE"); char name[64]; int i, audio=0;
    struct y2_click click={0, 0x2c9a1u};
    SDL_AudioSpec spec;
    if(!getenv("Y2SLAY_MUTE_ANIMATION") && SDL_GetAudioStatus()==SDL_AUDIO_STOPPED) {
        memset(&spec,0,sizeof spec); spec.freq=22050; spec.format=AUDIO_S16SYS;
        spec.channels=1; spec.samples=256; spec.callback=y2_click_audio; spec.userdata=&click;
        if(SDL_OpenAudio(&spec,NULL)==0) audio=1;
    }
    Uint32 start=SDL_GetTicks();
    for(i=0;i<20;i++) {
        snprintf(name,sizeof name,"%s-launch-%02d.bmp",sys?sys:"GBA",i);
        SDL_Surface *art=y2_bitmap(name); if(!art) break;
        SDL_Surface *converted=SDL_ConvertSurface(art,screen->format,SDL_SWSURFACE); SDL_FreeSurface(art);
        if(!converted) break;
        /* Stretch to the existing mode without changing the video driver. */
        int ok=converted->w==screen->w && converted->h==screen->h
            ? SDL_BlitSurface(converted,NULL,screen,NULL) : SDL_SoftStretch(converted,NULL,screen,NULL);
        SDL_FreeSurface(converted);
        if(ok<0||SDL_Flip(screen)<0) break;
        if(i==12 && audio) SDL_PauseAudio(0);
        /* Account for decoding/display time instead of adding a full delay per frame. */
        Sint32 remain=(Sint32)(start+(Uint32)(i+1)*40-SDL_GetTicks());
        if(remain>0) SDL_Delay((Uint32)remain);
    }
    if(audio) SDL_CloseAudio();
}
#endif
