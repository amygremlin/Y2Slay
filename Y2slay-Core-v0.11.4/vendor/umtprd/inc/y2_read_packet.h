/* Y2slay framing hardening, GPL-3.0-or-later. */
#ifndef Y2_READ_PACKET_H
#define Y2_READ_PACKET_H
#include <errno.h>
#include <string.h>
#include "usb_gadget_fct.h"
/* Small containers must arrive completely before any field is inspected.
 * Large SendObject payloads are streamed by the length-checked operation. */
static int y2_read_packet(usb_gadget *usb,unsigned char *buffer,int capacity,int allow_large)
{
    int count=0,n,target=sizeof(MTP_PACKET_HEADER);MTP_PACKET_HEADER header;
    if(capacity<target)return -1;
    do {n=read_usb(usb,buffer,capacity);} while(n<0 && errno==EINTR);
    if(n<=0)return n;
    count=n;
    while(count<target) {
        do {n=read_usb(usb,buffer+count,target-count);} while(n<0 && errno==EINTR);
        if(n<=0)return -1;
        count+=n;
    }
    memcpy(&header,buffer,sizeof(header));
    if(header.length<sizeof(header))return -1;
    if(header.length>(uint32_t)capacity) {
        if(allow_large && header.operation==MTP_CONTAINER_TYPE_DATA &&
           (header.code==MTP_OPERATION_SEND_OBJECT || header.code==MTP_OPERATION_SEND_PARTIAL_OBJECT))return count;
        return -1;
    }
    target=(int)header.length;
    if(count>target)return -1;
    while(count<target) {
        do {n=read_usb(usb,buffer+count,target-count);} while(n<0 && errno==EINTR);
        if(n<=0)return -1;
        count+=n;
    }
    return count;
}
#endif
