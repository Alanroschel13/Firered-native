// HD characters. The game copies each sprite frame from ROM to VRAM, so the
// bytes in VRAM tell who it is and which frame is showing. The frame is then
// swapped for a picture of the 3D model, with extra steps in between.
enum { SET_NONE, SET_PLAYER, SET_WALK, SET_STILL, SET_BIKE, SET_SURF, SET_ITEM, SET_SEEK, SET_FISH, SET_LIE, SET_THING };
static const struct { const char* sheet; uint8_t set, frames, cycle; } cast[]={
#include "people.h"
 {"t152",SET_THING,6,0},   // surf mount (field effect)
};
#define CAST ((int)(sizeof cast/sizeof cast[0]))
#define SURF_BLOB 0x08396b78u   // address in the original rev 1
#define SURF_HASH 0x5e74aaaeu   // of its first frame

typedef struct { uint32_t at; short who; uint8_t frame, cell, w, h; short next; } Look;
static Look looks[2048];
static int lookCount;
static short lookTable[1024];

static unsigned mixWords(const uint8_t* p,int size){
 unsigned h=2166136261u;
 for(int i=0;i<size;i+=4){uint32_t v;memcpy(&v,p+i,4);h=(h^v)*16777619u;h^=h>>13;}
 return h;
}
static unsigned lookHash(const uint8_t* p){
 unsigned h=mixWords(p,128);
 return (h^h>>10)&1023;
}
static void addLook(const uint8_t* rom,uint32_t at,int who,int frame,int cell,int w,int h){
 if((at>>24)!=8||(at&0xffffff)+w*h/2>0x1000000||lookCount==2048)return;
 const uint8_t* p=rom+(at&0xffffff);
 unsigned k=lookHash(p);
 // The same drawing can appear in several lists. The first one wins.
 for(int i=lookTable[k];i>=0;i=looks[i].next)
  if(looks[i].w==w&&looks[i].h==h&&!memcmp(rom+(looks[i].at&0xffffff),p,w*h/2))return;
 looks[lookCount]=(Look){at,who,frame,cell,w,h,lookTable[k]};
 lookTable[k]=lookCount++;
}
static void findActors(const uint8_t* rom){
 looksReady=true;lookCount=0;memset(lookTable,255,sizeof lookTable);
 // First entry of the graphics list: the player, 16x32, 512 bytes.
 static const uint8_t first[]={0xff,0xff,0x00,0x11,0x02,0x11,0x00,0x02,16,0,32,0};
 unsigned red=0,list=0;
 for(unsigned p=0x300000;p<0x500000&&!red;p+=4)if(!memcmp(rom+p,first,sizeof first))red=p|0x08000000;
 if(!red)return;
 for(unsigned p=0x300000;p<0x500000&&!list;p+=4)if(rom32(rom,p)==red&&(rom32(rom,p+4)>>24)==8)list=p;
 if(!list)return;
 for(int i=0;i<CAST-1;i++){
  unsigned info=rom32(rom,list+4*i);
  if((info>>24)!=8||cast[i].set==SET_NONE)continue;
  const uint8_t* d=rom+(info&0xffffff);
  int w=d[8]|d[9]<<8,h=d[10]|d[11]<<8;
  unsigned images=rom32(rom,info+28);
  if((w!=16&&w!=32)||(h!=16&&h!=32)||(images>>24)!=8)continue;
  uint32_t seen[20];int cells=0;
  for(int f=0;f<cast[i].frames&&f<20;f++){
   uint32_t at=rom32(rom,images+8*f);int c=0;
   while(c<cells&&seen[c]!=at)c++;
   if(c==cells)seen[cells++]=at;
   addLook(rom,at,i,f,c,w,h);
  }
 }
 unsigned surf=(SURF_BLOB+tableShift)&0xffffff;
 if(mixWords(rom+surf,512)!=SURF_HASH)
  for(surf=0x380000;surf<0x3c0000&&mixWords(rom+surf,512)!=SURF_HASH;)surf+=4;
 if(surf<0x3c0000)for(int f=0;f<6;f++)addLook(rom,0x08000000+surf+512*f,CAST-1,f,f,32,32);
}

// Sheets: cells of 96x144 or 192x192 pixels (objects: 4x their size), cropped to what is drawn.
#define SHEETS 28
typedef struct { int16_t x,y,w,h; int at; } Cell;
static struct { const char* name; int wide, cells, stamp; Cell* cell; uint32_t* pixels; } sheets[SHEETS];
static const char* sheetWanted;
static int sheetFind(const char* name){
 for(int i=0;i<SHEETS;i++)if(sheets[i].name&&!strcmp(sheets[i].name,name))return i;
 return -1;
}
static int sheetSlot(void){   // a free slot, or the one unused for longest
 int k=0;
 for(int i=0;i<SHEETS;i++){
  if(!sheets[i].name)return i;
  if(sheets[i].stamp<sheets[k].stamp)k=i;
 }
 return k;
}
JNIEXPORT jstring JNICALL Java_br_firered_Campaign_fieldCast(JNIEnv* e,jclass c){
 return sheetWanted?(*e)->NewStringUTF(e,sheetWanted):NULL;
}
JNIEXPORT jboolean JNICALL Java_br_firered_Campaign_fieldSheet(JNIEnv* e,jclass c,jstring name,jintArray data,jint width){
 const char* s=(*e)->GetStringUTFChars(e,name,NULL);
 if(!s)return 0;
 const char* known=NULL;
 int cw=0,ch=0;
 for(int i=0;i<CAST&&!known;i++)if(cast[i].set!=SET_NONE&&!strcmp(cast[i].sheet,s)){
  known=cast[i].sheet;
  int set=cast[i].set;
  if(set==SET_THING){for(int k=0;k<lookCount;k++)if(looks[k].who==i){cw=looks[k].w*4;ch=looks[k].h*4;break;}}
  else if(set==SET_PLAYER||set==SET_WALK||set==SET_STILL){cw=96;ch=144;}
  else cw=ch=192;
 }
 (*e)->ReleaseStringUTFChars(e,name,s);
 int n=data?(*e)->GetArrayLength(e,data):0;
 if(known&&!data){
  // No art: keeps the original drawing and lets the next character load.
  int k=sheetFind(known);
  if(k<0)k=sheetSlot();
  free(sheets[k].cell);free(sheets[k].pixels);
  memset(&sheets[k],0,sizeof sheets[k]);
  sheets[k].name=known;sheets[k].wide=96;sheets[k].stamp=fieldClock;
  if(sheetWanted==known)sheetWanted=NULL;
  return 1;
 }
 if(!known||cw<16||ch<16||cw>192||ch>192||width<cw||width>4096||width%cw||n%width||(n/width)%ch||!n)return 0;
 int cols=width/cw,cells=cols*(n/width/ch);
 if(cells>256)return 0;
 int k=sheetFind(known);
 if(k<0)k=sheetSlot();
 free(sheets[k].cell);free(sheets[k].pixels);
 memset(&sheets[k],0,sizeof sheets[k]);
 Cell* cell=calloc(cells,sizeof *cell);
 jint* in=cell?(*e)->GetPrimitiveArrayCritical(e,data,NULL):NULL;
 if(!in){free(cell);return 0;}
 int total=0;
 for(int i=0;i<cells;i++){
  const jint* p=in+(i/cols*ch)*width+i%cols*cw;
  int x0=cw,y0=ch,x1=-1,y1=-1;
  for(int y=0;y<ch;y++)for(int x=0;x<cw;x++)if((uint32_t)p[y*width+x]>>24>3){
   if(x<x0)x0=x;
   if(x>x1)x1=x;
   if(y<y0)y0=y;
   if(y>y1)y1=y;
  }
  if(x1<0)x0=y0=0;
  cell[i]=(Cell){x0,y0,x1-x0+1,y1-y0+1,total};
  if(x1<0)cell[i].w=cell[i].h=0;
  total+=cell[i].w*cell[i].h;
 }
 uint32_t* out=malloc(total*4+4);
 if(out)for(int i=0;i<cells;i++)for(int y=0;y<cell[i].h;y++)
  memcpy(out+cell[i].at+y*cell[i].w,in+(i/cols*ch+cell[i].y+y)*width+i%cols*cw+cell[i].x,cell[i].w*4);
 (*e)->ReleasePrimitiveArrayCritical(e,data,in,JNI_ABORT);
 if(!out){free(cell);return 0;}
 sheets[k].name=known;sheets[k].wide=cw;sheets[k].cells=cells;sheets[k].cell=cell;sheets[k].pixels=out;
 sheets[k].stamp=fieldClock;
 if(sheetWanted==known)sheetWanted=NULL;
 return 1;
}

// Steps in between. A walk in the game is: step, together, other step, together.
// The run has its own clock: a whole cycle takes 24 frames, 0.4 s.
#define RUN_CELLS 24
typedef struct { short who; int x,y,frame,age,beat,half,stride,stamp; bool moving; } Track;
static Track tracks[24];
static int actorCell(int who,int frame,int x,int y){
 int set=cast[who].set,N=cast[who].cycle;
 switch(set){
 case SET_STILL:return frame<3?frame:frame==9?3:0;
 case SET_LIE:return 0;
 case SET_SURF:return 27+frame%3;
 case SET_ITEM:return 30+frame;
 case SET_SEEK:return 39+frame;
 case SET_FISH:return 45+frame;
 }
 // Find this character in the previous frame.
 Track* t=NULL;int best=400;
 for(int i=0;i<24;i++){
  Track* q=&tracks[i];
  if(!q->stamp||q->who!=who||animFrame-q->stamp>12||animFrame<q->stamp||q->stamp==animFrame+1)continue;
  int d=(q->x-x)*(q->x-x)+(q->y-y)*(q->y-y);
  if(d<best){best=d;t=q;}
 }
 if(!t){
  t=&tracks[0];
  for(int i=1;i<24;i++)if(tracks[i].stamp<t->stamp)t=&tracks[i];
  *t=(Track){.who=who,.frame=frame,.beat=8,.age=64,.stamp=animFrame+1};
 }
 int steps=animFrame+1-t->stamp;
 t->stamp=animFrame+1;t->x=x;t->y=y;
 bool run=set==SET_PLAYER&&frame>=9&&frame<18,ran=set==SET_PLAYER&&t->frame>=9&&t->frame<18;
 if(frame!=t->frame){
  if(run){
   // Each game drawing lasts a few ticks. The run itself is one even cycle.
   if(!ran)t->stride=t->half*RUN_CELLS/2;
   t->moving=true;
  }else if(frame>=3&&frame<9){
   t->half=(frame-3)&1;t->moving=true;
  }else{
   bool step=t->frame>=3&&t->frame<9&&frame==(t->frame-3)/2;
   if(step)t->beat=t->age<1?1:t->age>12?12:t->age;
   t->moving=step;
  }
  t->frame=frame;t->age=0;
 }else t->age+=steps;
 if(run){
  // A run held against a wall keeps the same drawing for long.
  if(t->age<12)t->stride+=steps;
  return 3*(N+1)+(frame-9)/3*RUN_CELLS+t->stride%RUN_CELLS;
 }
 if(set==SET_PLAYER&&frame>=18)return 3*(N+1)+3*RUN_CELLS+frame-18;
 if(frame==9)return 3*(N+1);
 int d=frame<3?frame:(frame-3)/2;
 bool step=frame>=3;
 if(!step&&(!t->moving||t->age>=t->beat))return d*(N+1);
 int beat=step?(t->beat>8?8:t->beat):t->beat,age=t->age>=beat?beat-1:t->age;
 int k=t->half*N/2+(step?0:N/4)+age*(N/4)/beat;
 return d*(N+1)+1+k;
}

typedef struct {
 const Look* look;
 int sheet,cell,x,y,dx,dy,cw,ch,bank,prio[2];
 bool flip,mirror,person;
 uint8_t mask[48*48];
} Actor;
static Actor actors[48];
static int actorCount;
static int actorPixel(const Actor* a,const uint8_t* rom,int x,int y){
 int w=a->look->w,h=a->look->h;
 if((unsigned)x>=(unsigned)w||(unsigned)y>=(unsigned)h)return 0;
 if(a->flip)x=w-1-x;
 if(a->mirror)y=h-1-y;
 const uint8_t* p=rom+(a->look->at&0xffffff);
 return p[(y/8*(w/8)+x/8)*32+y%8*4+x%8/2]>>(4*(x&1))&15;
}
static void findCast(struct GBA* g,const uint8_t* rom){
 actorCount=0;
 // Loading a state restarts the clock: older positions no longer count.
 static int last;
 if(animFrame<last)memset(tracks,0,sizeof tracks);
 last=animFrame;
 if(!looksReady)findActors(rom);
 const uint8_t* v=(const uint8_t*)g->video.vram+65536;
 const char* want=NULL;
 static const uint8_t wide[3][4]={{8,16,32,64},{16,32,32,64},{8,8,16,32}},tall[3][4]={{8,16,32,64},{8,8,16,32},{16,32,32,64}};
 static uint8_t used[128];
 memset(used,0,sizeof used);
 for(int j=0;j<128&&actorCount<48;j++){
  const uint16_t* o=g->video.oam.raw+4*j;
  int affine=o[0]>>8&1,shape=o[0]>>14,size=o[1]>>14,tile=o[2]&1023;
  if(used[j]||(!affine&&(o[0]&0x200))||(affine&&(o[0]&0x200))||(o[0]&0x2000)||shape>2)continue;
  int w=wide[shape][size],h=tall[shape][size];
  if(w<16||w>32||tile*32+128>32768)continue;
  const uint8_t* p=v+tile*32;
  const Look* look=NULL;
  for(int i=lookTable[lookHash(p)];i>=0;i=looks[i].next){
   int n=looks[i].w*looks[i].h/2;
   if(looks[i].w==w&&h<=looks[i].h&&tile*32+n<=32768&&!memcmp(rom+(looks[i].at&0xffffff),p,n)){look=&looks[i];break;}
  }
  if(!look)continue;
  Actor* a=&actors[actorCount];
  a->look=look;a->bank=o[2]>>12;a->prio[0]=a->prio[1]=o[2]>>10&3;
  a->x=o[1]&511;a->y=o[0]&255;
  if(a->x>=256)a->x-=512;
  if(a->y>=160)a->y-=256;
  a->flip=!affine&&(o[1]&0x1000);
  a->mirror=affine||(o[1]&0x2000);
  if(affine){
   // Reflections in water use an upside-down matrix.
   const uint16_t* m=g->video.oam.raw+((o[1]>>9&31)*16);
   if((int16_t)m[15]>-200||(int16_t)m[15]< -320)continue;
   a->flip=(int16_t)m[3]<0;
  }
  // Pieces of the same character, used when grass or a bridge splits it.
  int tiles=look->w*look->h/64;
  if(h<look->h)for(int k=j+1;k<128&&k<j+4;k++){
   const uint16_t* q=g->video.oam.raw+4*k;
   int t=(q[2]&1023)-tile;
   if(t<=0||t>=tiles||(q[2]>>12)!=a->bank)break;
   used[k]=1;a->prio[1]=q[2]>>10&3;
  }
  int set=cast[look->who].set,s=sheetFind(cast[look->who].sheet);
  if(s<0){want=cast[look->who].sheet;continue;}
  sheets[s].stamp=fieldClock;
  a->sheet=s;
  a->person=set!=SET_THING;
  a->cw=set==SET_THING?look->w:sheets[s].wide/4;
  a->ch=set==SET_THING?look->h:a->cw==48?48:36;
  int foot=a->cw==48?14:4;
  a->dx=(look->w-a->cw)/2;
  a->dy=a->person?look->h-1+foot-a->ch:0;
  if(a->mirror&&a->person)a->dy=look->h-a->ch-a->dy;
  a->cell=set==SET_THING?look->cell:actorCell(look->who,look->frame,a->x,a->y);
  if(a->cell>=sheets[s].cells)continue;
  actorCount++;
 }
 sheetWanted=want;
}
// Marks the pixels where a background or a text box covers a sprite.
static bool actorCovered(const uint8_t* bytes,const uint16_t* v,const uint16_t* io,int prio,int x,int y){
 if((io[0]&256)&&io[4]==0x1f08){
  int a=(x+io[8])&255,b=(y+io[9])&255;
  if(fieldIndex(bytes+32768,v[0x7c00+(b>>3)*32+(a>>3)],a,b))return true;
 }
 int u=(x+io[10])&255,w=(y+io[11])&255,o=(w>>3)*32+(u>>3);
 if(prio>=2&&fieldIndex(bytes,v[0x7400+o],u,w))return true;
 return prio>=3&&fieldIndex(bytes,v[0x7000+o],u,w);
}
static void maskCast(struct GBA* g,const uint8_t* rom,uint8_t* erase){
 const uint16_t *v=g->video.vram,*io=g->memory.io;
 const uint8_t* bytes=(const uint8_t*)v;
 static uint8_t claim[38400];
 memset(claim,0,sizeof claim);
 for(int i=0;i<actorCount;i++){
  const Actor* a=&actors[i];
  if(a->mirror)continue;
  for(int y=0;y<a->look->h;y++)for(int x=0;x<a->look->w;x++){
   int X=a->x+x,Y=a->y+y;
   if((unsigned)X<240&&(unsigned)Y<160&&actorPixel(a,rom,x,y))claim[Y*240+X]=1;
  }
 }
 for(int i=0;i<actorCount;i++){
  Actor* a=&actors[i];
  int w=a->look->w,h=a->look->h;
  uint16_t colors[16];
  for(int c=1;c<16;c++)colors[c]=mColorFrom555(g->video.palette[256+a->bank*16+c]);
  uint8_t state[32][32];   // 0 empty, 1 seen, 2 hidden
  for(int y=0;y<h;y++)for(int x=0;x<w;x++){
   int X=a->x+x,Y=a->y+y,p=actorPixel(a,rom,x,y);
   state[y][x]=0;
   if((unsigned)X>=240||(unsigned)Y>=160)continue;
   int k=Y*240+X;
   if(a->mirror){
    // The ripple moves the reflection by a pixel, so match any of its colours.
    bool near=p||actorPixel(a,rom,x-1,y)||actorPixel(a,rom,x+1,y);
    if(near&&!claim[k])for(int c=1;c<16;c++)if(frame565[k]==colors[c]){erase[k]=1;break;}
    continue;
   }
   if(!p)continue;
   if(frame565[k]==colors[p]){state[y][x]=1;erase[k]=1;}
   else{
    // Hidden by another HD character: that one is painted later anyway.
    bool other=false;
    if(claim[k])for(int j=0;j<actorCount&&!other;j++){
     const Actor* b=&actors[j];
     int q=j==i||b->mirror?0:actorPixel(b,rom,X-b->x,Y-b->y);
     other=q&&frame565[k]==(uint16_t)mColorFrom555(g->video.palette[256+b->bank*16+q]);
    }
    state[y][x]=other?1:2;
   }
  }
  for(int y=0;y<a->ch;y++)for(int x=0;x<a->cw;x++){
   int sx=x+a->dx,sy=y+a->dy,X=a->x+sx,Y=a->y+sy,s=0;
   if((unsigned)X>=240||(unsigned)Y>=160){a->mask[y*a->cw+x]=255;continue;}
   if(a->mirror){a->mask[y*a->cw+x]=actorCovered(bytes,v,io,3,X,Y)?0:255;continue;}
   int row=sy<0?0:sy>=h?h-1:sy;
   for(int r=0;r<12&&!s;r++){
    if((unsigned)(sx-r)<(unsigned)w)s=state[row][sx-r];
    if(!s&&(unsigned)(sx+r)<(unsigned)w)s=state[row][sx+r];
   }
   if(s!=2||!((unsigned)sx<(unsigned)w&&(unsigned)sy<(unsigned)h&&state[sy][sx]))
    if(actorCovered(bytes,v,io,a->prio[sy>=h/2],X,Y))s=2;
   a->mask[y*a->cw+x]=s==2?0:255;
  }
 }
}
static inline int maskAt(const Actor* a,int px,int py){   // HD pixel inside the cell, 0..256
 int x=px*64+32-128,y=py*64+32-128;                       // 1/256 of a GBA pixel
 int fx=x&255,fy=y&255;x>>=8;y>>=8;
 int x1=x+1,y1=y+1,W=a->cw,H=a->ch;
 x=x<0?0:x;y=y<0?0:y;x1=x1>=W?W-1:x1;y1=y1>=H?H-1:y1;
 int t=a->mask[y*W+x]*(256-fx)+a->mask[y*W+x1]*fx,b=a->mask[y1*W+x]*(256-fx)+a->mask[y1*W+x1]*fx;
 int m=(t*(256-fy)+b*fy)>>16;
 m=(m-96)*4;
 return m<0?0:m>256?256:m;
}
static void drawCast(uint32_t* dst,bool tone,const int* gain,const int* offset){
 for(int pass=0;pass<3;pass++)for(int i=actorCount-1;i>=0;i--){
  Actor* a=&actors[i];
  int set=cast[a->look->who].set;
  if((pass==0)!=a->mirror)continue;
  int left=(a->x+a->dx)*4,top=(a->y+a->dy)*4;
  if(pass==1){
   // Contact shadow on the ground.
   if(set==SET_SURF||set==SET_LIE||a->look->who==CAST-1||!strncmp(cast[a->look->who].sheet,"Swimmer",7)||!strcmp(cast[a->look->who].sheet,"TuberMWater"))continue;
   int cx=(a->x+a->look->w/2)*4,cy=(a->y+a->look->h-1)*4-4,rx=set==SET_BIKE||a->look->w==32?36:27,ry=11;
   // People are drawn at 90%, see tools/Stature.java.
   if(a->person){rx=(rx*9+5)/10;ry=10;}
   for(int y=cy-ry;y<=cy+ry;y++)for(int x=cx-rx;x<=cx+rx;x++){
    if((unsigned)x>=FIELD_W||(unsigned)y>=FIELD_H)continue;
    int d=(x-cx)*(x-cx)*256/(rx*rx)+(y-cy)*(y-cy)*256/(ry*ry);
    if(d>=256)continue;
    int px=x-left,py=y-top;
    if((unsigned)px>=(unsigned)a->cw*4||(unsigned)py>=(unsigned)a->ch*4)continue;
    int f=256-((256-d)*112*maskAt(a,px,py)>>16);
    uint32_t q=dst[y*FIELD_W+x];
    dst[y*FIELD_W+x]=0xff000000u|((q&0xff00ff)*f>>8&0xff00ff)|((q&0xff00)*f>>8&0xff00);
   }
   continue;
  }
  const Cell* c=&sheets[a->sheet].cell[a->cell];
  const uint32_t* src=sheets[a->sheet].pixels+c->at;
  int W=a->cw*4,H=a->ch*4;
  for(int y=0;y<c->h;y++){
   int py=a->mirror?H-1-(c->y+y):c->y+y,Y=top+py;
   if((unsigned)Y>=FIELD_H)continue;
   int wave=a->mirror?(int)(2.5f*sinf(Y*.13f+animFrame*.09f)):0;
   for(int x=0;x<c->w;x++){
    uint32_t p=src[y*c->w+x];
    int al=p>>24;
    if(al<4)continue;
    int px=a->flip?W-1-(c->x+x):c->x+x,X=left+px+wave;
    if((unsigned)X>=FIELD_W)continue;
    al=al*maskAt(a,px,py)>>8;
    if(a->mirror)al=al*90>>8;
    if(!al)continue;
    int R=p>>16&255,G=p>>8&255,B=p&255;
    if(tone){R=fieldChannel((R*gain[0]+offset[0])>>8);G=fieldChannel((G*gain[1]+offset[1])>>8);B=fieldChannel((B*gain[2]+offset[2])>>8);}
    uint32_t* o=dst+Y*FIELD_W+X;
    int r=*o&255,gg=*o>>8&255,b=*o>>16&255;
    al+=al>>7;
    *o=fieldColor(r+((R-r)*al>>8),gg+((G-gg)*al>>8),b+((B-b)*al>>8));
   }
  }
 }
}
