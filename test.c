#include <stdio.h>
#include <assert.h>
#include <stdint.h>
extern int beginGame(const void*),playFrame(int),probe(unsigned,const unsigned char*,int);
extern uint16_t frame565[];
static unsigned char rom[1<<24],map[4096];
int main(int argc,char**argv){
 assert(argc==3);
 assert(fread(rom,1,sizeof rom,stdin)==sizeof rom);
 assert(beginGame(rom));
 for(int i=0;i<1200;i++)playFrame(i%12<5?256:0);
 int changed=0;
 for(int i=1;i<38400;i++) changed+=frame565[i]!=frame565[0];
 assert(changed>1000);
 unsigned layouts[]={0x310594,0x2e9454,0x2e80ac,0x2e8f50,0x2e8498,0x2e8b2c,0x2e9d6c,0x2ea3f0,0x2ea7d4,0x2e7790};
 for(int i=0;i<10;i++){
  FILE* fp=fopen(argv[i?2:1],"rb");assert(fp&&fread(map,1,4096,fp)==4096);fclose(fp);
  int hits=probe(0x8000000|layouts[i],map,i?5+i:0);
  fprintf(stderr,"map %x: %d pixels\n",layouts[i],hits);
  assert(hits==38400);
 }
}
