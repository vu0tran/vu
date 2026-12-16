// POSIX integration for Mosaic. No shell commands, file deletion or routing here.
#include <dirent.h>
#include <sys/stat.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <poll.h>
#include <signal.h>
#include <fcntl.h>
#include <errno.h>
#include "ui.h"
static vu_str page(void) { return vu_str_from_c(mosaic_ui); }
static bool apple(void) {
#ifdef __APPLE__
    return true;
#else
    return false;
#endif
}
static vu_str canonical(const vu_str *s) {
    char *p=vu_cstr(s), *r=p?realpath(p,NULL):NULL;
    vu_str v=vu_str_from_c(r?r:"");
    free(r); free(p); return v;
}
// Use descriptor-relative stat, no link traversal. Keep only one directory open.
typedef struct { DIR *dir; struct stat st; int kind; } cursor;
static void finish_dir(void *h) {
    cursor *c=h; closedir(c->dir); free(c);
}
static bool begin_dir(const vu_str *path,void **out,vu_str *err) {
    char *p=vu_cstr(path);
    int fd=p?open(p,O_CLOEXEC|O_RDONLY|O_DIRECTORY|O_NOFOLLOW):-1;
    free(p);
    DIR *d=fd<0?NULL:fdopendir(fd);
    if(!d) { if(fd>=0) close(fd); *err=vu_errf("Cannot read folder"); return false; }
    cursor *c=calloc(1,sizeof(*c));
    if(!c) { closedir(d); *err=vu_errf("Insufficient memory"); return false; }
    c->dir=d; *out=c; return true;
}
static vu_str next_name(void *h) {
    cursor *c=h;
    for(;;) {
        errno=0;
        struct dirent *e=readdir(c->dir);
        if(!e) { c->kind=errno?-1:0; return (vu_str){0}; }
        if(!strcmp(e->d_name,".") || !strcmp(e->d_name,"..")) continue;
        if(fstatat(dirfd(c->dir),e->d_name,&c->st,AT_SYMLINK_NOFOLLOW)) c->kind=-1;
        else if(S_ISDIR(c->st.st_mode)) c->kind=1;
        else if(S_ISREG(c->st.st_mode)) c->kind=2;
        else continue;
        return vu_str_from_c(e->d_name);
    }
}
static int64_t entry_type(void *h) { return ((cursor*)h)->kind; }
static int64_t entry_size(void *h) { return ((cursor*)h)->st.st_size; }
static int64_t entry_dev(void *h) { return (int64_t)((cursor*)h)->st.st_dev; }
static int64_t entry_inode(void *h) { return (int64_t)((cursor*)h)->st.st_ino; }
static int64_t change_time(struct stat *st) {
#ifdef __APPLE__
    struct timespec t=st->st_ctimespec;
#else
    struct timespec t=st->st_ctim;
#endif
    return (int64_t)((uint64_t)t.tv_sec*1000000000u+t.tv_nsec);
}
static int64_t entry_time(void *h) { return change_time(&((cursor*)h)->st); }
static bool same_file(const vu_str *path,int64_t dev,int64_t ino,int64_t size,int64_t ct) {
    struct stat st;
    char *p=vu_cstr(path), *r=p?realpath(p,NULL):NULL;
    bool ok=r && !strcmp(p,r) && !lstat(p,&st) && S_ISREG(st.st_mode)
        && (int64_t)st.st_dev==dev && (int64_t)st.st_ino==ino
        && st.st_size==size && change_time(&st)==ct;
    free(p); free(r); return ok;
}
// Vu's net.listen binds all interfaces. Use an ephemeral IPv4 loopback socket instead.
typedef struct { int listener, peer, port; } local_server;
static void stop_local(void *h) {
    local_server *s=h;
    if(s->peer>=0) close(s->peer);
    close(s->listener); free(s);
}
static bool start_local(void **out,vu_str *err) {
    signal(SIGPIPE,SIG_IGN);
    int fd=socket(AF_INET,SOCK_STREAM,0);
    struct sockaddr_in a={0};
    a.sin_family=AF_INET; a.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    socklen_t len=sizeof(a);
    if(fd<0 || fcntl(fd,F_SETFD,FD_CLOEXEC)<0 || bind(fd,(struct sockaddr*)&a,len)
       || listen(fd,8) || getsockname(fd,(struct sockaddr*)&a,&len)) {
        if(fd>=0) close(fd);
        *err=vu_errf("Cannot start local viewer"); return false;
    }
    local_server *s=vu_malloc(sizeof(*s));
    *s=(local_server){fd,-1,ntohs(a.sin_port)}; *out=s; return true;
}
static int64_t local_port(void *h) { return ((local_server*)h)->port; }
static vu_str receive_head(void *h) {
    vu_oflush();
    local_server *s=h;
    if(s->peer>=0) { close(s->peer); s->peer=-1; }
    struct pollfd p={s->listener,POLLIN,0};
    if(poll(&p,1,2000)<=0) return (vu_str){0};
    int fd=s->peer=accept(s->listener,NULL,NULL);
    if(fd<0 || fcntl(fd,F_SETFD,FD_CLOEXEC)<0) return (vu_str){0};
    struct timeval tv={2,0};
    setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof(tv));
    setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&tv,sizeof(tv));
    char b[24576]; size_t n=0;
    while(n<sizeof(b)-1) {
        ssize_t k=recv(fd,b+n,sizeof(b)-1-n,0);
        if(k<=0 || memchr(b+n,0,k)) break;
        n+=k; b[n]=0;
        char *end=strstr(b,"\r\n\r\n");
        if(end) { *end=0; return vu_str_from_c(b); }
    }
    return (vu_str){0};
}
static void send_back(void *h,const vu_str *data) {
    local_server *s=h;
    for(int64_t pos=0;pos<data->len;) {
        ssize_t n=send(s->peer,data->data+pos,data->len-pos,0);
        if(n<=0) break;
        pos+=n;
    }
    close(s->peer); s->peer=-1;
}
// Do not allow two distinct byte names to appear as the same replacement text.
static bool valid_name(const vu_str *s) {
    for(size_t i=0;i<(size_t)s->len;) {
        size_t n=vu_utf8_len(s->data+i,(size_t)s->len-i);
        if(!n) return false;
        i+=n;
    }
    return true;
}

// Call Foundation directly so the file operation inherits Mosaic's permissions.
// Resolve Objective-C dynamically to allow a plain C build without framework headers.
#ifdef __APPLE__
#include <dlfcn.h>
#endif
static bool mac_trash(const vu_str *path) {
#ifdef __APPLE__
    static void *lib;
    if(!lib) lib=dlopen("/System/Library/Frameworks/Foundation.framework/Foundation",RTLD_NOW|RTLD_GLOBAL);
    if(!lib) return false;
    void *(*cls)(const char*)=dlsym(RTLD_DEFAULT,"objc_getClass");
    void *(*sel)(const char*)=dlsym(RTLD_DEFAULT,"sel_registerName");
    void *send=dlsym(RTLD_DEFAULT,"objc_msgSend");
    if(!cls || !sel || !send) return false;
    void *(*get)(void*,void*)=send;
    void *(*makeURL)(void*,void*,const char*,signed char,void*)=send;
    signed char (*trash)(void*,void*,void*,void**,void**)=send;
    void (*drain)(void*,void*)=send;
    char *p=vu_cstr(path);
    if(!p) return false;
    void *pool=get(cls("NSAutoreleasePool"),sel("new"));
    void *manager=get(cls("NSFileManager"),sel("defaultManager"));
    void *url=makeURL(cls("NSURL"),sel("fileURLWithFileSystemRepresentation:isDirectory:relativeToURL:"),p,0,NULL);
    bool ok=url && manager && trash(manager,sel("trashItemAtURL:resultingItemURL:error:"),url,NULL,NULL);
    drain(pool,sel("drain"));
    free(p); return ok;
#else
    (void)path; return false;
#endif
}
