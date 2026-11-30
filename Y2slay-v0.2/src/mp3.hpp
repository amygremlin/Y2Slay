#pragma once
#include "platform.hpp"
#include <string>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <sys/types.h>
#ifdef LOCAL_RUNTIME_ONLY
extern "C" {
struct mpg123_handle;
int mpg123_init(); void mpg123_exit(); mpg123_handle* mpg123_new(const char*,int*); void mpg123_delete(mpg123_handle*); int mpg123_open(mpg123_handle*,const char*); int mpg123_close(mpg123_handle*); int mpg123_getformat(mpg123_handle*,long*,int*,int*); int mpg123_format_none(mpg123_handle*); int mpg123_format(mpg123_handle*,long,int,int); int mpg123_read(mpg123_handle*,unsigned char*,size_t,size_t*); off_t mpg123_length(mpg123_handle*); off_t mpg123_tell(mpg123_handle*); off_t mpg123_seek(mpg123_handle*,off_t,int);
}
constexpr int MPG123_OK=0,MPG123_DONE=-12,MPG123_NEW_FORMAT=-11,MPG123_ENC_SIGNED_16=0xd0;
#else
#include <mpg123.h>
#endif
struct Player {
 mpg123_handle* h=nullptr; Uint32 dev=0; long rate=0; int channels=0; bool paused=false,eof=false,ready=false; int volume=80; std::string error;
 Player(){ready=mpg123_init()==MPG123_OK;} ~Player(){stop();if(ready)mpg123_exit();}
 void stop(){if(dev)SDL_CloseAudioDevice(dev);dev=0;if(h){mpg123_close(h);mpg123_delete(h);}h=nullptr;paused=false;eof=false;rate=0;channels=0;}
 bool fail(const char* s){stop();error=s;return false;}
 bool open(const std::string& p){stop();error.clear();if(!ready)return fail("MP3 decoder unavailable");int e=0;h=mpg123_new(nullptr,&e);if(!h||mpg123_open(h,p.c_str())!=MPG123_OK)return fail("Cannot open MP3");int enc=0;if(mpg123_getformat(h,&rate,&channels,&enc)!=MPG123_OK||rate<=0||channels<1||channels>2||enc!=MPG123_ENC_SIGNED_16)return fail("Unsupported MP3 format");mpg123_format_none(h);mpg123_format(h,rate,channels,enc);SDL_AudioSpec want{};want.freq=int(rate);want.channels=Uint8(channels);want.format=AUDIO_S16SYS;want.samples=1024;dev=SDL_OpenAudioDevice(nullptr,0,&want,nullptr,0);if(!dev)return fail("Audio output unavailable");SDL_PauseAudioDevice(dev,0);return true;}
 void toggle(){if(dev){paused=!paused;SDL_PauseAudioDevice(dev,paused);}}
 double duration(){if(!h||!rate)return 0;auto n=mpg123_length(h);return n>0?double(n)/rate:0;}
 double position(){if(!h||!rate)return 0;return std::max(0.0,double(mpg123_tell(h))/rate-double(SDL_GetQueuedAudioSize(dev))/(rate*channels*2));}
 void seek(double delta){if(!h||!dev)return;double t=std::max(0.0,position()+delta);double d=duration();if(d>0)t=std::min(t,d);if(mpg123_seek(h,off_t(t*rate),SEEK_SET)>=0){SDL_ClearQueuedAudio(dev);eof=false;}}
 bool pump(){if(!dev||paused)return false;if(eof)return SDL_GetQueuedAudioSize(dev)==0;int16_t pcm[4096];unsigned threshold=unsigned(rate*channels*2/8);while(SDL_GetQueuedAudioSize(dev)<threshold){size_t n=0;int r=mpg123_read(h,reinterpret_cast<unsigned char*>(pcm),sizeof(pcm),&n);for(size_t i=0;i<n/2;i++)pcm[i]=int16_t(int(pcm[i])*volume/100);if(n&&SDL_QueueAudio(dev,pcm,Uint32(n))!=0){fail("Audio queue failed");return false;}if(r==MPG123_DONE){eof=true;break;}if(r!=MPG123_OK&&r!=MPG123_NEW_FORMAT){fail("MP3 decoding failed");return false;}if(!n)break;}return false;}
};
