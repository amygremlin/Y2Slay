/* GPL-2.0-or-later. Observe KEY_POWER state without grabbing the input device.
 * pwswd retains long-press poweroff and its power+button combinations. */
#include <linux/input.h>
#include <sys/ioctl.h>
#include <fcntl.h>
#include <unistd.h>
#include <time.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#define NKEY ((KEY_MAX+8)/8)
static int bit(const unsigned char *b,unsigned n){return !!(b[n/8]&(1u<<(n%8)));}
struct button { int down,combo;double since; };
static int sample(struct button *b,const unsigned char *keys,double now) {
 int power=bit(keys,KEY_POWER),other=0;unsigned k;
 for(k=1;k<=KEY_MAX;k++)if(k!=KEY_POWER&&bit(keys,k)){other=1;break;}
 if(power&&!b->down){b->since=now;b->combo=other;}
 if(power&&other)b->combo=1;
 int fire=b->down&&!power&&!b->combo&&now-b->since>=.025&&now-b->since<.8;
 b->down=power;return fire;
}
#ifndef Y2_INPUT_TEST
static double mono(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec/1e9;}
static int device(void){
 char path[128];int i;
 for(i=-1;i<16;i++){
  if(i<0)snprintf(path,sizeof path,"/dev/input/by-path/platform-gpio-keys-event");else snprintf(path,sizeof path,"/dev/input/event%d",i);
  int fd=open(path,O_RDONLY|O_CLOEXEC);if(fd<0)continue;
  unsigned char caps[NKEY]={0};if(ioctl(fd,EVIOCGBIT(EV_KEY,sizeof caps),caps)>=0&&bit(caps,KEY_POWER))return fd;close(fd);
 }return -1;
}
int main(int argc,char **argv){
 if(argc==2&&!strcmp(argv[1],"--selfcheck")){puts("Y2SLAY_POWER_INPUT key=116 short=25..799ms no-grab");return 0;}
 setvbuf(stdout,NULL,_IOLBF,0);int fd=-1,primed=0;double next=0,retry=0;struct button state={0};
 for(;;){double now=mono();
  if(fd<0&&now>=retry){fd=device();primed=0;retry=now+30;if(fd<0){puts("input-unavailable");fprintf(stderr,"POWER_INPUT_UNAVAILABLE\n");}}
  if(fd>=0){unsigned char keys[NKEY]={0};if(ioctl(fd,EVIOCGKEY(sizeof keys),keys)<0){close(fd);fd=-1;memset(&state,0,sizeof state);puts("input-unavailable");}else if(!primed){state.down=bit(keys,KEY_POWER);state.combo=state.down;state.since=now-10;primed=1;}else if(sample(&state,keys,now))puts("button");}
  if(now>=next){puts("tick");next=now+1;}
  if(ferror(stdout))break;struct timespec pause={0,25000000};nanosleep(&pause,NULL);
 }if(fd>=0)close(fd);return 0;
}
#endif
