/* Bounded FunctionFS receive buffering; GPL-3.0-or-later. */
#ifndef Y2_USB_READ_H
#define Y2_USB_READ_H
#include <string.h>
#include <unistd.h>
#include <errno.h>
#define Y2_USB_READ_CHUNK 8192
struct y2_usb_rx { unsigned char data[Y2_USB_READ_CHUNK]; int offset,length; };
static int y2_usb_read(int fd,struct y2_usb_rx *rx,unsigned char *output,int requested)
{
 int n;
 if(requested<=0 || !output)return -1;
 if(rx->offset==rx->length) {
  /* Never issue tiny endpoint reads: a following USB packet can be larger
     than a container header/tail. Keep excess bytes for the next consumer. */
  do {n=read(fd,rx->data,sizeof(rx->data));} while(n<0 && errno==EINTR);
  if(n<=0)return n;
  rx->offset=0;rx->length=n;
 }
 n=rx->length-rx->offset;if(n>requested)n=requested;
 memcpy(output,rx->data+rx->offset,n);rx->offset+=n;return n;
}
#endif
