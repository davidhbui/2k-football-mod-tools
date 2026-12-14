#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "mspack.h"
#include "lzx.h"
struct mem { unsigned char *buf; size_t len, pos; };
static struct mspack_file *mopen(struct mspack_system *s, const char *f, int m){ return (struct mspack_file*)f; }
static void mclose(struct mspack_file *f){}
static int mread(struct mspack_file *f, void *b, int n){ struct mem *m=(struct mem*)f; size_t r=m->len-m->pos; if((size_t)n<r) r=n; memcpy(b,m->buf+m->pos,r); m->pos+=r; return (int)r; }
static int mwrite(struct mspack_file *f, void *b, int n){ struct mem *m=(struct mem*)f; if(m->pos+n>m->len) n=(int)(m->len-m->pos); memcpy(m->buf+m->pos,b,n); m->pos+=n; return n; }
static int mseek(struct mspack_file *f, off_t o, int mode){ return 0; }
static off_t mtell(struct mspack_file *f){ return ((struct mem*)f)->pos; }
static void mmsg(struct mspack_file *f, const char *fmt, ...){}
static void *malloc_(struct mspack_system *s, size_t n){ return malloc(n); }
static void free_(void *p){ free(p); }
static void copy_(void *a, void *b, size_t n){ memmove(b,a,n); }
int main(int argc, char **argv){
  FILE *fi=fopen(argv[1],"rb"); fseek(fi,0,SEEK_END); long n=ftell(fi); fseek(fi,0,SEEK_SET);
  struct mem in={malloc(n),n,0}; fread(in.buf,1,n,fi); fclose(fi);
  size_t outlen=strtoul(argv[3],0,0); int wbits=atoi(argv[4]);
  struct mem out={calloc(1,outlen),outlen,0};
  struct mspack_system sys={mopen,mclose,mread,mwrite,mseek,mtell,mmsg,malloc_,free_,copy_,NULL};
  struct lzxd_stream *lz=lzxd_init(&sys,(struct mspack_file*)&in,(struct mspack_file*)&out,wbits,0,0x8000,(off_t)outlen,0);
  if(!lz){printf("init fail\n");return 1;}
  int r=lzxd_decompress(lz,(off_t)outlen); printf("result %d out %zu\n",r,out.pos);
  FILE *fo=fopen(argv[2],"wb"); fwrite(out.buf,1,outlen,fo); fclose(fo); return r;
}
