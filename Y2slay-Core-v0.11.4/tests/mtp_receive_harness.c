#define _LARGEFILE64_SOURCE
#define _FILE_OFFSET_BITS 64
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <fcntl.h>
#include <pthread.h>
#include <sys/stat.h>
#include "mtp.h"
#include "mtp_helpers.h"
#include "mtp_constant.h"
#include "logs_out.h"
#include "usb_gadget.h"
void timestamp(char *out,int size){if(size>0)out[0]=0;}
static fs_entry entry;
static char *destination;
static unsigned long offset,total;
static int mode,reads,write_calls;
static mtp_ctx *context;
fs_entry *get_entry_by_handle(fs_handles_db *db,uint32_t h){return &entry;}
char *build_full_path(fs_handles_db *db,char *root,fs_entry *e){return strdup(destination);}
char *mtp_get_storage_root(mtp_ctx *c,uint32_t s){return "/";}
int check_handle_access(mtp_ctx *c,fs_entry *e,uint32_t h,int wr,uint32_t *r){return 0;}
int set_storage_giduid(mtp_ctx *c,uint32_t s){return 0;}
int restore_giduid(mtp_ctx *c){return 0;}
uint32_t peek(void *p,int i,int n){return 0;}
uint64_t peek64(void *p,int i,int n){return 0;}
int read_usb(usb_gadget *usb,unsigned char *p,int max){
 int n,i;reads++;
 if(mode==1 && reads==1){errno=EINTR;return -1;}
 if(mode==4 && reads>2)return 0;
 if(mode==5 && reads==2)context->cancel_req=1;
 if(offset>=total)return 0;
 n=mode==7?max:1+(reads*7)%19;if(n>max)n=max;if((unsigned long)n>total-offset)n=total-offset;
 for(i=0;i<n;i++)p[i]=(offset+i)%251;
 offset+=n;return n;
}
static ssize_t test_write(int fd,const void *p,size_t n){
 write_calls++;
 if(mode==2){if(write_calls==1){errno=EINTR;return -1;}if(n>1)n=1;}
 if(mode==3 && write_calls>1){errno=ENOSPC;return -1;}
 return write(fd,p,n);
}
static int test_fsync(int fd){if(mode==6){errno=EIO;return -1;}return fsync(fd);}
#define write test_write
#define fsync test_fsync
#ifndef Y2_MTP_SOURCE
#define Y2_MTP_SOURCE "../vendor/umtprd/src/mtp_operations/mtp_op_sendobject.c"
#endif
#include Y2_MTP_SOURCE
#undef write
#undef fsync
int main(int argc,char **argv){
 mtp_ctx c;unsigned char packet[64],buffer[8192];MTP_PACKET_HEADER *h=(void*)packet;int size,ps=0;uint32_t params[3],response;
 if(argc!=4)return 2;
 destination=argv[1];mode=atoi(argv[2]);total=strtoul(argv[3],NULL,10);memset(&c,0,sizeof(c));memset(packet,0,sizeof(packet));context=&c;
 c.fs_db=(void*)1;c.SendObjInfoHandle=1;c.SendObjInfoSize=total;c.usb_rd_buffer_max_size=mode==7?8192:32;c.rdbuffer2=buffer;c.usb_cfg.val_umask=-1;pthread_mutex_init(&c.inotify_mutex,NULL);
 h->length=total+sizeof(*h);h->operation=MTP_CONTAINER_TYPE_DATA;h->code=MTP_OPERATION_SEND_OBJECT;
 offset=total<2?total:2;for(unsigned long i=0;i<offset;i++)packet[sizeof(*h)+i]=i%251;
 size=sizeof(*h)+offset;response=mtp_op_SendObject(&c,h,&size,params,&ps);
 printf("%u %ld %d\n",response,(long)entry.size,reads);return 0;
}
