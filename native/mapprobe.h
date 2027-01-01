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
