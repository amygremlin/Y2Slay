#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
static int mode,calls;static unsigned char out[2048];static int count;
static ssize_t fake_write(int fd,const void *buf,size_t n) {
 calls++;
 if(mode==1 && calls==1){errno=EINTR;return -1;}
 if(mode==2 && calls>2){errno=EIO;return -1;}
 if(mode==3)return 0;
 if(mode==4 && calls==1){errno=EAGAIN;return -1;}
 if(n>7)n=7;memcpy(out+count,buf,n);count+=n;return n;
}
#define write fake_write
#include "y2_usb_write.h"
#undef write
int main(void){
 unsigned char source[1024];volatile int cancel=0;for(int i=0;i<1024;i++)source[i]=i%251;
 for(mode=0;mode<5;mode++) {
  int result;calls=count=0;result=y2_usb_write(STDOUT_FILENO,source,sizeof(source),&cancel);
  if(mode==2 || mode==3){if(result!=-1)return 1;}
  else if(result!=1024 || count!=1024 || memcmp(out,source,1024))return 2;
 }
 cancel=1;if(y2_usb_write(1,source,1024,&cancel)!=-1)return 3;
 cancel=0;mode=0;calls=count=0;if(y2_usb_write(1,source,0,&cancel)!=0 || calls!=1)return 4;
 puts("USB WRITE PASS: short writes, EINTR, EAGAIN, error, zero-progress, cancellation, ZLP");return 0;
}
