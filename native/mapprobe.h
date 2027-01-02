// Test only. Puts one screen of a map in VRAM the way the game does and draws
// it, so that the field compositor can be checked on every layout.
static void unpack(const uint8_t* in,uint8_t* out,unsigned limit){
 unsigned size=in[1]|in[2]<<8|in[3]<<16,n=0;
 in+=4;
 if(size>limit)size=limit;
 while(n<size){
  int flags=*in++;
  for(int i=7;i>=0&&n<size;i--){
   if(flags>>i&1){
    int back=((in[0]&15)<<8|in[1])+1,len=(in[0]>>4)+3;in+=2;
    while(len--&&n<size){out[n]=out[n-back];n++;}
   }else out[n++]=*in++;
  }
 }
}
JNIEXPORT jint JNICALL Java_br_firered_Maps_show(JNIEnv* e,jclass c,jint layout,jint cx,jint cy,jint px,jint py,jint fade){
 struct GBA* g=core->board;
 struct GBAVideoRenderer* r=g->video.renderer;
 const uint8_t* rom=(const uint8_t*)g->memory.rom;
 uint16_t* v=g->video.vram;
 unsigned sets[2]={rom32(rom,layout+16),rom32(rom,layout+20)};
 memset(v,0,0x10000);
 for(int i=0;i<2;i++){
  const uint8_t* tiles=rom+(rom32(rom,sets[i]+4)&0xffffff);
  unsigned room=i?384*32:640*32;
  if(rom[sets[i]&0xffffff])unpack(tiles,(uint8_t*)v+i*640*32,room);
  else memcpy((uint8_t*)v+i*640*32,tiles,room);
  const uint8_t* pal=rom+(rom32(rom,sets[i]+8)&0xffffff);
  for(int k=i?112:0;k<(i?208:112);k++){
   int q=pal[2*k]|pal[2*k+1]<<8,s=0;
   for(int b=0;b<15;b+=5)s|=((q>>b&31)*(16-fade)/16)<<b;
   if(!k)s=0;
   g->video.palette[k]=s;r->writePalette(r,k*2,s);
  }
 }
 int w=rom32(rom,layout),h=rom32(rom,layout+4);
 const uint8_t* cells=rom+(rom32(rom,layout+12)&0xffffff);
 for(int j=0;j<16;j++)for(int i=0;i<16;i++){
  int x=cx+i,y=cy+j;
  x=x<0?0:x>=w?w-1:x;y=y<0?0:y>=h?h-1:y;
  const uint8_t* cell=cells+2*(y*w+x);
  int id=(cell[0]|cell[1]<<8)&1023,n=id<640?id:id-640;
  unsigned set=sets[id>=640];
  const uint8_t* m=rom+(rom32(rom,set+12)&0xffffff)+n*16;
  int type=rom32(rom,rom32(rom,set+20)+n*4)>>29&3;
  for(int k=0;k<4;k++){
   int o=j*64+i*2+(k&1)+(k>>1)*32,a=m[2*k]|m[2*k+1]<<8,b=m[8+2*k]|m[9+2*k]<<8;
   v[0x7800+o]=type==0?0x3014:a;v[0x7000+o]=type==0?a:type==1?b:0;v[0x7400+o]=type==1?0:b;
  }
 }
 for(int i=0;i<0x10000;i+=2)r->writeVRAM(r,i);
 for(int i=0;i<512;i++)g->video.oam.raw[i]=i%4==0?0x200:0;
 r->writeOAM(r,0);for(int i=0;i<512;i++)r->writeOAM(r,i);
 uint16_t* io=g->memory.io;
 static const int regs[]={0,4,5,6,7,8,9,10,11,12,13,14,15};
 int vals[]={0x1e40,0,0x1d01,0x1c02,0x1e03,0,0,px,py,px,py,px,py};
 for(int i=0;i<13;i++){io[regs[i]]=vals[i];r->writeVideoRegister(r,regs[i]*2,vals[i]);}
 io[0x50/2]=0;r->writeVideoRegister(r,0x50,0);
 g->memory.wram[headerWord]=layout;
 biome=-1;
 for(int n=0;n<2;n++){for(int y=0;y<160;y++)r->drawScanline(r,y);r->finishFrame(r);}
 const void* pic;size_t stride;r->getPixels(r,&stride,&pic);
 for(int y=0;y<160;y++)memcpy(frame565+y*240,(const uint16_t*)pic+y*stride,480);
 return fieldMatches;
}
// Puts frame number `i` of the character list in sprite `slot`, on the map that
// show() left on screen. Returns the character, or -1 after the last one.
JNIEXPORT jint JNICALL Java_br_firered_Maps_person(JNIEnv* e,jclass c,jint i,jint slot,jint x,jint y,jint flip,jint prio){
 struct GBA* g=core->board;
 struct GBAVideoRenderer* r=g->video.renderer;
 const uint8_t* rom=(const uint8_t*)g->memory.rom;
 if(!looksReady)findActors(rom);
 if(i<0||i>=lookCount)return -1;
 const Look* k=&looks[i];
 static unsigned table;
 for(unsigned p=0x300000,n=0;p<0x500000&&!table;p+=4,n=0){
  while(n<10&&rom[p+8*n+3]==8&&rom[p+8*n+5]==0x11&&!rom[p+8*n+6]&&!rom[p+8*n+7])n++;
  if(n==10)table=p;
 }
 int tag=0x1100;
 static unsigned list;
 static const uint8_t first[]={0xff,0xff,0x00,0x11,0x02,0x11,0x00,0x02,16,0,32,0};
 if(!list){
  unsigned red=0;
  for(unsigned p=0x300000;!red;p+=4)if(!memcmp(rom+p,first,sizeof first))red=p|0x08000000;
  for(unsigned p=0x300000;!list;p+=4)if(rom32(rom,p)==red)list=p;
 }
 if(k->who<CAST-1)tag=rom32(rom,rom32(rom,list+4*k->who))>>16;
 unsigned pal=0;
 for(unsigned p=table;rom[p+5]==0x11&&!pal;p+=8)if((rom[p+4]|rom[p+5]<<8)==tag)pal=rom32(rom,p);
 int tile=slot*16,bank=slot%16;
 memcpy((uint8_t*)g->video.vram+65536+tile*32,rom+(k->at&0xffffff),k->w*k->h/2);
 for(int n=0;n<k->w*k->h/2;n+=2)r->writeVRAM(r,65536+tile*32+n);
 if(pal)for(int n=0;n<16;n++){
  int q=rom[(pal&0xffffff)+2*n]|rom[(pal&0xffffff)+2*n+1]<<8;
  g->video.palette[256+bank*16+n]=q;r->writePalette(r,(256+bank*16+n)*2,q);
 }
 int shape=k->w==k->h?0:k->w>k->h?1:2,size=k->w==16&&k->h==16?1:2;
 uint16_t* o=g->video.oam.raw+4*slot;
 o[0]=(y&255)|shape<<14;o[1]=(x&511)|(flip?0x1000:0)|size<<14;o[2]=tile|prio<<10|bank<<12;
 for(int n=0;n<3;n++)r->writeOAM(r,4*slot+n);
 return k->who<<8|k->frame;
}
// Draws the screen again after person().
JNIEXPORT void JNICALL Java_br_firered_Maps_redraw(JNIEnv* e,jclass c){
 struct GBA* g=core->board;
 struct GBAVideoRenderer* r=g->video.renderer;
 uint16_t* io=g->memory.io;
 io[0]=0x1e40;r->writeVideoRegister(r,0,io[0]);
 for(int n=0;n<2;n++){for(int y=0;y<160;y++)r->drawScanline(r,y);r->finishFrame(r);}
 const void* pic;size_t stride;r->getPixels(r,&stride,&pic);
 for(int y=0;y<160;y++)memcpy(frame565+y*240,(const uint16_t*)pic+y*stride,480);
}
JNIEXPORT void JNICALL Java_br_firered_Maps_clock(JNIEnv* e,jclass c,jint frame){animFrame=frame;}

// Exercise the same window registers used by Rock Tunnel, with a small
// rectangular opening so the lit and dark pixel counts are predictable.
JNIEXPORT jint JNICALL Java_br_firered_Flash_probe(JNIEnv* e,jclass c,jint keys){
 struct GBA* g=core->board;
 struct GBAVideoRenderer* r=g->video.renderer;
 uint16_t* io=g->memory.io;
 int reg[]={0x40,0x44,0x48,0x4a,0}, val[]={0x6090,0x3868,0x1f1f,0x101,0x3e40};
 for(int k=0;k<5;k++){io[reg[k]/2]=val[k];r->writeVideoRegister(r,reg[k],val[k]);}
 buttons=keys;
 bool lit=lightFrame(g,keys);
 for(int n=0;n<2;n++){for(int y=0;y<160;y++)r->drawScanline(r,y);r->finishFrame(r);}
 const void* pic;size_t stride;r->getPixels(r,&stride,&pic);
 int visible=0;
 for(int y=0;y<160;y++)for(int x=0;x<240;x++)
  visible+=((const uint16_t*)pic)[y*stride+x]!=0;
 if(lit)endLightFrame(g);
 return visible | (buttons<<16);
}
