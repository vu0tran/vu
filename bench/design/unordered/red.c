#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
/* K independent accumulators, combined pairwise (s[k] += s[k+w/2]) at the end, tail sequentially */
#define COMBINE(K) for(int w=K;w>1;w/=2)for(int k=0;k<w/2;k++)s[k]=s[k]+s[k+w/2];
#define K_SUM(K) __attribute__((noinline)) static double sum##K(const double*a,int64_t n){double s[K]={0};int64_t i=0;for(;i+K<=n;i+=K)for(int k=0;k<K;k++)s[k]+=a[i+k];COMBINE(K) double r=s[0];for(;i<n;i++)r+=a[i];return r;}
#define K_DOT(K) __attribute__((noinline)) static double dot##K(const double*a,const double*b,int64_t n){double s[K]={0};int64_t i=0;for(;i+K<=n;i+=K)for(int k=0;k<K;k++)s[k]+=a[i+k]*b[i+k];COMBINE(K) double r=s[0];for(;i<n;i++)r+=a[i]*b[i];return r;}
#define K_SSQ(K) __attribute__((noinline)) static double ssq##K(const double*a,int64_t n){double s[K]={0};int64_t i=0;for(;i+K<=n;i+=K)for(int k=0;k<K;k++)s[k]+=a[i+k]*a[i+k];COMBINE(K) double r=s[0];for(;i<n;i++)r+=a[i]*a[i];return r;}
K_SUM(1) K_SUM(4) K_SUM(8) K_SUM(16)
K_DOT(1) K_DOT(4) K_DOT(8) K_DOT(16)
K_SSQ(1) K_SSQ(4) K_SSQ(8) K_SSQ(16)
int main(int argc,char**argv){
  int64_t n=atoll(argv[1]); int reps=atoi(argv[2]); const char*which=argv[3]; int K=atoi(argv[4]);
  double*a=malloc(n*8),*b=malloc(n*8); uint64_t x=88172645463325252ull;
  for(int64_t i=0;i<n;i++){x^=x<<13;x^=x>>7;x^=x<<17;a[i]=(double)(x>>11)/9007199254740992.0-0.5;x^=x<<13;x^=x>>7;x^=x<<17;b[i]=(double)(x>>11)/9007199254740992.0-0.5;}
  double acc=0,t0=now();
  for(int r=0;r<reps;r++){ a[r%n]+=1e-9;
    if(!strcmp(which,"sum")) acc+= K==1?sum1(a,n):K==4?sum4(a,n):K==8?sum8(a,n):sum16(a,n);
    else if(!strcmp(which,"dot")) acc+= K==1?dot1(a,b,n):K==4?dot4(a,b,n):K==8?dot8(a,b,n):dot16(a,b,n);
    else acc+= K==1?ssq1(a,n):K==4?ssq4(a,n):K==8?ssq8(a,n):ssq16(a,n);}
  fprintf(stderr,"%s K=%d %.3f s\n",which,K,now()-t0); printf("%.17g\n",acc); }
