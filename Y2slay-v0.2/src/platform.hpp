#pragma once
#ifdef LOCAL_RUNTIME_ONLY
#include <cstdint>
extern "C" {
using Uint8=uint8_t; using Uint16=uint16_t; using Uint32=uint32_t; using Sint32=int32_t;
struct SDL_Window; struct SDL_Renderer; struct SDL_Texture;
struct SDL_Keysym { int scancode; Sint32 sym; Uint16 mod; Uint32 unused; };
struct SDL_KeyboardEvent { Uint32 type,timestamp,windowID; Uint8 state,repeat,padding2,padding3; SDL_Keysym keysym; };
union SDL_Event { Uint32 type; SDL_KeyboardEvent key; uint64_t align; Uint8 padding[56]; };
struct SDL_AudioSpec { int freq; Uint16 format; Uint8 channels,silence; Uint16 samples,padding; Uint32 size; void(*callback)(void*,Uint8*,int); void* userdata; };
int SDL_Init(Uint32); void SDL_Quit(); const char* SDL_GetError(); SDL_Window* SDL_CreateWindow(const char*,int,int,int,int,Uint32); void SDL_DestroyWindow(SDL_Window*); SDL_Renderer* SDL_CreateRenderer(SDL_Window*,int,Uint32); void SDL_DestroyRenderer(SDL_Renderer*); SDL_Texture* SDL_CreateTexture(SDL_Renderer*,Uint32,int,int,int); void SDL_DestroyTexture(SDL_Texture*); int SDL_RenderSetLogicalSize(SDL_Renderer*,int,int); int SDL_UpdateTexture(SDL_Texture*,const void*,const void*,int); int SDL_RenderClear(SDL_Renderer*); int SDL_RenderCopy(SDL_Renderer*,SDL_Texture*,const void*,const void*); void SDL_RenderPresent(SDL_Renderer*); int SDL_PollEvent(SDL_Event*); void SDL_Delay(Uint32); Uint32 SDL_GetTicks(); Uint32 SDL_OpenAudioDevice(const char*,int,const SDL_AudioSpec*,SDL_AudioSpec*,int); void SDL_CloseAudioDevice(Uint32); void SDL_PauseAudioDevice(Uint32,int); int SDL_QueueAudio(Uint32,const void*,Uint32); Uint32 SDL_GetQueuedAudioSize(Uint32); void SDL_ClearQueuedAudio(Uint32);
}
constexpr Uint32 SDL_INIT_VIDEO=0x20,SDL_INIT_AUDIO=0x10,SDL_INIT_EVENTS=0x4000, SDL_WINDOW_RESIZABLE=0x20, SDL_WINDOW_FULLSCREEN_DESKTOP=0x1001, SDL_QUIT=0x100, SDL_KEYDOWN=0x300, SDL_PIXELFORMAT_ARGB8888=0x16362004;
constexpr int SDL_WINDOWPOS_CENTERED=0x2fff0000,SDL_TEXTUREACCESS_STREAMING=1,SDLK_UP=1073741906,SDLK_DOWN=1073741905,SDLK_LEFT=1073741904,SDLK_RIGHT=1073741903,SDLK_LCTRL=1073742048,SDLK_LALT=1073742050,SDLK_TAB=9,SDLK_BACKSPACE=8,SDLK_ESCAPE=27,SDLK_RETURN=13,SDLK_SPACE=32,SDLK_PAGEUP=1073741899,SDLK_PAGEDOWN=1073741902;
constexpr Uint16 AUDIO_S16SYS=0x8010;
#else
#include <SDL.h>
#endif
