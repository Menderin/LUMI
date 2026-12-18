#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <limits.h>

namespace lumi {
inline int sign(int n) { return (n>0)-(n<0); }
inline uint16_t crc16(const char* p) {
  uint16_t c=0xffff;
  while (*p) { c^=uint16_t(uint8_t(*p++))<<8;
    for (int i=0;i<8;i++) c=(c&0x8000)?uint16_t((c<<1)^0x1021):uint16_t(c<<1); }
  return c;
}
struct Side {
  int target=0, applied=0, direction=0;
  uint32_t off=0;
  void zero(uint32_t now) { if (applied) off=now; applied=0; target=0; }
  void step(uint32_t now, uint32_t dt) {
    if (!target) { zero(now); return; }
    if (applied && sign(target)!=sign(applied)) { applied=0; off=now; }
    if (!applied && direction && sign(target)!=direction && uint32_t(now-off)<200) return;
    direction=sign(target);
    int a=abs(applied), t=abs(target);
    if (t<a) a=t; else { a+=int(dt)*3; if(a>t) a=t; }
    applied=direction*a;
  }
};
struct Core {
  uint32_t boot, seq=0, deadline=0, last=0, tick_at=0;
  bool armed=false;
  int limit;
  const char* fault="arranque";
  Side left, right;
  explicit Core(uint32_t id, int max_duty=600):boot(id),limit(max_duty) {}
  void stop(uint32_t now,const char* why) {
    armed=false; left.zero(now); right.zero(now); fault=why;
  }
  void tick(uint32_t now) {
    uint32_t dt=uint32_t(now-tick_at); tick_at=now; if(dt>50) dt=50;
    if (armed && (uint32_t(now-last)>=250 || int32_t(deadline-now)<=0)) stop(now,"caducidad");
    if (armed) { left.step(now,dt); right.step(now,dt); }
  }
  bool accept(char* line,uint32_t now) {
    char* end=strrchr(line,' ');
    if(!end || strlen(end+1)!=4) { stop(now,"trama"); return false; }
    char* ep=nullptr; unsigned long crc=strtoul(end+1,&ep,16);
    if(!ep || *ep || crc>65535) { stop(now,"crc"); return false; }
    *end=0;
    if(crc16(line)!=crc) { stop(now,"crc"); return false; }
    char* tok[8]; unsigned n=0; char* save=nullptr;
    for(char* t=strtok_r(line," ",&save);t;t=strtok_r(nullptr," ",&save)) {
      if(n>=8) { stop(now,"campos"); return false; } tok[n++]=t;
    }
    if(n!=7 || strcmp(tok[0],"L2")) { stop(now,"version"); return false; }
    uint32_t u[4];
    for(int i=0;i<4;i++) {
      if(!*tok[i+1] || strlen(tok[i+1])>10) { stop(now,"numero"); return false; }
      uint64_t v=0;
      for(char* p=tok[i+1];*p;p++) { if(*p<'0'||*p>'9') { stop(now,"numero"); return false; }
        v=v*10+unsigned(*p-'0'); if(v>0xffffffffULL) { stop(now,"numero"); return false; } }
      u[i]=uint32_t(v);
    }
    long duties[2];
    for(int i=0;i<2;i++) {
      char* t=tok[i+5]; if(strlen(t)>5 || !*t) { stop(now,"duty"); return false; }
      char* p=t; if(*p=='-') p++; if(!*p) { stop(now,"duty"); return false; }
      for(char* q=p;*q;q++) if(*q<'0'||*q>'9') { stop(now,"duty"); return false; }
      duties[i]=strtol(t,nullptr,10);
      if(duties[i]<-limit || duties[i]>limit) { stop(now,"limite"); return false; }
    }
    if(u[0]!=boot || u[1]<=seq) { stop(now,"sesion_secuencia"); return false; }
    if(u[3]>2 || (u[3]!=2 && (duties[0]||duties[1]))) { stop(now,"modo"); return false; }
    int32_t remaining=int32_t(u[2]-now);
    if(remaining<=0 || remaining>250) { stop(now,"plazo"); return false; }
    seq=u[1];
    if(u[3]==0) { stop(now,"parada"); return true; }
    if(u[3]==1) { left.zero(now); right.zero(now); armed=true; }
    else if(!armed) { stop(now,"sin_rearme"); return false; }
    left.target=int(duties[0]); right.target=int(duties[1]);
    deadline=u[2]; last=now; fault="none"; return true;
  }
};
}
