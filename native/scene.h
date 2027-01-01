#include <math.h>
#include <stdint.h>
#include <string.h>
uint16_t atlas[63][160][240],surface[160][240];
int biome=-1,animFrame,enabledScene=1;
// Data addresses. The defaults are the PT-BR translation. The original rev 1
// has the same tables 0x120b8 bytes earlier and the map header 0x1c earlier.
unsigned headerWord=0x36e18/4,tableShift=0x120b8,palletLayout=0x082ef5e8;
static bool looksReady;   // character list of actors.h, rebuilt for each ROM
static void findTables(const unsigned char* rom){
 uint32_t p;
 memcpy(&p,rom+0x360cb4,4);
 uint32_t w=0;
 if(p>=0x082d0000&&p<0x08380000)memcpy(&w,rom+(p&0xffffff),4);
 if(w&&w<200)return;
 headerWord=0x36dfc/4;palletLayout-=tableShift;tableShift=0;
}
static int detect(const unsigned char* v,const uint32_t* ram){
 unsigned h=0;
 for(int i=0;i<1024;i++)h=31*h+v[0xd000+i];
 static const struct {uint32_t layout; int id;} locations[]={
#include "locations.h"
 };
 const int i=headerWord;
 int place=-1;
 for(unsigned n=0;n<sizeof locations/sizeof locations[0];n++)
  if(locations[n].layout==ram[i]+0x120b8-tableShift){place=locations[n].id;break;}
 unsigned type=ram[i+5]>>24;
 int outdoors=type>=1&&type<=3;
 switch(h){
 case 0x71a8345c:case 0x1c7303c:return place>=0?place:1;
 case 0xcd6c55d3:case 0x5ca84225:return place>=0?place:3;
 case 0xa389e0d0:case 0x6ded02bc:case 0x8c158da7:return place==28||place==44||place==47||place==52||(place>=55&&place<=61)?place:2;
 case 0x1b75175e:return place==36||place==42||place==43||place==47?place:4;
 case 0xa8e03ac2:return place>=0?place:outdoors?1:5;
 default:return -1;
 }
}
static void paintScene(int b,int tick){
 memcpy(surface,atlas[b],sizeof surface);
 float t=tick*.052f;
 if(b<2||b==25||b==30||b==31||b==32||b==33||b==38||b==45||b==46){
  unsigned seed=4357;
  for(int i=0;i<235;i++){
   seed=seed*1664525u+1013904223u;
   int x=6+(seed>>16)%228,y=54+i*70/235;
   int height=2+(y-54)/18+(seed%2);
   float wind=sinf(t+x*.046f+y*.08f)*2.4f+sinf(t*1.8f+x*.07f);
   for(int j=-1;j<2;j++)for(int k=0;k<height;k++){
    float a=(float)k/height;
    int u=x+j+(int)(a*a*(wind+j*2));
    if((unsigned)u<240)surface[y-k][u]=k==height-1?0xbeeF:(seed&2?0x7d88:0x5567);
   }
  }
  for(int i=0;i<16;i++){
   int x=(i*53+tick/4)%240,y=(int)(28+24*sinf(t*.65f+i*4));
   surface[y][x]=0xffd3;
  }
 }else if(b==2||b==4||b==7||b==44||b==47||(b>=55&&b<=61)){
  for(int y=b==7?71:b>=55?57:44;y<(b==4?54:122);y++){
   int dx=(int)(2.7f*sinf(y*.61f+t)+1.3f*sinf(y*.23f-t));
   for(int x=4;x<236;x++)surface[y][x]=atlas[b][y][x+dx];
  }
 }
}
