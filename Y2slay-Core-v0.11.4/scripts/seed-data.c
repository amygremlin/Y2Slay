/* Seed regular files into an offline ext filesystem, never a mounted device. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <dirent.h>
#include <errno.h>
#include <ext2fs/ext2fs.h>
#include <com_err.h>
static ext2_filsys fs;
static unsigned files,dirs;
static void ck(errcode_t e,const char *s){if(e){fprintf(stderr,"%s: %s (%ld)\n",s,error_message(e),(long)e);exit(1);}}
static void fail(const char *s){fprintf(stderr,"%s\n",s);exit(1);}
static void meta(ext2_ino_t ino,int mode){struct ext2_inode in;ck(ext2fs_read_inode(fs,ino,&in),"read metadata");in.i_uid=1000;in.i_gid=100;in.i_mode=(in.i_mode&~07777)|(mode&0777);ck(ext2fs_write_inode(fs,ino,&in),"write metadata");}
static void walk(const char *path,ext2_ino_t parent,const char *name,int verify){struct stat st; if(lstat(path,&st))fail("lstat failed");ext2_ino_t ino=0;errcode_t e=ext2fs_lookup(fs,parent,name,strlen(name),NULL,&ino);int exists=e==0;if(e && e!=EXT2_ET_FILE_NOT_FOUND)ck(e,"lookup");
 if(S_ISDIR(st.st_mode)){if(!exists){if(verify)fail("missing directory");e=ext2fs_mkdir(fs,parent,0,name);if(e==EXT2_ET_DIR_NO_SPACE){ck(ext2fs_expand_dir(fs,parent),"expand parent");e=ext2fs_mkdir(fs,parent,0,name);}ck(e,"mkdir");ck(ext2fs_lookup(fs,parent,name,strlen(name),NULL,&ino),"lookup created dir");meta(ino,0755);}struct ext2_inode in;ck(ext2fs_read_inode(fs,ino,&in),"dir inode");if(!LINUX_S_ISDIR(in.i_mode)||in.i_uid!=1000||in.i_gid!=100)fail("wrong directory type/owner");DIR*d=opendir(path);if(!d)fail("opendir");struct dirent *de;while((de=readdir(d))){if(!strcmp(de->d_name,".")||!strcmp(de->d_name,".."))continue;char *next=NULL;if(asprintf(&next,"%s/%s",path,de->d_name)<0)fail("alloc");walk(next,ino,de->d_name,verify);free(next);}closedir(d);dirs++;return;}
 if(!S_ISREG(st.st_mode))fail("only regular files allowed");
 if(!verify){if(exists)fail("refusing overwrite of existing data");struct ext2_inode in={0};ck(ext2fs_new_inode(fs,parent,LINUX_S_IFREG|0644,0,&ino),"new inode");in.i_mode=LINUX_S_IFREG|(st.st_mode&0777);in.i_uid=1000;in.i_gid=100;in.i_links_count=1;in.i_atime=in.i_mtime=in.i_ctime=st.st_mtime;ext2fs_inode_alloc_stats2(fs,ino,1,0);ck(ext2fs_write_new_inode(fs,ino,&in),"write inode");e=ext2fs_link(fs,parent,name,ino,EXT2_FT_REG_FILE);if(e==EXT2_ET_DIR_NO_SPACE){ck(ext2fs_expand_dir(fs,parent),"expand parent");e=ext2fs_link(fs,parent,name,ino,EXT2_FT_REG_FILE);}ck(e,"link");}else if(!exists)fail("missing seeded file");
 struct ext2_inode in;ck(ext2fs_read_inode(fs,ino,&in),"file metadata");if(!LINUX_S_ISREG(in.i_mode)||in.i_uid!=1000||in.i_gid!=100)fail("wrong file metadata");if(verify && EXT2_I_SIZE(&in)!=(unsigned long long)st.st_size)fail("size mismatch");
 FILE *f=fopen(path,"rb");if(!f)fail("open source");ext2_file_t out;ck(ext2fs_file_open(fs,ino,verify?0:EXT2_FILE_WRITE,&out),"open image file");char b[65536],c[65536];size_t n;while((n=fread(b,1,sizeof b,f))){unsigned done=0;if(verify){ck(ext2fs_file_read(out,c,n,&done),"readback");if(done!=n||memcmp(b,c,n))fail("readback mismatch");}else{ck(ext2fs_file_write(out,b,n,&done),"write");if(done!=n)fail("short write");}}if(ferror(f))fail("source read");fclose(f);ck(ext2fs_file_close(out),"close file");files++;}
int main(int argc,char**argv){if(argc!=4)fail("usage: seed-data data.ext4 stage/Y2slay write|verify");int verify=!strcmp(argv[3],"verify");if(!verify&&strcmp(argv[3],"write"))fail("invalid mode");struct stat st;if(lstat(argv[1],&st)||!S_ISREG(st.st_mode))fail("regular image only");initialize_ext2_error_table();ck(ext2fs_open(argv[1],verify?0:EXT2_FLAG_RW,0,0,unix_io_manager,&fs),"open ext image");if(!verify)ck(ext2fs_read_bitmaps(fs),"read bitmaps");ext2_ino_t parent;ck(ext2fs_namei(fs,2,2,"/local/home",&parent),"find home");walk(argv[2],parent,"Y2slay",verify);ck(ext2fs_close(fs),"close fs");printf("%s %u files in %u directories\n",verify?"Verified":"Seeded",files,dirs);return 0;}
