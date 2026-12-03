/* Y2slay transport hardening, GPL-3.0-or-later (same as uMTP Responder). */
#ifndef Y2_USB_WRITE_H
#define Y2_USB_WRITE_H
#include <errno.h>
#include <poll.h>
#include <unistd.h>
static int y2_usb_write(int fd,const unsigned char *buffer,int size,volatile int *cancel)
{
    int done=0;
    if(size<0 || !buffer || *cancel) return -1;
    if(!size) {
        int n;
        do {n=write(fd,buffer,0);} while(n<0 && errno==EINTR && !*cancel);
        return n;
    }
    while(done<size && !*cancel) {
        ssize_t n=write(fd,buffer+done,(size_t)(size-done));
        if(n>0) {done+=(int)n;continue;}
        if(n<0 && errno==EINTR) continue;
        if(n<0 && (errno==EAGAIN || errno==EWOULDBLOCK)) {
            struct pollfd p={fd,POLLOUT,0};int ready;
            do {ready=poll(&p,1,2000);} while(ready<0 && errno==EINTR && !*cancel);
            if(ready>0 && (p.revents&POLLOUT)) continue;
        }
        return -1;
    }
    return done==size?done:-1;
}
#endif
