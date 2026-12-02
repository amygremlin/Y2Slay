/* Narrow MTP transport for DeveloperLink. No deletion, formatting or shell. */
#include <libmtp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <sys/stat.h>

static int valid(const char *s, int put) {
    const char *prefix = put ? "request-" : "result-";
    if (!put && !strcmp(s, "session.json")) return 1;
    size_t n = strlen(prefix);
    if (strlen(s) != n + 32 + 1 + 32 + 5 || strncmp(s,prefix,n)) return 0;
    for (size_t i=0;i<65;i++) {
        char c=s[n+i];
        if (i==32) { if(c!='-') return 0; }
        else if (!((c>='0'&&c<='9')||(c>='a'&&c<='f'))) return 0;
    }
    return !strcmp(s+n+65,".json");
}
/* Return number of matching entries, and destroy every list node. */
static int lookup(LIBMTP_mtpdevice_t *d,uint32_t storage,uint32_t parent,
                  const char *name,int folder,uint32_t *id,uint64_t *size) {
    LIBMTP_file_t *f=LIBMTP_Get_Files_And_Folders(d,storage,parent);
    int matches=0;
    while(f) {
        LIBMTP_file_t *next=f->next;
        if(f->filename && !strcmp(f->filename,name) &&
            (f->filetype==LIBMTP_FILETYPE_FOLDER)==folder) {
            matches++; *id=f->item_id; if(size) *size=f->filesize;
        }
        f->next=NULL; LIBMTP_destroy_file_t(f); f=next;
    }
    if (LIBMTP_Get_Errorstack(d)) { LIBMTP_Clear_Errorstack(d); return -1; }
    return matches;
}
int main(int argc,char **argv) {
    int put=argc==4 && !strcmp(argv[1],"put");
    if(argc!=4 || (!put && strcmp(argv[1],"get")) || !valid(argv[2],put)) {
        fprintf(stderr,"Usage: y2mtp get|put REMOTE_JSON LOCAL_FILE\n");return 2;
    }
    LIBMTP_Init(); LIBMTP_raw_device_t *raw=NULL; int count=0;
    if(LIBMTP_Detect_Raw_Devices(&raw,&count)!=LIBMTP_ERROR_NONE || count!=1) {
        free(raw); fprintf(stderr,"Connect only the RG280V in MTP mode; quit OpenMTP.\n");return 3;
    }
    LIBMTP_mtpdevice_t *d=LIBMTP_Open_Raw_Device_Uncached(&raw[0]);free(raw);
    if(!d) {fprintf(stderr,"Cannot open MTP device.\n");return 3;}
    int rc=3, found=0; uint32_t storage=0, box=0;
    if(LIBMTP_Get_Storage(d,LIBMTP_STORAGE_SORTBY_NOTSORTED)!=0) goto done;
    for(LIBMTP_devicestorage_t *s=d->storage;s;s=s->next) {
        uint32_t y=0,b=0;
        int n=lookup(d,s->id,LIBMTP_FILES_AND_FOLDERS_ROOT,"Y2slay",1,&y,NULL);
        if(n<0 || n>1) goto done;
        if(n==1) {
            n=lookup(d,s->id,y,"DeveloperLink",1,&b,NULL);
            if(n<0 || n>1) goto done;
            if(n==1) {found++;storage=s->id;box=b;}
        }
    }
    if(found!=1) {fprintf(stderr,"DeveloperLink folder not uniquely visible. Open Developer Link on console.\n");goto done;}
    uint32_t id=0; uint64_t size=0;
    int n=lookup(d,storage,box,argv[2],0,&id,&size);
    if(n<0 || n>1) goto done;
    if(put) {
        struct stat st;
        if(n!=0 || stat(argv[3],&st)!=0 || !S_ISREG(st.st_mode) || st.st_size<1 || st.st_size>2048) goto done;
        LIBMTP_file_t *f=LIBMTP_new_file_t();
        if(!f) goto done;
        f->filename=strdup(argv[2]); f->parent_id=box; f->storage_id=storage;
        f->filesize=(uint64_t)st.st_size; f->filetype=LIBMTP_FILETYPE_UNKNOWN;
        if(f->filename && LIBMTP_Send_File_From_File(d,argv[3],f,NULL,NULL)==0) rc=0;
        LIBMTP_destroy_file_t(f);
    } else {
        if(n==0) {rc=4;goto done;} /* caller can retry missing result */
        if(size>4*1024*1024) goto done;
        if(LIBMTP_Get_File_To_File(d,id,argv[3],NULL,NULL)==0) rc=0;
    }
 done:
    if(rc==3) {LIBMTP_Dump_Errorstack(d);fprintf(stderr,"MTP transfer failed or path ambiguous.\n");}
    LIBMTP_Release_Device(d);return rc;
}
