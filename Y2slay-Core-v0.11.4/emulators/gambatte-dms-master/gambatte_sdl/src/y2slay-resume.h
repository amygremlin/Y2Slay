/* GPL-2.0-or-later. Native resume peer, private broker-owned directory.
 * Call at safe points only. No system power calls. */
#ifndef Y2SLAY_RESUME_H
#define Y2SLAY_RESUME_H
#include "y2slay-pilot.h"
#include <errno.h>
#include <limits.h>
#include <sys/types.h>
#include <time.h>
static int y2_resume_enabled(void) { const char *p=getenv("Y2SLAY_RESUME_IPC"); return p && p[0]=='/'; }
static int y2_rpath(char *p,const char *name) {
    const char *dir=getenv("Y2SLAY_RESUME_IPC");
    return dir && snprintf(p,Y2_PATH,"%s/%s",dir,name)<Y2_PATH;
}
static int y2_rtext(const char *name,const char *text) {
    char p[Y2_PATH],tmp[Y2_PATH]; if(!y2_rpath(p,name)||strlen(p)+12>=sizeof tmp) return 0;
    snprintf(tmp,sizeof tmp,"%s.tmp.XXXXXX",p); int fd=mkstemp(tmp); if(fd<0)return 0;
    FILE *f=fdopen(fd,"w"); if(!f){close(fd);unlink(tmp);return 0;}
    int ok=fputs(text,f)>=0 && fflush(f)==0; if(fclose(f)!=0)ok=0;
    if(ok)ok=rename(tmp,p)==0; unlink(tmp); return ok;
}
static int y2_rchecksum(const char *p,unsigned *size,uint32_t *crc) {
    int fd=open(p,O_RDWR|O_NOFOLLOW|O_NONBLOCK); if(fd<0)return 0;
    FILE *f=fdopen(fd,"r+b"); if(!f){close(fd);return 0;}
    struct stat st; int ok=fstat(fd,&st)==0 && S_ISREG(st.st_mode) && st.st_size>0 && st.st_size<=Y2_MAX;
    if(ok){*size=(unsigned)st.st_size;ok=y2_stream(f,NULL,*size,crc)&&fsync(fd)==0;}
    if(fclose(f)!=0)ok=0; return ok;
}
/* Atomic ordinary battery-save writes, preserving the previous file if writing fails. */
static int y2_battery_write(const char *p,const void *bytes,size_t n) {
    char tmp[Y2_PATH]; if(!p||strlen(p)+12>=sizeof tmp)return 0;
    snprintf(tmp,sizeof tmp,"%s.tmp.XXXXXX",p); int fd=mkstemp(tmp); if(fd<0)return 0;
    FILE *f=fdopen(fd,"wb"); if(!f){close(fd);unlink(tmp);return 0;}
    int ok=fwrite(bytes,1,n,f)==n && fflush(f)==0 && fsync(fd)==0; if(fclose(f)!=0)ok=0;
    if(ok){ok=rename(tmp,p)==0; if(ok)ok=y2_flush_dir(p);} unlink(tmp);return ok;
}
typedef struct { unsigned seq,event; int paused,held,ready,pending; pid_t parent; } Y2Resume;
/* callbacks: native save/load return 1 on success; flush checks ordinary RAM/RTC.
 * pump handles wake chord even when paused, audio changes pause state. */
typedef struct { int (*save)(void*,const char*); int (*load)(void*,const char*); int (*flush)(void*); int (*chord)(void*,int); void (*audio)(int); void (*delay)(void); } Y2ResumeOps;
static int y2_resume_gate(Y2Resume *s,const Y2ResumeOps *o,void *ctx) {
    if(!y2_resume_enabled())return 0;
    if(!s->ready){s->ready=1;s->paused=1;s->parent=getppid();o->audio(1);}
    do {
        const char *session=getenv("Y2SLAY_RESUME_SESSION"); char p[Y2_PATH],sid[40],op[24],extra,line[160]; unsigned seq;
        if(!session || strlen(session)!=32 || s->parent<=1 || getppid()!=s->parent || !y2_rpath(p,"native.request"))return 2;
        struct stat st;if(stat(getenv("Y2SLAY_RESUME_IPC"),&st)!=0||!S_ISDIR(st.st_mode))return 2;
        FILE *f=fopen(p,"r"); int got=0;if(f){got=fscanf(f,"%39s %u %23s %c",sid,&seq,op,&extra);fclose(f);}
        if(got==3 && !strcmp(sid,session) && seq==s->seq+1) {
            int ok=0,exitcode=0;unsigned size=0;uint32_t crc=0;s->seq=seq;
            if(!strcmp(op,"hello"))ok=s->paused;
            else if(!strcmp(op,"run")){s->paused=0;s->pending=0;o->audio(0);ok=1;}
            else if(!strcmp(op,"pause")){s->paused=1;s->pending=0;o->audio(1);ok=1;}
            else if(!strcmp(op,"save") && s->paused && y2_rpath(p,"state.tmp")) {
                ok=o->flush(ctx)&&o->save(ctx,p)&&y2_rchecksum(p,&size,&crc);
            } else if(!strcmp(op,"load") && s->paused && y2_rpath(p,"restore.bin"))ok=o->load(ctx,p);
            else if(!strcmp(op,"quit")){ok=o->flush(ctx);exitcode=ok?1:2;}
            else if(!strcmp(op,"abort")){ok=1;exitcode=2;}
            snprintf(line,sizeof line,"%s %u %s %d %u %08x\n",session,seq,op,ok,size,(unsigned)crc);
            if(!y2_rtext("native.ack",line))return 2;
            if(exitcode)return exitcode;
        }
        int pressed=o->chord(ctx,s->paused);
        if(pressed&&!s->held&&!s->pending && s->seq>=2){
            const char *event=pressed==2 && !s->paused?"pet":s->paused?"wake":"standby";
            snprintf(line,sizeof line,"%s %u %s\n",session,++s->event,event);
            if(!y2_rtext("native.event",line))return 2;
            s->pending=1;
        }
        s->held=pressed;
        if(s->paused)o->delay();
    }while(s->paused);
    return 0;
}
#endif
