// Run under qemu-mipsel with the exact stock rootfs. No real video/audio needed.
#include <SDL/SDL.h>
#include <SDL/SDL_image.h>
#include <SDL/SDL_mixer.h>
#include <zlib.h>
#include <png.h>
#include <cstdio>
#include <string>
#include "y2slay-resume.h"
static void stage(const char* label) {
    std::fprintf(stderr, "MIPS probe: %s\n", label);
    std::fflush(stderr);
}
int main() {
    stage("entered main; SDL_Init");
    if (SDL_Init(0) != 0) return 1;
    stage("SDL library versions");
    if (!SDL_Linked_Version() || !IMG_Linked_Version() || !Mix_Linked_Version()) return 2;
    stage("C++ string, zlib and png");
    std::string s("Y2slay MIPS ABI probe");
    if (crc32(0,(const Bytef*)s.data(),s.size())==0 || !png_access_version_number()) return 3;
    stage("shortcut logic");
    int held=0;
    if (y2_chord(&held,1,1,0,0)!=Y2_SAVE || y2_chord(&held,1,1,0,0)!=Y2_NONE) return 4;
    stage("SDL_Quit");
    SDL_Quit(); std::puts(s.c_str()); return 0;
}
