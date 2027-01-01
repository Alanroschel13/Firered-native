#include <math.h>
#include <stdint.h>
#include <string.h>
uint16_t atlas[15][160][240],surface[160][240];
int biome=-1,animFrame,enabledScene=1;
static int detect(const unsigned char* v,const uint32_t* ram){
 unsigned h=0;
 for(int i=0;i<1024;i++)h=31*h+v[0xd000+i];
 int place=-1,outdoors=0;
 const int i=0x36e18/4; // gMapHeader verified on this PT-BR build
 {
  switch(ram[i]){
   case 0x08310594:place=0;break;
   case 0x082e9454:place=6;break;
   case 0x082e80ac:place=7;break;
   case 0x082e8f50:place=8;break;
   case 0x082e8498:place=9;break;
   case 0x082e8b2c:place=10;break;
   case 0x082e9d6c:place=11;break;
   case 0x082ea3f0:place=12;break;
   case 0x082ea7d4:place=13;break;
   case 0x082e7790:place=14;break;
  }
  if((ram[i]>>24)==8&&(ram[i+1]>>24)==8&&(ram[i+2]>>24)==8&&
     (ram[i+5]>>24)==3&&(ram[i+4]>>16)<600)outdoors=1;
 }
 switch(h){
 case 0x71a8345c:case 0x1c7303c:return place>=0?place:1;
 case 0xcd6c55d3:case 0x5ca84225:return 3;
 case 0xa389e0d0:case 0x6ded02bc:case 0x8c158da7:return 2;
 case 0x1b75175e:return 4;
 case 0xa8e03ac2:return place>=0?place:outdoors?1:5;
 default:return -1;
 }
}
static void paintScene(int b,int tick){
 memcpy(surface,atlas[b],sizeof surface);
 float t=tick*.052f;
 if(b<2){
  unsigned seed=4357;
  for(int i=0;i<470;i++){
   seed=seed*1664525u+1013904223u;
   int x=6+(seed>>16)%228,y=49+i*70/470;
   int height=2+(y-49)/18+(seed%3);
   float wind=sinf(t+x*.046f+y*.08f)*2.4f+sinf(t*1.8f+x*.07f);
   for(int j=-1;j<2;j++)for(int k=0;k<height;k++){
    float a=(float)k/height;
    int u=x+j+(int)(a*a*(wind+j*2));
    if((unsigned)u<240)surface[y-k][u]=k==height-1?0xbee9:(seed&2?0x6565:0x4485);
   }
  }
  for(int i=0;i<16;i++){
   int x=(i*53+tick/4)%240,y=(int)(28+24*sinf(t*.65f+i*4));
   surface[y][x]=0xffd3;
  }
 }else if(b==2||b==4||b==7){
  for(int y=b==7?71:44;y<(b==4?54:122);y++){
   int dx=(int)(2.7f*sinf(y*.61f+t)+1.3f*sinf(y*.23f-t));
   for(int x=4;x<236;x++)surface[y][x]=atlas[b][y][x+dx];
  }
 }
}
