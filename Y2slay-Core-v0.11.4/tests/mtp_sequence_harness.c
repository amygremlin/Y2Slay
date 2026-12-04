#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <pthread.h>
#include <unistd.h>
static unsigned char wire[4096];static int cursor,total,reads;
static ssize_t hardware_read(int fd,void *b,size_t n) {
 if(n!=8192)return -1;reads++;
 if(cursor==total)return 0;
 int count=total-cursor;memcpy(b,wire+cursor,count);cursor+=count;return count;
}
#define read hardware_read
#include "usb_gadget.h"
#undef read
#include "mtp.h"
#include "mtp_constant.h"
int read_usb(usb_gadget *u,unsigned char *out,int n){return y2_usb_read(1,&u->rx,out,n);}
#include "y2_read_packet.h"
int main(void) {
 usb_gadget u;unsigned char out[128];memset(&u,0,sizeof(u));
 for(int i=0;i<30;i++) {
  MTP_PACKET_HEADER h={13+i%17,MTP_CONTAINER_TYPE_DATA,MTP_OPERATION_SEND_OBJECT,100+i};
  memcpy(wire+total,&h,12);for(int j=12;j<(int)h.length;j++)wire[total+j]=(unsigned char)i;total+=h.length;
 }
 for(int i=0;i<30;i++) {
  int n=y2_read_packet(&u,out,128,1);MTP_PACKET_HEADER h;memcpy(&h,out,12);
  if(n!=13+i%17 || h.tx_id!=(uint32_t)(100+i))return 1;
  for(int j=12;j<n;j++)if(out[j]!=(unsigned char)i)return 2;
 }
 if(reads!=1 || y2_read_packet(&u,out,128,1)!=0)return 3;
 puts("MTP SEQUENCE PASS: 30 coalesced containers, exact tails/headers, packet-sized hardware reads, no lost bytes");return 0;
}
