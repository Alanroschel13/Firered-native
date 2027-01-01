// Field compositor for FireRed rev 1 and its PT-BR translation.
// Works on a completed frame only: ROM, palettes, VRAM, OAM and save states
// stay untouched. Every 16x16 block on screen is looked up in the HD atlas of
// its tileset (64x64 per block). The top byte of an atlas pixel is a material.
#define FIELD_W 960
#define FIELD_H 640
#define TOWN_W 1536
#define TOWN_H 1280
enum { MAT_OBJECT, MAT_GRASS, MAT_DIRT, MAT_WATER, MAT_TALL, MAT_PAVE, MAT_ROCK, MAT_FLOOR };

static uint32_t fieldTown[TOWN_H][TOWN_W];
static int8_t fieldDetail[8][256][256][3];
static int fieldMean[4][3];
static bool fieldLoaded;
static int fieldMatches,fieldUnknown;   // pixels taken from the atlas, blocks not found

// Two primary tilesets stay loaded; secondary ones rotate through the rest.
#define FIELD_SETS 7
static struct { unsigned address; int count, stamp; uint32_t *pixels; } fieldSets[FIELD_SETS];
static int fieldClock;

static uint32_t rom32(const uint8_t* rom,unsigned p){
 uint32_t v;memcpy(&v,rom+(p&0xffffff),4);return v;
}
static int fieldSlot(unsigned address){
 for(int i=0;i<FIELD_SETS;i++)if(fieldSets[i].pixels&&fieldSets[i].address==address)return i;
 return -1;
}
// Layout in use, or 0 when the header is not a known map.
static unsigned fieldLayout(const struct GBA* g,unsigned* primary,unsigned* secondary){
 const uint8_t* rom=(const uint8_t*)g->memory.rom;
 if(!rom)return 0;
 unsigned layout=g->memory.wram[headerWord];
 if(layout<0x082d0000||layout>=0x08380000||(layout&3))return 0;
 *primary=rom32(rom,layout+16);*secondary=rom32(rom,layout+20);
 if((*primary>>24)!=8||(*secondary>>24)!=8)return 0;
 return layout;
}
// Canonical address (original rev 1) of a tileset whose atlas is missing.
JNIEXPORT jint JNICALL Java_br_firered_Campaign_fieldNeeds(JNIEnv* e,jclass c){
 unsigned a,b;
 if(!core||!fieldLayout(core->board,&a,&b))return 0;
 if(fieldSlot(a)<0)return a-tableShift;
 if(fieldSlot(b)<0)return b-tableShift;
 return 0;
}
JNIEXPORT jboolean JNICALL Java_br_firered_Campaign_fieldTiles(JNIEnv* e,jclass c,jint address,jintArray data){
 // Input: 16 blocks per row. Stored one block after the other.
 int n=(*e)->GetArrayLength(e,data)/4096;
 if(n<1||n>640||n%16)return 0;
 int k=-1;
 for(int i=0;i<FIELD_SETS;i++)if(!fieldSets[i].pixels){k=i;break;}
 if(k<0){
  k=0;
  for(int i=1;i<FIELD_SETS;i++)if(fieldSets[i].stamp<fieldSets[k].stamp)k=i;
 }
 uint32_t *out=realloc(fieldSets[k].pixels,n*4096*4);
 if(!out)return 0;
 fieldSets[k].pixels=out;fieldSets[k].address=0;
 jint *in=(*e)->GetPrimitiveArrayCritical(e,data,NULL);
 if(!in)return 0;
 for(int i=0;i<n;i++)for(int y=0;y<64;y++)
  memcpy(out+i*4096+y*64,in+(i/16*64+y)*1024+i%16*64,256);
 (*e)->ReleasePrimitiveArrayCritical(e,data,in,JNI_ABORT);
 fieldSets[k].address=address+tableShift;fieldSets[k].count=n;fieldSets[k].stamp=++fieldClock;
 return 1;
}
// Art 0: four 256x256 materials in a 512x512 sheet. Art 1: the town painting.
JNIEXPORT void JNICALL Java_br_firered_Campaign_fieldArt(JNIEnv* e,jclass c,jintArray data,jboolean town){
 int n=(*e)->GetArrayLength(e,data);
 if(town){
  if(n==TOWN_W*TOWN_H)(*e)->GetIntArrayRegion(e,data,0,n,(jint*)fieldTown);
  return;
 }
 if(n!=512*512)return;
 uint32_t *in=malloc(n*4);
 if(!in)return;
 (*e)->GetIntArrayRegion(e,data,0,n,(jint*)in);
 static const int source[]={1,0,1,2,3,1,1,1},strength[]={77,256,256,256,256,140,190,40};
 for(int m=0;m<4;m++)for(int k=0;k<3;k++){
  int sum=0;
  for(int i=0;i<65536;i++)sum+=in[((m>>1)*256+(i>>8))*512+(m&1)*256+(i&255)]>>(16-8*k)&255;
  fieldMean[m][k]=sum>>16;
 }
 for(int q=0;q<8;q++)for(int y=0;y<256;y++)for(int x=0;x<256;x++)for(int k=0;k<3;k++){
  int m=source[q];
  int v=(int)(in[((m>>1)*256+y)*512+(m&1)*256+x]>>(16-8*k)&255)-fieldMean[m][k];
  v=v*strength[q]/256;
  fieldDetail[q][y][x][k]=v< -127?-127:v>127?127:v;
 }
 free(in);
 fieldLoaded=true;
}
static int fieldIndex(const uint8_t* v,int t,int x,int y){
 if(t&1024)x^=7;
 if(t&2048)y^=7;
 int p=v[(t&1023)*32+(y&7)*4+(x&7)/2]>>(4*(x&1))&15;
 return p?((t>>12)*16+p):0;
}
static inline int fieldChannel(int v){return v<0?0:v>255?255:v;}
static inline uint32_t fieldColor(int r,int g,int b){
 return 0xff000000u|(fieldChannel(b)<<16)|(fieldChannel(g)<<8)|fieldChannel(r);
}
static uint32_t fieldRGB(int col){
 return fieldColor((col>>11)*255/31,((col>>5)&63)*255/63,(col&31)*255/31);
}

// Tilemap entries of each block as the game writes them to the three layers.
static struct { unsigned primary,secondary; short table[4096]; uint16_t maps[1024][12]; } fieldBook;
static unsigned fieldHash(const uint16_t* m){
 unsigned h=2166136261u;
 for(int i=0;i<12;i++)h=(h^m[i])*16777619u;
 return (h^h>>15)&4095;
}
static void fieldRead(const uint8_t* rom,unsigned primary,unsigned secondary){
 if(fieldBook.primary==primary&&fieldBook.secondary==secondary)return;
 fieldBook.primary=primary;fieldBook.secondary=secondary;
 memset(fieldBook.table,255,sizeof fieldBook.table);
 for(int id=0;id<1024;id++){
  unsigned set=id<640?primary:secondary;
  int n=id<640?id:id-640,slot=fieldSlot(set);
  if(slot<0||n>=fieldSets[slot].count)continue;
  unsigned metas=rom32(rom,set+12),attrs=rom32(rom,set+20);
  if(metas+n*16+16>attrs&&attrs>metas)continue;
  uint16_t half[8],*out=fieldBook.maps[id];
  memcpy(half,rom+((metas+n*16)&0xffffff),16);
  int type=rom32(rom,attrs+n*4)>>29&3;
  for(int i=0;i<4;i++){
   out[i]=type==0?0x3014:half[i];
   out[4+i]=type==0?half[i]:type==1?half[4+i]:0;
   out[8+i]=type==1?0:half[4+i];
  }
  unsigned h=fieldHash(out);
  while(fieldBook.table[h]>=0){
   if(!memcmp(fieldBook.maps[fieldBook.table[h]],out,24))break;
   h=(h+1)&4095;
  }
  if(fieldBook.table[h]<0)fieldBook.table[h]=id;
 }
}
static int fieldBlock(const uint16_t* v,int slot){
 int o=(slot>>4)*64+(slot&15)*2;
 uint16_t m[12];
 for(int i=0;i<4;i++){
  int k=o+(i&1)+(i>>1)*32;
  m[i]=v[0x7800+k];m[4+i]=v[0x7000+k];m[8+i]=v[0x7400+k];
 }
 for(unsigned h=fieldHash(m);fieldBook.table[h]>=0;h=(h+1)&4095)
  if(!memcmp(fieldBook.maps[fieldBook.table[h]],m,24))return fieldBook.table[h];
 return -1;
}
// Locate Pallet's scrolling 16x16 ring buffer by voting on its blocks.
static int fieldOrigin(const uint8_t* rom,unsigned layout,const short* ids,int sx,int sy){
 int score[24*20]={0},best=0,origin=-1;
 const uint8_t* cells=rom+(rom32(rom,layout+12)&0xffffff);
 int count[1024]={0};
 for(int i=0;i<480;i++)count[(cells[2*i]|cells[2*i+1]<<8)&1023]++;
 for(int i=0;i<480;i++){
  int id=(cells[2*i]|cells[2*i+1]<<8)&1023;
  if(count[id]>24)continue;
  for(int j=0;j<256;j++){
   if(ids[j]!=id)continue;
   int x=(i%24)-(((j&15)-(sx>>4))&15);
   int y=(i/24)-(((j>>4)-(sy>>4))&15);
   if(x< -7||x>16||y< -5||y>14)continue;
   int k=(y+5)*24+x+7;
   if(++score[k]>best){best=score[k];origin=k;}
  }
 }
 return best>=6?origin:-1;
}
static int fieldHero(struct GBA* g,const uint8_t* v,const uint8_t* rom,uint8_t* erase){
 for(int j=0;j<128;j++){
  const uint16_t* o=g->video.oam.raw+4*j;
  if(o[0]!=0x8038||(o[1]&0xefff)!=0x8070||(o[2]&1023)>1016)continue;
  const uint8_t* shape=v+65536+32*(o[2]&1023);
  for(int i=0;i<9;i++){
   if(memcmp(shape,rom+heroSheet+i*256,256))continue;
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
// Fades and weather change the palettes linearly. Recover gain and offset.
static bool fieldTone(const struct GBA* g,const uint8_t* rom,unsigned primary,unsigned secondary,int* gain,int* offset){
 unsigned a=rom32(rom,primary+8)&0xffffff,b=rom32(rom,secondary+8)&0xffffff;
 bool same=true;
 for(int c=0;c<3;c++){
  double n=0,x=0,y=0,xx=0,xy=0;
  for(int i=0;i<13*16;i++){
   if(!(i&15))continue;
   const uint8_t* p=rom+(i<112?a:b)+i*2;
   int s=(p[0]|p[1]<<8)>>(5*c)&31,d=g->video.palette[i]>>(5*c)&31;
   n++;x+=s;y+=d;xx+=s*s;xy+=s*d;
  }
  double den=n*xx-x*x,k=den>1?(n*xy-x*y)/den:1;
  k=k<0?0:k>1.5?1.5:k;
  gain[c]=(int)(k*256+.5);offset[c]=(int)((y-k*x)/n*255/31*256);
  if(gain[c]<250||gain[c]>262||offset[c]< -700||offset[c]>700)same=false;
 }
 return !same;
}
// Scale2x. Zero is transparent and takes part in the edge test.
static void fieldGrow(const uint32_t* in,int w,int h,uint32_t* out){
 for(int y=0;y<h;y++){
  const uint32_t *r=in+y*w,*up=y?r-w:r,*dn=y<h-1?r+w:r;
  uint32_t *a=out+2*y*2*w,*b=a+2*w;
  for(int x=0;x<w;x++){
   uint32_t p=r[x],B=up[x],H=dn[x],D=x?r[x-1]:p,F=x<w-1?r[x+1]:p;
   if(B!=H&&D!=F){
    a[2*x]=D==B?D:p;a[2*x+1]=B==F?F:p;b[2*x]=D==H?D:p;b[2*x+1]=H==F?F:p;
   }else a[2*x]=a[2*x+1]=b[2*x]=b[2*x+1]=p;
  }
 }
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
 unsigned primary,secondary,layout=fieldLayout(g,&primary,&secondary);
 if(!layout)return -1;
 int first=fieldSlot(primary),second=fieldSlot(secondary);
 if(first<0||second<0)return -1;
 fieldSets[first].stamp=fieldSets[second].stamp=++fieldClock;
 const uint16_t* v=g->video.vram;
 const uint8_t* bytes=(const uint8_t*)v,*rom=(const uint8_t*)g->memory.rom;
 int sx=io[10]&255,sy=io[11]&255;
 fieldRead(rom,primary,secondary);
 short ids[256];
 fieldUnknown=0;
 const uint32_t* art[256];
 for(int i=0;i<256;i++){
  int id=ids[i]=fieldBlock(v,i);
  if(id<0)fieldUnknown++;
  art[i]=id<0?NULL:id<640?fieldSets[first].pixels+id*4096:fieldSets[second].pixels+(id-640)*4096;
 }
 int origin=layout==palletLayout?fieldOrigin(rom,layout,ids,sx,sy):-1;
 int left=origin%24-7,top=origin/24-5;
 const uint8_t* cells=rom+(rom32(rom,layout+12)&0xffffff);
 // Position of a ring slot in the painting, or NULL.
 const uint32_t* paint[256]={0};
 if(origin>=0)for(int i=0;i<256;i++){
  int x=left+(((i&15)-(sx>>4))&15),y=top+(((i>>4)-(sy>>4))&15);
  if((unsigned)x>=24||(unsigned)y>=20)continue;
  const uint8_t* p=cells+2*(y*24+x);
  // Some blocks exist twice with the same drawing, so compare contents.
  int id=(p[0]|p[1]<<8)&1023;
  if(ids[i]>=0&&!memcmp(fieldBook.maps[id],fieldBook.maps[ids[i]],24))paint[i]=&fieldTown[y*64][x*64];
 }
 static uint8_t erase[38400];
 memset(erase,0,sizeof erase);
 int hero=fieldHero(g,bytes,rom,erase);
 static uint32_t over[38400],mid[38400*4],top4[38400*16];
 int matches=0;
 for(int y=0;y<160;y++)for(int x=0;x<240;x++){
  int k=y*240+x,u=(x+sx)&255,w=(y+sy)&255,o=(w>>3)*32+(u>>3);
  int p=fieldIndex(bytes,v[0x7400+o],u,w);
  if(!p)p=fieldIndex(bytes,v[0x7000+o],u,w);
  if(!p)p=fieldIndex(bytes,v[0x7800+o],u,w);
  int col=frame565[k],bg=mColorFrom555(g->video.palette[p]);
  if(hero&&erase[k])col=bg;
  int visible=col==bg;
  if(visible&&(io[0]&256)&&io[4]==0x1f08){
   int a=(x+io[8])&255,b=(y+io[9])&255;
   if(fieldIndex(bytes+32768,v[0x7c00+(b>>3)*32+(a>>3)],a,b))visible=0;
  }
  if(!art[(w>>4)*16+(u>>4)])visible=0;
  matches+=visible;
  over[k]=visible?0:fieldRGB(col);
 }
 fieldMatches=matches;
 if(matches<2400)return -1;
 fieldGrow(over,240,160,mid);fieldGrow(mid,480,320,top4);
 // Objects cast a soft shadow down and to the right. Half resolution, with a
 // margin for objects just outside the screen.
 enum { SW=480+16, SH=320+16 };
 static uint8_t solid[SH][SW],shade[SH][SW];
 for(int y=0;y<SH;y++){
  int w=(y*2-32+sy*4)&1023;
  for(int x=0;x<SW;x++){
   int u=(x*2-32+sx*4)&1023,i=(w>>6)*16+(u>>6);
   solid[y][x]=art[i]&&!paint[i]&&!(art[i][(w&63)*64+(u&63)]>>24);
  }
 }
 memset(shade,0,sizeof shade);
 for(int y=8;y<SH;y++)for(int x=8;x<SW;x++)
  shade[y][x]=solid[y-2][x-2]+solid[y-4][x-4]+solid[y-6][x-6]+solid[y-8][x-8];
 int gain[3],offset[3];
 bool tone=fieldTone(g,rom,primary,secondary,gain,offset);
 int drift=animFrame/3,swell=(int)(6*sinf(animFrame*.021f));
 for(int y=0;y<FIELD_H;y++){
  int w=(y+sy*4)&1023,row=(w>>6)*16;
  uint32_t *line=dst+y*FIELD_W;
  const uint32_t *front=top4+y*FIELD_W;
  const uint8_t *s0=shade[y/2+16]+16,*s1=y/2+17<SH?shade[y/2+17]+16:s0,*s2=shade[y/2+15]+16;
  for(int x=0;x<FIELD_W;x++){
   if(front[x]){line[x]=front[x];continue;}
   int u=(x+sx*4)&1023,i=row+(u>>6);
   int a=u&63,b=w&63;
   int R,G,B;
   if(paint[i]){
    uint32_t p=paint[i][b*TOWN_W+a];
    R=p>>16&255;G=p>>8&255;B=p&255;
    if(p>>24==MAT_WATER){
     const int8_t* d=fieldDetail[MAT_WATER][(w+swell)&255][(u+drift)&255];
     R+=d[0];G+=d[1];B+=d[2];
    }
   }else if(art[i]){
    uint32_t p=art[i][b*64+a];
    int mat=p>>24&7;
    R=p>>16&255;G=p>>8&255;B=p&255;
    if(mat==MAT_TALL){
     // Ragged blades where a patch of tall grass meets another surface.
     int n=3+((a*37^(a>>2)*11)&7)+(a&1)*2,m=2+((b*29^(b>>1)*7)&5);
     #define TALL(q) (ids[q]>=0&&(art[q][32*64+32]>>24&7)==MAT_TALL)
     if((b<n&&!TALL((i+240)&255))||(b>=62&&!TALL((i+16)&255))||
        (a<m&&!TALL((i&240)|((i+15)&15)))||(a>=64-m&&!TALL((i&240)|((i+1)&15)))){
      mat=MAT_GRASS;R=fieldMean[0][0];G=fieldMean[0][1];B=fieldMean[0][2];
     }
    }
    const int8_t* d=mat==MAT_WATER?fieldDetail[mat][(w+swell)&255][(u+drift)&255]
                                  :fieldDetail[mat][w&255][u&255];
    if(R+G+B>90){R+=d[0];G+=d[1];B+=d[2];}
    if(mat!=MAT_OBJECT&&mat!=MAT_WATER){
     int h=x/2;
     int q=2*s0[h]+s0[h+(h<479)]+s0[h-1]+s1[h]+s2[h];   // 0..24
     if(q){int f=256-q*4;R=R*f>>8;G=G*f>>8;B=B*f>>8;}
    }
   }else R=G=B=0;
   if(tone){
    R=(R*gain[0]+offset[0])>>8;G=(G*gain[1]+offset[1])>>8;B=(B*gain[2]+offset[2])>>8;
   }
   line[x]=fieldColor(R,G,B);
  }
 }
 return hero|(origin>=0?32:0);
}
#ifdef TEST_JNI
#include "mapprobe.h"
JNIEXPORT jint JNICALL Java_br_firered_Maps_stat(JNIEnv* e,jclass c,jint i){return i?fieldUnknown:fieldMatches;}
#endif
