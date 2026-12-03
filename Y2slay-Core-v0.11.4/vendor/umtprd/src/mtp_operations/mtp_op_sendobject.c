/*
 * uMTP Responder
 * Copyright (c) 2018 - 2021 Viveris Technologies
 *
 * uMTP Responder is free software; you can redistribute it and/or
 * modify it under the terms of the GNU General Public
 * License as published by the Free Software Foundation; either
 * version 3.0 of the License, or (at your option) any later version.
 *
 * uMTP Responder is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
 * General Public License version 3 for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with uMTP Responder; if not, write to the Free Software
 * Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301  USA
 */

/**
 * @file   mtp_op_sendobject.c
 * @brief  send object operation.
 * @author Jean-François DEL NERO <Jean-Francois.DELNERO@viveris.fr>
 */

#include "buildconf.h"

#include <inttypes.h>
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <unistd.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdio.h>
#include <sys/stat.h>

#include "logs_out.h"

#include "mtp.h"
#include "mtp_helpers.h"
#include "mtp_constant.h"
#include "mtp_operations.h"

#include "usb_gadget_fct.h"

/* A short USB read is a fragment, not proof that the file is complete. */
static int y2_write_all(int fd, const unsigned char *data, size_t length)
{
    while(length) {
        ssize_t n=write(fd,data,length);
        if(n<0 && errno==EINTR) continue;
        if(n<=0) return -1;
        data+=n;length-=(size_t)n;
    }
    return 0;
}

uint32_t mtp_op_SendObject(mtp_ctx *ctx,MTP_PACKET_HEADER *header,int *size,uint32_t *params,int *params_size)
{
    uint32_t response=MTP_RESPONSE_GENERAL_ERROR;
    fs_entry *entry=NULL;
    char *path=NULL,*temporary=NULL,*slash;
    int fd=-1,dirfd=-1,partial=header->code==MTP_OPERATION_SEND_PARTIAL_OBJECT;
    int published=0,initial;
    uint64_t remaining,expected;
    struct stat info;
    (void)params;(void)params_size;
    if(!ctx->fs_db) return MTP_RESPONSE_SESSION_NOT_OPEN;
    pthread_mutex_lock(&ctx->inotify_mutex);
    if(partial && header->operation==MTP_CONTAINER_TYPE_COMMAND) {
        ctx->SendObjInfoHandle=peek(header,sizeof(MTP_PACKET_HEADER),4);
        ctx->SendObjInfoOffset=peek64(header,sizeof(MTP_PACKET_HEADER)+4,8);
        ctx->SendObjInfoSize=peek(header,sizeof(MTP_PACKET_HEADER)+12,4);
    }
    if(ctx->SendObjInfoHandle==0xFFFFFFFF) {response=MTP_RESPONSE_INVALID_OBJECT_HANDLE;goto done;}
    if(header->operation==MTP_CONTAINER_TYPE_COMMAND) {
        if(!check_handle_access(ctx,NULL,ctx->SendObjInfoHandle,1,&response)) response=MTP_RESPONSE_NO_RESPONSE;
        goto done;
    }
    if(header->operation!=MTP_CONTAINER_TYPE_DATA) goto done;
    entry=get_entry_by_handle(ctx->fs_db,ctx->SendObjInfoHandle);
    if(!entry) {response=MTP_RESPONSE_INVALID_OBJECT_HANDLE;goto done;}
    if(check_handle_access(ctx,entry,0,1,&response)) goto done;
    if(ctx->SendObjInfoSize<0 || ctx->SendObjInfoOffset<0) goto done;
    expected=(uint64_t)ctx->SendObjInfoSize;
    if(*size<(int)sizeof(MTP_PACKET_HEADER) || header->length<sizeof(MTP_PACKET_HEADER)) goto done;
    if(header->length!=UINT32_MAX) {
        uint64_t container_size=header->length-sizeof(MTP_PACKET_HEADER);
        if(partial) {if(container_size>expected) goto done;expected=container_size;}
        else if(expected==UINT32_MAX) expected=container_size;
        else if(container_size!=expected) goto done;
    } else if(expected==UINT32_MAX) {
        /* Neither peer length is known: never invent successful completion. */
        response=MTP_RESPONSE_INCOMPLETE_TRANSFER;goto done;
    }
    initial=*size-sizeof(MTP_PACKET_HEADER);
    if((uint64_t)initial>expected || ctx->usb_rd_buffer_max_size<=0) goto done;
    path=build_full_path(ctx->fs_db,mtp_get_storage_root(ctx,entry->storage_id),entry);
    if(!path) goto done;
    if(set_storage_giduid(ctx,entry->storage_id)) {restore_giduid(ctx);goto done;}
    if(partial) fd=open(path,O_RDWR|O_LARGEFILE|O_NOFOLLOW);
    else {
        temporary=malloc(strlen(path)+32);
        if(temporary) {
            strcpy(temporary,path);slash=strrchr(temporary,'/');
            if(slash) strcpy(slash+1,".y2slay-mtp-XXXXXX");else strcpy(temporary,".y2slay-mtp-XXXXXX");
            fd=mkstemp(temporary);
        }
    }
    restore_giduid(ctx);
    if(fd<0) goto done;
    ctx->transferring_file_data=1;
    response=MTP_RESPONSE_INCOMPLETE_TRANSFER;
    if(lseek64(fd,partial?ctx->SendObjInfoOffset:0,SEEK_SET)<0) goto done;
    remaining=expected;
    if(initial && y2_write_all(fd,(unsigned char*)header+sizeof(MTP_PACKET_HEADER),(size_t)initial)) goto done;
    remaining-=initial;
    while(remaining && !ctx->cancel_req) {
        int request=remaining>(uint64_t)ctx->usb_rd_buffer_max_size?ctx->usb_rd_buffer_max_size:(int)remaining;
        int n=read_usb(ctx->usb_ctx,ctx->rdbuffer2,request);
        if(n<0 && errno==EINTR) continue;
        if(n<=0 || n>request) goto done;
        if(y2_write_all(fd,ctx->rdbuffer2,(size_t)n)) goto done;
        remaining-=n;
    }
    if(ctx->cancel_req || remaining) goto done;
    if(fstat(fd,&info) || (!partial && (uint64_t)info.st_size!=expected)) goto done;
    if(ctx->usb_cfg.val_umask>=0 && fchmod(fd,0777 & ~ctx->usb_cfg.val_umask)) goto done;
    if(fsync(fd)) goto done;
    if(close(fd)) {fd=-1;goto done;}fd=-1;
    if(!partial) {
        /* Publish only after a complete durable file. Keep the old destination
           untouched on receive, disk-full, cancel and synchronization failure. */
        if(rename(temporary,path)) goto done;
        published=1;
        slash=strrchr(temporary,'/');
        if(slash) {*slash=0;dirfd=open(temporary,O_RDONLY|O_DIRECTORY);}
        else dirfd=open(".",O_RDONLY|O_DIRECTORY);
        if(dirfd<0 || fsync(dirfd)) goto done;
    }
    entry->size=info.st_size;
    ctx->SendObjInfoSize=0;
    response=MTP_RESPONSE_OK;
 done:
    if(entry && path && response!=MTP_RESPONSE_OK) {
        struct stat actual;
        if(!lstat(path,&actual) && S_ISREG(actual.st_mode)) entry->size=actual.st_size;
    }
    if(fd>=0) close(fd);
    if(dirfd>=0) close(dirfd);
    if(temporary && !published) unlink(temporary);
    free(temporary);free(path);
    ctx->transferring_file_data=0;
    if(ctx->cancel_req) {ctx->cancel_req=0;response=MTP_RESPONSE_NO_RESPONSE;}
    pthread_mutex_unlock(&ctx->inotify_mutex);
    return response;
}
