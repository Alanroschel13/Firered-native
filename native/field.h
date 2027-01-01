// Field compositor for BPRE rev 1. Operates on a completed frame only.
// The ROM, palettes, original video, OAM and save-state buffers stay untouched.
#define FIELD_W 960
#define FIELD_H 640
static uint32_t fieldTown[1145][1374], fieldMaterials[1254][1254];
// Hand-shaped foliage, rendered at field resolution. Four wind poses.
// Transparent pixels retain the mint ground texture underneath.
static uint32_t grassTuft[4][64][64];
static void initTufts(void){
 for(int phase=0;phase<4;phase++){
  int sway=(int[]){-2,0,2,0}[phase];
  for(int row=0;row<3;row++)for(int bunch=0;bunch<2;bunch++){
   int x=13+31*bunch+(row&1)*5,y=29+15*row;
   for(int blade=-2;blade<=2;blade++){
    int height=25-4*abs(blade)+(bunch+blade+row+4)%4;
    for(int i=0;i<height;i++){
     int center=x+blade*2+(blade*4+sway)*i*i/(height*height);
     int width=1+4*(height-i)/height;
     for(int j=-width;j<=width;j++){
      if((unsigned)(center+j)>=64)continue;
      uint32_t color= j==-width||j==width?0xff336526:
          i>height-5?0xff77dcbb:j<0?0xff52af76:i<7?0xff397734:0xff44964d;
      grassTuft[phase][y-i][center+j]=color;
     }
    }
   }
  }
 }
}
static bool fieldLoaded;
JNIEXPORT void JNICALL Java_br_firered_Campaign_fieldArt(JNIEnv* e,jclass c,jintArray data,jboolean town){
 int n=town?1374*1145:1254*1254;
 if((*e)->GetArrayLength(e,data)!=n)return;
 (*e)->GetIntArrayRegion(e,data,0,n,town?(jint*)fieldTown:(jint*)fieldMaterials);
 if(!town){initTufts();fieldLoaded=true;}
}
static int fieldIndex(const uint8_t* v,int t,int x,int y){
 if(t&1024)x^=7;
 if(t&2048)y^=7;
 int p=v[(t&1023)*32+(y&7)*4+(x&7)/2]>>(4*(x&1))&15;
 return p?((t>>12)*16+p):0;
}
static int fieldChannel(int v){return v<0?0:v>255?255:v;}
static uint32_t fieldColor(int r,int g,int b){
 return 0xff000000u|(fieldChannel(b)<<16)|(fieldChannel(g)<<8)|fieldChannel(r);
}
static uint32_t fieldRGB(int col){
 return fieldColor((col>>11)*255/31,((col>>5)&63)*255/63,(col&31)*255/31);
}
static uint32_t fieldSample(int x,int y){
 int u=x*1374/1536,v=y*1145/1280;
 if(u>=621&&u<701&&v>=450&&v<550)v-=110;
 uint32_t p=fieldTown[v][u];
 return fieldColor(p>>16&255,p>>8&255,p&255);
}
// Locate Pallet's scrolling 16x16 ring buffer by voting on its landmarks.
// Common ground tiles cannot identify the camera on their own.
static int fieldOrigin(const uint16_t* v,const uint8_t* rom,int sx,int sy){
 int score[24*20]={0},best=0,origin=-1;
 unsigned map=readPair(rom+0x2ef5f4)+(rom[0x2ef5f6]<<16);
 unsigned table=readPair(rom+0x2e6be0)+(rom[0x2e6be2]<<16);
 if(map>0x1000000-960||table>0x1000000-6144)return -1;
 for(int i=0;i<480;i++){
  int id=(readPair(rom+map+i*2)&1023)-640;
  if(id<0||id==0x16||id==0xe||id==0x2e||id==0x17)continue;
  const uint8_t *t=rom+table+id*16;
  for(int j=0;j<256;j++){
   int o=(j>>4)*64+(j&15)*2;
   if(v[0x7800+o]!=readPair(t)||v[0x7801+o]!=readPair(t+2))continue;
   if((v[0x7000+o]|v[0x7400+o])!=readPair(t+8))continue;
   int x=(i%24)-(((j&15)-(sx>>4))&15);
   int y=(i/24)-(((j>>4)-(sy>>4))&15);
   if(x< -7||x>16||y< -5||y>14)continue;
   int k=(y+5)*24+x+7;
   if(++score[k]>best){best=score[k];origin=k;}
  }
 }
 return best>=6?origin:-1;
}
// Match both halves of a metatile. Do not infer walkability from the art.
static int fieldTerrain(const uint16_t* v,int o,const uint8_t* table,int outdoor){
 static const unsigned char general[]={1,8,9,16,17,4,13,20,21,22,23,28,29,30,31,36,37,38,39};
 static const unsigned char inside[]={1,9};
 int layer=v[0x7800+o]==0x3014?0x7000:0x7800;
 for(int n=0;n<(outdoor?(int)sizeof general:2);n++){
  int id=outdoor?general[n]:inside[n];
  const uint8_t *t=table+id*16;
  if(v[layer+o]!=readPair(t))continue;
  int j;
  for(j=0;j<4;j++){
   int k=o+(j&1)+(j>>1)*32;
   int top=v[0x7400+k]|(layer==0x7800?v[0x7000+k]:0);
   if(v[layer+k]!=readPair(t+2*j)||top!=readPair(t+8+2*j))break;
  }
  if(j==4)return outdoor?id:512;
 }
 if(outdoor&&v[layer+o]==0x41a0&&v[layer+o+1]==0x41a1&&
    v[layer+o+32]==0x41a2&&v[layer+o+33]==0x41a3)return 513;
 return 0;
}
static uint32_t fieldGround(int id,int u,int w){
 if(id>=20&&id<=39){
  // Reuse paired tree quadrants from the approved north and side borders.
  int col=(id==22||id==30)?22:(id==21||id==29)?23:(id&1);
  if(id>=36)return fieldSample((4+(id&1))*64+(u&63),64+(w&63));
  return fieldSample(col*64+(u&63),(id<28?3:2)*64+(w&63));
 }
 if(id==4)return fieldSample(5*64+(u&63),12*64+(w&63));
 if(id==13){
  int pose=(animFrame/12+(u>>6)+(w>>6))&3;
  uint32_t leaf=grassTuft[pose][w&63][u&63];
  if(leaf)return leaf;
 }
 if(id==513)u+=animFrame/3;
 int mat=id==512?2:id==513?1:0;
 int a=(u&511)+50+(mat&1)*627;
 int b=(w&511)+50+(mat>>1)*627;
 uint32_t rgb=fieldMaterials[b][a];
 return fieldColor(rgb>>16&255,rgb>>8&255,rgb&255);
}
static int fieldHero(struct GBA* g,const uint8_t* v,const uint8_t* rom,uint8_t* erase){
 for(int j=0;j<128;j++){
  const uint16_t* o=g->video.oam.raw+4*j;
  if(o[0]!=0x8038||(o[1]&0xefff)!=0x8070||(o[2]&1023)>1016)continue;
  const uint8_t* shape=v+65536+32*(o[2]&1023);
  for(int i=0;i<9;i++){
   if(memcmp(shape,rom+0x36dc90+i*256,256))continue;
   int count=0,clip=32;
   for(int y=0;y<32;y++)for(int x=0;x<16;x++){
    int u=(o[1]&4096)?15-x:x;
    int p=(shape[(y/8*2+u/8)*32+y%8*4+u%8/2]>>(4*(u&1)))&15;
    if(!p)continue;
    int k=(56+y)*240+112+x;
    if(frame565[k]!=mColorFrom555(g->video.palette[256+(o[2]>>12)*16+p])){
     if(y<21)return 0;
     if(y<clip)clip=y;
     continue;
    }
    erase[k]=1;count++;
   }
   if(count>50)return i+1+((o[1]&4096)?16:0)+((32-clip)<<6);
   return 0;
  }
 }
 return 0;
}
JNIEXPORT jint JNICALL Java_br_firered_Campaign_fieldFrame(JNIEnv* e,jclass c,jobject buffer){
 if(!core||!fieldLoaded||biome>=0)return -1;
 struct GBA* g=core->board;
 const uint16_t* io=g->memory.io;
 if((io[0]&0x1ec7)!=0x1e40||(io[5]&0xffbf)!=0x1d01||(io[6]&0xffbf)!=0x1c02||
    (io[7]&0xffbf)!=0x1e03||io[10]!=io[12]||io[11]!=io[13]||
    io[10]!=io[14]||io[11]!=io[15])return -1;
 if((*e)->GetDirectBufferCapacity(e,buffer)<FIELD_W*FIELD_H*4)return -1;
 uint32_t *dst=(*e)->GetDirectBufferAddress(e,buffer);
 if(!dst)return -1;
 const uint16_t* v=g->video.vram;
 const uint8_t* bytes=(const uint8_t*)v,*rom=(const uint8_t*)g->memory.rom;
 if(!rom)return -1;
 int sx=io[10]&255,sy=io[11]&255;
 unsigned layout=g->memory.wram[0x36e18/4];
 if(layout<0x082e0000||layout>=0x08370000)return -1;
 unsigned primary=0;
 memcpy(&primary,rom+(layout&0xffffff)+16,4);
 if(primary!=0x082e6bbc&&primary!=0x082e6cdc)return -1;
 const uint8_t *ptr=rom+(primary&0xffffff)+12;
 unsigned table=readPair(ptr)+(ptr[2]<<16);
 if(table>0x1000000-640*16)return -1;
 int ground[256];
 for(int i=0;i<256;i++)
  ground[i]=fieldTerrain(v,(i>>4)*64+(i&15)*2,rom+table,primary==0x082e6bbc);
 int origin=layout==0x82ef5e8?fieldOrigin(v,rom,sx,sy):-1;
 int ox=(origin%24-7)*16+(sx&15),oy=(origin/24-5)*16+(sy&15);
 uint8_t erase[38400]={0};
 int hero=fieldHero(g,bytes,rom,erase);
 int matches=0;
 for(int y=0;y<160;y++)for(int x=0;x<240;x++){
  int k=y*240+x,u=(x+sx)&255,w=(y+sy)&255,o=(w>>3)*32+(u>>3);
  int p=fieldIndex(bytes,v[0x7400+o],u,w);
  if(!p)p=fieldIndex(bytes,v[0x7000+o],u,w);
  if(!p)p=fieldIndex(bytes,v[0x7800+o],u,w);
  int col=frame565[k],bg=mColorFrom555(g->video.palette[p]);
  if(hero&&erase[k])col=bg;
  int visible=p&&col==bg;
  if(visible&&(io[0]&256)&&io[4]==0x1f08){
   int a=(x+io[8])&255,b=(y+io[9])&255;
   if(fieldIndex(bytes+32768,v[0x7c00+(b>>3)*32+(a>>3)],a,b))visible=0;
  }
  matches+=visible;
  int tx=ox+x,ty=oy+y;
  int painted=visible&&origin>=0&&(unsigned)tx<384&&(unsigned)ty<320;
  int id=ground[(w>>4)*16+(u>>4)];
  uint32_t rgb=fieldRGB(col);
  int r=rgb&255,h=rgb>>8&255,b=rgb>>16&255;
  int material=h>r+22&&h>b+8?0:b>r+45&&b>h+16?1:primary==0x082e6cdc&&r>b+36&&h>b+14?2:3;
  int strength=(r+h+b<120||r+h+b>706)?0:material==3?1:2;
  for(int j=0;j<4;j++){
   uint32_t *line=dst+(y*4+j)*FIELD_W+4*x;
   for(int i=0;i<4;i++){
    uint32_t out=rgb;
    if(painted)out=fieldSample(tx*4+i,ty*4+j);
    else if(visible&&id)out=fieldGround(id,u*4+i,w*4+j);
    else if(visible&&strength){
     int a=((u*4+i)&511)+50+(material&1)*627;
     int d=((w*4+j)&511)+50+(material>>1)*627;
     uint32_t sample=fieldMaterials[d][a];
     int l=((sample>>16&255)+2*(sample>>8&255)+(sample&255))/4;
     static const int mid[]={155,83,185,146};
     int change=(l-mid[material])*strength/4;
     out=fieldColor(r+change,h+change,b+change);
    }
    line[i]=out;
   }
  }
 }
 if(matches<3600)return -1;
 return hero|(origin>=0?32:0);
}
