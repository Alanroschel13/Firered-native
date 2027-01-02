// Used only by Linux renderer tests.
#ifndef __ANDROID__
int probe(unsigned layout,const unsigned char* tiles,int scene){
 struct GBA* g=core->board;
 struct GBAVideoRenderer* r=g->video.renderer;
 unsigned char* v=(unsigned char*)g->video.vram;
 memcpy(v+0xd000,tiles,4096);
 g->memory.wram[headerWord]=layout;
 biome=detect(v,g->memory.wram);
 if(biome!=scene)return -1;
 memset(atlas[scene],0x47,sizeof atlas[scene]);paintScene(scene,5);
 r->writeVideoRegister(r,0,0x800);
 r->writeVideoRegister(r,14,0x5a0b);
 for(int n=0;n<3;n++){
  for(int y=0;y<160;y++)r->drawScanline(r,y);
  r->finishFrame(r);
 }
 const void* pic;size_t stride;r->getPixels(r,&stride,&pic);
 int hits=0;
 for(int y=0;y<160;y++)for(int x=0;x<240;x++)
  if(((uint16_t*)pic)[y*stride+x]==surface[y][x])hits++;
 return hits;
}
#endif
#ifndef __ANDROID__
int layoutAt(void){
 struct GBA* g=core->board;
 return g->memory.wram[headerWord];
}
#endif
