// Field compositor for FireRed rev 1 and its PT-BR translation.
// Works on a completed frame only: ROM, palettes, VRAM, OAM and save states
// stay untouched. Every 16x16 block on screen is looked up in the HD atlas of
// its tileset (64x64 per block). The top byte of an atlas pixel is a material.
#define FIELD_W 960
#define FIELD_H 640
enum { MAT_OBJECT, MAT_GRASS, MAT_DIRT, MAT_WATER, MAT_TALL, MAT_PAVE, MAT_ROCK, MAT_FLOOR };

static int8_t fieldDetail[8][256][256][3];
static int fieldMean[5][3];
static bool fieldLoaded;
static int fieldMatches,fieldUnknown;   // pixels taken from the atlas, blocks not found

// Two primary tilesets stay loaded; secondary ones rotate through the rest.
#define FIELD_SETS 7
static struct { unsigned address; int count, stamp; uint32_t *pixels; jobject ref; } fieldSets[FIELD_SETS];
static int fieldClock;
// Whole-map paintings, cut in squares of 16x16 blocks. Only the squares around
// the camera stay in memory. Until one arrives the tileset atlas shows instead.
// Key: map number << 16 | square row << 8 | square column.
// No camera position needs more than 9.
#define PAINT_CHUNKS 9
static struct { int key, stamp; uint32_t *pixels; jobject ref; } chunks[PAINT_CHUNKS];
static int fieldWant;
// Where each painting lies, in blocks, seen from a map that shows part of it.
static const struct { unsigned layout, paint; short id, dx, dy; } paintings[]={
#include "paintings.h"
};
// World coordinates wrap at 1024 HD pixels. Transparent zero means that a
// pixel has not been shaded yet. Never store actors, UI, weather or water.
static uint32_t terrain[1024][1024];
static unsigned artRevision;
#ifdef TEST_JNI
static int grassSamples;
#endif
static bool invalidateTerrain(unsigned layout,const short ids[256],const uint32_t* paint[256]){
 static short old[256];
 static const uint32_t* shown[256];
 static unsigned lastLayout,lastArt;
 bool reset=layout!=lastLayout||lastArt!=artRevision;
 uint8_t dirty[256]={0};
 bool changed=false;
 for(int i=0;i<256;i++){
  if(!reset&&old[i]==ids[i]&&shown[i]==paint[i])continue;
  changed=true;
  old[i]=ids[i];shown[i]=paint[i];
  // The shadow reaches down/right, and grass checks all four neighbours.
  for(int dy=-1;dy<=1;dy++)for(int dx=-1;dx<=1;dx++)
   dirty[((i+dy*16)&240)|((i+dx)&15)]=1;
 }
 if(changed){
  for(int i=0;i<256;i++)if(dirty[i])
   for(int y=0;y<64;y++)memset(&terrain[(i>>4)*64+y][(i&15)*64],0,64*sizeof(uint32_t));
  lastLayout=layout;lastArt=artRevision;
 }
 return changed;
}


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
// Worker thread. No shared state and no multi-megabyte critical array pin.
JNIEXPORT jboolean JNICALL Java_br_firered_Campaign_fieldPrepare(JNIEnv* e,jclass c,jintArray data,jobject buffer){
 int size=(*e)->GetArrayLength(e,data);
 if(!size||size>640*4096||size%65536||(*e)->GetDirectBufferCapacity(e,buffer)!=size*4)return 0;
 uint32_t *out=(*e)->GetDirectBufferAddress(e,buffer);
 jint *row=malloc(65536*sizeof(jint));
 if(!row||!out){free(row);return 0;}
 for(int start=0;start<size;start+=65536){
  (*e)->GetIntArrayRegion(e,data,start,65536,row);
  if((*e)->ExceptionCheck(e)){free(row);return 0;}
  for(int i=0;i<16;i++)for(int y=0;y<64;y++)
   memcpy(out+start+i*4096+y*64,row+y*1024+i*64,256);
 }
 free(row);
 return 1;
}
// Next square of a painting to load, or 0. The frame does not wait for it.
JNIEXPORT jint JNICALL Java_br_firered_Campaign_fieldWants(JNIEnv* e,jclass c){return fieldWant;}
// Without a buffer the square counts as unavailable and is not asked for again.
static bool installChunk(JNIEnv* e,int key,jobject buffer){
 jlong size=buffer?(*e)->GetDirectBufferCapacity(e,buffer):0;
 if(buffer&&(size<=0||size>256*16384||size%262144))return 0;
 int k=0;
 for(int i=0;i<PAINT_CHUNKS;i++){
  if(!chunks[i].key||chunks[i].key==key){k=i;break;}
  if(chunks[i].stamp<chunks[k].stamp)k=i;
 }
 jobject ref=buffer?(*e)->NewGlobalRef(e,buffer):NULL;
 if(buffer&&!ref)return 0;
 if(chunks[k].ref)(*e)->DeleteGlobalRef(e,chunks[k].ref);
 chunks[k].ref=ref;
 chunks[k].pixels=buffer?(*e)->GetDirectBufferAddress(e,buffer):NULL;
 chunks[k].key=key;chunks[k].stamp=fieldClock;
 fieldWant=0;
 return 1;
}
// UI thread. Frees every painting, also those marked unavailable. The atlases
// keep the map on screen and the paintings are asked for again.
JNIEXPORT void JNICALL Java_br_firered_Campaign_fieldDrop(JNIEnv* e,jclass c){
 for(int i=0;i<PAINT_CHUNKS;i++)if(chunks[i].ref)(*e)->DeleteGlobalRef(e,chunks[i].ref);
 memset(chunks,0,sizeof chunks);
 fieldWant=0;
 artRevision++;
}
// UI thread. Keep the direct buffer alive exactly as long as its cache entry.
JNIEXPORT jboolean JNICALL Java_br_firered_Campaign_fieldInstall(JNIEnv* e,jclass c,jint address,jobject buffer){
 if(!(address>>24))return installChunk(e,address,buffer);
 if(!buffer)return 0;
 jlong size=(*e)->GetDirectBufferCapacity(e,buffer);
 if(size<=0||size>640*16384||size%262144)return 0;
 uint32_t *pixels=(*e)->GetDirectBufferAddress(e,buffer);
 if(!pixels)return 0;
 int k=0;
 for(int i=0;i<FIELD_SETS;i++){
  if(!fieldSets[i].pixels){k=i;break;}
  if(fieldSets[i].stamp<fieldSets[k].stamp)k=i;
 }
 jobject ref=(*e)->NewGlobalRef(e,buffer);
 if(!ref)return 0;
 if(fieldSets[k].ref)(*e)->DeleteGlobalRef(e,fieldSets[k].ref);
 fieldSets[k].ref=ref;
 fieldSets[k].pixels=pixels;
 fieldSets[k].address=address+tableShift;
 fieldSets[k].count=size/16384;
 fieldSets[k].stamp=++fieldClock;
 artRevision++;
 return 1;
}
// Materials of 256x256: grass, dirt, water, tall grass, paving. Two per row.
JNIEXPORT void JNICALL Java_br_firered_Campaign_fieldArt(JNIEnv* e,jclass c,jintArray data){
 int n=(*e)->GetArrayLength(e,data);
 artRevision++;
 if(n!=512*768)return;
 uint32_t *in=malloc(n*4);
 if(!in)return;
 (*e)->GetIntArrayRegion(e,data,0,n,(jint*)in);
 static const int source[]={1,0,1,2,3,4,1,1},strength[]={77,256,256,256,256,256,190,40};
 for(int m=0;m<5;m++)for(int k=0;k<3;k++){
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
// Shadow that a block cut from a painting leaves on its own ground, 0..15.
// Next to a block without it, the shadow fades instead of ending at the edge.
static int groundShadow(const uint32_t* const art[256],const uint32_t* const paint[256],int i,int a,int b){
 int s=art[i][b*64+a]>>28;
 const int reach=20;
 for(int side=0;side<4&&s;side++){
  int d=side==0?a:side==1?63-a:side==2?b:63-b;
  if(d>=reach)continue;
  int n=side==0?(i&240)|((i+15)&15):side==1?(i&240)|((i+1)&15):side==2?(i+240)&255:(i+16)&255;
  if(paint[n]||!art[n])continue;
  uint32_t q=art[n][(side==2?63:side==3?0:b)*64+(side==0?63:side==1?0:a)];
  int t=q>>28;
  if((q>>24&7)==MAT_OBJECT||t>=s)continue;
  s=t+(s-t)*d/reach;
 }
 return s;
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
static int cellBlock(const uint8_t* rom,unsigned layout,int x,int y){
 const uint8_t* p=rom+(rom32(rom,layout+12)&0xffffff)+2*(y*(int)rom32(rom,layout)+x);
 return (p[0]|p[1]<<8)&1023;
}
static bool sameBlock(int a,int b){
 // Some blocks exist twice with the same drawing, so compare contents.
 return a>=0&&b>=0&&(a==b||!memcmp(fieldBook.maps[a],fieldBook.maps[b],24));
}
static bool fieldAgrees(const uint8_t* rom,unsigned layout,const short* ids,int sx,int sy,int left,int top){
 int w=rom32(rom,layout),h=rom32(rom,layout+4),seen=0,same=0;
 for(int y=0;y<11;y++)for(int x=0;x<16;x++){
  if((unsigned)(left+x)>=(unsigned)w||(unsigned)(top+y)>=(unsigned)h)continue;
  seen++;same+=sameBlock(cellBlock(rom,layout,left+x,top+y),ids[((y+(sy>>4))&15)*16+((x+(sx>>4))&15)]);
 }
 return seen>=8&&same*4>=seen*3;
}
// Map block at the top left of the screen. The game keeps the map in a 16x16
// ring, so follow the camera from the last frame and otherwise vote on blocks.
static bool fieldOrigin(const uint8_t* rom,unsigned layout,const short* ids,int sx,int sy,int* left,int* top){
 static unsigned known;
 static int X,Y,lastX,lastY;
 static bool valid;
 int w=rom32(rom,layout),h=rom32(rom,layout+4),cx=sx>>4,cy=sy>>4;
 if(w<1||h<1||w*h>10240||(w+24)*(h+20)>32768)return valid=false;
 if(valid&&known==layout){
  X+=((cx-lastX+8)&15)-8;Y+=((cy-lastY+8)&15)-8;
  lastX=cx;lastY=cy;
  if(fieldAgrees(rom,layout,ids,sx,sy,X,Y)){*left=X;*top=Y;return true;}
 }
 static short first[1024],next[10240],count[1024];
 static uint16_t score[32768];
 if(known!=layout||!valid){
  memset(first,255,sizeof first);memset(count,0,sizeof count);
  for(int i=w*h-1;i>=0;i--){
   int id=cellBlock(rom,layout,i%w,i/w);
   next[i]=first[id];first[id]=i;count[id]++;
  }
 }
 known=layout;valid=false;lastX=cx;lastY=cy;
 for(int limit=24;limit<400&&!valid;limit*=4){
  memset(score,0,(w+24)*(h+20)*sizeof *score);
  int best=0,at=0;
  for(int j=0;j<256;j++){
   int id=ids[j];
   if(id<0||count[id]>limit)continue;
   int x=((j&15)-cx)&15,y=((j>>4)-cy)&15;
   for(int i=first[id];i>=0;i=next[i]){
    int a=i%w-x+8,b=i/w-y+6;
    if(a<0||b<0||a>=w+8||b>=h+8)continue;
    int k=b*(w+24)+a;
    if(++score[k]>best){best=score[k];at=k;}
   }
  }
  X=at%(w+24)-8;Y=at/(w+24)-6;
  valid=best>=6&&fieldAgrees(rom,layout,ids,sx,sy,X,Y);
 }
 *left=X;*top=Y;
 return valid;
}
// Points every ring slot at its square of a painting, or NULL, and picks the
// next square to load: first what is on screen, then a margin of six blocks.
static bool fieldPaint(const uint8_t* rom,unsigned layout,const short* ids,int sx,int sy,const uint32_t* paint[256]){
 unsigned plain=layout-tableShift;
 bool any=false,here=false;
 int left,top,room=0,near=0,far=0;
 fieldWant=0;
 for(unsigned n=0;n<sizeof paintings/sizeof *paintings;n++)any|=paintings[n].layout==plain;
 if(!any||!fieldOrigin(rom,layout,ids,sx,sy,&left,&top))return false;
 for(unsigned n=0;n<sizeof paintings/sizeof *paintings;n++){
  if(paintings[n].layout!=plain)continue;
  unsigned from=paintings[n].paint+tableShift;
  int w=rom32(rom,from),h=rom32(rom,from+4),l=left-paintings[n].dx,t=top-paintings[n].dy;
  for(int cy=0;cy*16<h;cy++)for(int cx=0;cx*16<w;cx++){
   if(cx*16>=l+22||cx*16+16<=l-6||cy*16>=t+17||cy*16+16<=t-6)continue;
   int key=paintings[n].id<<16|cy<<8|cx,k=0;
   bool shown=cx*16<l+16&&cx*16+16>l&&cy*16<t+11&&cy*16+16>t;
   while(k<PAINT_CHUNKS&&chunks[k].key!=key)k++;
   if(k==PAINT_CHUNKS){
    if(shown){if(!near)near=key;}else if(!far)far=key;
    continue;
   }
   chunks[k].stamp=fieldClock;
   if(!shown||!chunks[k].pixels)continue;
   for(int i=0;i<256;i++){
    int x=l+(((i&15)-(sx>>4))&15),y=t+(((i>>4)-(sy>>4))&15);
    if(x>>4!=cx||y>>4!=cy||x<0||y<0||x>=w||y>=h)continue;
    if(!sameBlock(cellBlock(rom,from,x,y),ids[i]))continue;
    const uint32_t* block=chunks[k].pixels+((y&15)*16+(x&15))*4096;
    here=true;
    // 255 in the mask: the painting does not cover this block. Keep the atlas.
    if(*block>>24!=255)paint[i]=block;
   }
  }
 }
 // Never evict a square that this very frame uses.
 for(int i=0;i<PAINT_CHUNKS;i++)room|=!chunks[i].key||chunks[i].stamp<fieldClock;
 if(room)fieldWant=near?near:far;
 return here;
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
  // An empty scanline has identical left/right neighbours at every pixel.
  int nonzero=0;
  while(nonzero<w&&!r[nonzero])nonzero++;
  if(nonzero==w){memset(a,0,4*w*sizeof(*a));continue;}
  for(int x=0;x<w;x++){
   uint32_t p=r[x],B=up[x],H=dn[x],D=x?r[x-1]:p,F=x<w-1?r[x+1]:p;
   if(B!=H&&D!=F){
    a[2*x]=D==B?D:p;a[2*x+1]=B==F?F:p;b[2*x]=D==H?D:p;b[2*x+1]=H==F?F:p;
   }else a[2*x]=a[2*x+1]=b[2*x]=b[2*x+1]=p;
  }
 }
}
#include "actors.h"
static int composeField(uint32_t* dst){
 if(!core||!fieldLoaded||biome>=0)return -1;
 struct GBA* g=core->board;
 const uint16_t* io=g->memory.io;
 if((io[0]&0x1ec7)!=0x1e40||(io[5]&0xffbf)!=0x1d01||(io[6]&0xffbf)!=0x1c02||
    (io[7]&0xffbf)!=0x1e03||io[10]!=io[12]||io[11]!=io[13]||
    io[10]!=io[14]||io[11]!=io[15])return -1;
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
 // Position of a ring slot in a painting, or NULL.
 const uint32_t* paint[256]={0};
 bool painted=fieldPaint(rom,layout,ids,sx,sy,paint);
 static uint8_t erase[38400];
 memset(erase,0,sizeof erase);
 findCast(g,rom);
 maskCast(g,rom,erase);
 static uint32_t over[38400],mid[38400*4],top4[38400*16];
 int matches=0;
 for(int y=0;y<160;y++)for(int x=0;x<240;x++){
  int k=y*240+x,u=(x+sx)&255,w=(y+sy)&255,o=(w>>3)*32+(u>>3);
  int p=fieldIndex(bytes,v[0x7400+o],u,w);
  if(!p)p=fieldIndex(bytes,v[0x7000+o],u,w);
  if(!p)p=fieldIndex(bytes,v[0x7800+o],u,w);
  int col=frame565[k],bg=mColorFrom555(g->video.palette[p]);
  if(erase[k])col=bg;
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
 bool overlay=matches<38400;
 if(overlay){fieldGrow(over,240,160,mid);fieldGrow(mid,480,320,top4);}
#ifdef TEST_JNI
 // Sample visible tall grass independently of JPEG colours and cache hits.
 grassSamples=0;
 for(int y=8;y<FIELD_H;y+=16)for(int x=8;x<FIELD_W;x+=16){
  if(overlay&&top4[y*FIELD_W+x])continue;
  int u=(x+sx*4)&1023,w=(y+sy*4)&1023,i=(w>>6)*16+(u>>6);
  if(!paint[i]&&art[i]&&((art[i][(w&63)*64+(u&63)]>>24)&7)==MAT_TALL)grassSamples++;
 }
#endif
 bool changed=invalidateTerrain(layout,ids,paint);
 // Shadows travel with the 16x16 ring, not the camera. One mask per
 // ring update is enough for every intermediate pixel of a walking step.
 static uint8_t solid[512][512],shade[512][512];
 if(changed){
  for(int y=0;y<512;y++)for(int x=0;x<512;x++){
   int i=(y>>5)*16+(x>>5);
   // Bit 3 marks drawings cut from a painting. They bring their own shadow.
   solid[y][x]=art[i]&&!paint[i]&&!(art[i][(y&31)*128+(x&31)*2]>>24);
  }
  for(int y=0;y<512;y++)for(int x=0;x<512;x++)
   shade[y][x]=solid[(y+510)&511][(x+510)&511]+solid[(y+508)&511][(x+508)&511]+
               solid[(y+506)&511][(x+506)&511]+solid[(y+504)&511][(x+504)&511];
 }
 int gain[3],offset[3];
 bool tone=fieldTone(g,rom,primary,secondary,gain,offset);
 int drift=animFrame/3,swell=(int)(6*sinf(animFrame*.021f));
 for(int y=0;y<FIELD_H;y++){
  int w=(y+sy*4)&1023,row=(w>>6)*16;
  uint32_t *line=dst+y*FIELD_W;
  const uint32_t *front=top4+y*FIELD_W;
  int sy2=w>>1;
  const uint8_t *s0=shade[sy2],*s1=y<638?shade[(sy2+1)&511]:s0,*s2=shade[(sy2+511)&511];
  for(int x=0;x<FIELD_W;x++){
   if(overlay&&front[x]){line[x]=front[x];continue;}
   int u=(x+sx*4)&1023,i=row+(u>>6);
   // Last two pixels use a clamped shadow sample at the viewport edge.
   bool reuse=!tone&&x<FIELD_W-2&&y<FIELD_H-2;
   if(reuse&&terrain[w][u]){line[x]=terrain[w][u];continue;}
   int a=u&63,b=w&63;
   int R,G,B;
   if(paint[i]){
    uint32_t p=paint[i][b*64+a];
    R=p>>16&255;G=p>>8&255;B=p&255;
    if(p>>24==MAT_WATER){
     reuse=false;
     const int8_t* d=fieldDetail[MAT_WATER][(w+swell)&255][(u+drift)&255];
     R+=d[0];G+=d[1];B+=d[2];
    }
   }else if(art[i]){
    uint32_t p=art[i][b*64+a];
    int mat=p>>24&7;
    R=p>>16&255;G=p>>8&255;B=p&255;
    if(mat==MAT_WATER)reuse=false;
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
     int h=u>>1;
     int q=2*s0[h]+s0[(h+(x<958))&511]+s0[(h+511)&511]+s1[h]+s2[h];   // 0..24
     int s=p>>28?groundShadow(art,paint,i,a,b):0;
     if(s){int f=256-s*13;R=R*f>>8;G=G*f>>8;B=B*f>>8;}
     if(q){int f=256-q*4;R=R*f>>8;G=G*f>>8;B=B*f>>8;}
    }
   }else R=G=B=0;
   if(tone){
    R=(R*gain[0]+offset[0])>>8;G=(G*gain[1]+offset[1])>>8;B=(B*gain[2]+offset[2])>>8;
   }
   line[x]=fieldColor(R,G,B);
   if(reuse)terrain[w][u]=line[x];
  }
 }
 drawCast(dst,tone,gain,offset);
 int people=0;
 for(int i=0;i<actorCount;i++)people+=actors[i].person;
 return people|(painted?256:0);
}
#if defined(__ANDROID__) && !defined(TEST_JNI)
#include <android/bitmap.h>
// Draw directly into the mutable ARGB_8888 bitmap. Unlock even when a
// transition or missing tileset makes the compositor return the GBA frame.
JNIEXPORT jint JNICALL Java_br_firered_Campaign_fieldBitmap(JNIEnv* e,jclass c,jobject target){
 if(!core||!fieldLoaded||biome>=0)return -1;
 AndroidBitmapInfo info;
 if(AndroidBitmap_getInfo(e,target,&info)!=ANDROID_BITMAP_RESULT_SUCCESS||
    info.format!=ANDROID_BITMAP_FORMAT_RGBA_8888||info.width!=FIELD_W||
    info.height!=FIELD_H||info.stride!=FIELD_W*4)return -1;
 void* pixels=NULL;
 if(AndroidBitmap_lockPixels(e,target,&pixels)!=ANDROID_BITMAP_RESULT_SUCCESS)return -1;
 int result=pixels?composeField(pixels):-1;
 AndroidBitmap_unlockPixels(e,target);
 return result;
}
#endif
#ifdef TEST_JNI
JNIEXPORT jint JNICALL Java_br_firered_Campaign_fieldFrame(JNIEnv* e,jclass c,jobject buffer){
 if((*e)->GetDirectBufferCapacity(e,buffer)<FIELD_W*FIELD_H*4)return -1;
 uint32_t* pixels=(*e)->GetDirectBufferAddress(e,buffer);
 return pixels?composeField(pixels):-1;
}
#include "mapprobe.h"
JNIEXPORT jint JNICALL Java_br_firered_Maps_stat(JNIEnv* e,jclass c,jint i){return i==-1?grassSamples:i>2?actors[i-3].cell:i==2?actorCount:i?fieldUnknown:fieldMatches;}
#endif
