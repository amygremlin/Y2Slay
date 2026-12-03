#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <pthread.h>
#include "mtp.h"
#include "mtp_constant.h"
#include "usb_gadget.h"
static unsigned char stream[256];static int offset,length,calls,interrupt;
int read_usb(usb_gadget *usb,unsigned char *buffer,int maximum) {
 int n;calls++;if(interrupt && calls==1){errno=EINTR;return -1;}
 if(offset>=length)return 0;n=1+calls%7;if(n>maximum)n=maximum;if(n>length-offset)n=length-offset;memcpy(buffer,stream+offset,n);offset+=n;return n;
}
#include "y2_read_packet.h"
int main(void){
 unsigned char buffer[128];MTP_PACKET_HEADER h={100,MTP_CONTAINER_TYPE_DATA,MTP_OPERATION_SEND_OBJECT_INFO,7};
 for(int i=0;i<256;i++)stream[i]=i;memcpy(stream,&h,sizeof(h));length=100;offset=calls=0;interrupt=1;
 if(y2_read_packet(NULL,buffer,128,0)!=100 || memcmp(buffer,stream,100))return 1;
 offset=calls=0;length=50;if(y2_read_packet(NULL,buffer,128,0)!=-1)return 2;
 length=100;offset=calls=0;h.length=1000;memcpy(stream,&h,sizeof(h));if(y2_read_packet(NULL,buffer,128,0)!=-1)return 3;
 offset=calls=0;h.code=MTP_OPERATION_SEND_OBJECT;memcpy(stream,&h,sizeof(h));if(y2_read_packet(NULL,buffer,128,1)<12)return 4;
 offset=calls=0;h.length=4;memcpy(stream,&h,sizeof(h));if(y2_read_packet(NULL,buffer,128,1)!=-1)return 5;
 puts("MTP FRAMING PASS: fragmented headers/metadata, EINTR, EOF, malformed/oversized containers, bounded streaming delegation");return 0;
}
