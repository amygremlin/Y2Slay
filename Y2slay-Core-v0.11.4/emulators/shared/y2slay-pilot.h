/* GPL-2.0-or-later; Y2slay opt-in emulator pilot. */
#ifndef Y2SLAY_PILOT_H
#define Y2SLAY_PILOT_H
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <stdint.h>
#include <zlib.h>
#define Y2_PATH 4096
#define Y2_MAX (32u*1024u*1024u)
enum { Y2_NONE, Y2_SAVE, Y2_LOAD, Y2_EXIT, Y2_FAIL };
static int y2_enabled(void) { const char *p=getenv("Y2SLAY_MANUAL_STATE"); return p && p[0]=='/'; }
/* One action per chord; no operation when two conflicting shoulders are down. */
static int y2_chord(int *held,int select,int r2,int l2,int start) {
    int n=select?(!!r2+!!l2+!!start):0;
    if (!select || n==0) { *held=0; return Y2_NONE; }
    if (*held) return Y2_NONE;
    *held=1;
    if (n!=1) return Y2_NONE;
    return r2?Y2_SAVE:l2?Y2_LOAD:Y2_EXIT;
}
/* Temporary test chord until physical volume-key routing is verified. */
static int y2_media_enabled(void) {
    const char *p=getenv("Y2SLAY_MEDIA_COMMANDS"); return p && p[0]=='/';
}
static int y2_media_chord(int *held,int select,int up,int down,int conflict) {
    if(!select || (!up && !down)) { *held=0; return 0; }
    if(*held) return 0;
    *held=1;
    return conflict || (!!up+!!down)!=1 ? 0 : up?1:-1;
}
static int y2_media_volume(int direction) {
    if(!y2_media_enabled() || (direction!=1 && direction!=-1)) return 0;
    int fd=open(getenv("Y2SLAY_MEDIA_COMMANDS"),O_WRONLY|O_APPEND|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return 0;
    struct stat st; const char *cmd=direction>0?"volume 0.05\n":"volume -0.05\n";
    int ok=fstat(fd,&st)==0 && S_ISREG(st.st_mode) && write(fd,cmd,strlen(cmd))==(ssize_t)strlen(cmd);
    close(fd); return ok;
}
static int y2_temp(char *p) {
    const char *base=getenv("Y2SLAY_MANUAL_STATE");
    if (!y2_enabled() || strlen(base)+12>=Y2_PATH) return 0;
    snprintf(p,Y2_PATH,"%s.tmp.XXXXXX",base);
    int fd=mkstemp(p); if(fd<0) return 0;
    if(close(fd)!=0){unlink(p);return 0;} return 1;
}
static int y2_flush_dir(const char *path) {
    char dir[Y2_PATH]; size_t n=strlen(path); if(n>=sizeof(dir)) return 0;
    memcpy(dir,path,n+1); char *slash=strrchr(dir,'/'); if(!slash) return 0;
    if(slash==dir) slash[1]=0; else *slash=0;
    int fd=open(dir,O_RDONLY|O_DIRECTORY); if(fd<0) return 0;
    int ok=fsync(fd)==0; close(fd); return ok;
}
/* Envelope: native bytes followed by magic and little-endian CRC/size. The
 * checksum is accidental-corruption detection, not a security boundary. */
static void y2_put32(unsigned char *p,uint32_t x) { int i; for(i=0;i<4;i++) p[i]=(unsigned char)(x>>(i*8)); }
static uint32_t y2_get32(const unsigned char *p) { return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24); }
static int y2_stream(FILE *in,FILE *out,uint32_t n,uint32_t *crc) {
    unsigned char b[4096]; uLong c=crc32(0L,Z_NULL,0);
    while(n){ size_t k=n>sizeof b?sizeof b:n; if(fread(b,1,k,in)!=k) return 0; c=crc32(c,b,(uInt)k); if(out&&fwrite(b,1,k,out)!=k)return 0; n-=(uint32_t)k; }
    *crc=(uint32_t)c; return 1;
}
static int y2_commit(const char *tmp,int saved) {
    int ok=0; const char *base=getenv("Y2SLAY_MANUAL_STATE");
    if(saved&&y2_enabled()) {
        FILE *f=fopen(tmp,"r+b"); if(f){
            struct stat st; uint32_t crc; unsigned char tail[12];
            if(fstat(fileno(f),&st)==0 && st.st_size>0 && st.st_size<=Y2_MAX && y2_stream(f,NULL,(uint32_t)st.st_size,&crc)) {
                memcpy(tail,"Y2S1",4); y2_put32(tail+4,crc); y2_put32(tail+8,(uint32_t)st.st_size);
                ok=fseek(f,0,SEEK_END)==0 && fwrite(tail,1,sizeof tail,f)==sizeof tail && fflush(f)==0 && fsync(fileno(f))==0;
            }
            if(fclose(f)!=0) ok=0;
        }
        if(ok) { ok=rename(tmp,base)==0; if(ok) ok=y2_flush_dir(base); }
    }
    unlink(tmp); return ok;
}
static int y2_extract(char *tmp) {
    if(!y2_enabled()) return 0;
    FILE *in=fopen(getenv("Y2SLAY_MANUAL_STATE"),"rb"); if(!in) return 0;
    struct stat st; unsigned char tail[12]; uint32_t crc=0,n=0; int ok=0;
    if(fstat(fileno(in),&st)==0 && st.st_size>12 && st.st_size<=Y2_MAX+12 && fseek(in,-12,SEEK_END)==0 && fread(tail,1,12,in)==12 && memcmp(tail,"Y2S1",4)==0){
        n=y2_get32(tail+8);
        if(n==(uint32_t)st.st_size-12 && fseek(in,0,SEEK_SET)==0 && y2_temp(tmp)){
            FILE *out=fopen(tmp,"wb"); if(out){ok=y2_stream(in,out,n,&crc)&&crc==y2_get32(tail+4);if(fclose(out)!=0)ok=0;}
            if(!ok) unlink(tmp);
        }
    }
    fclose(in); return ok;
}
#endif
