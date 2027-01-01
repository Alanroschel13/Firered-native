#include <stdio.h>
#include <assert.h>
#include <stdlib.h>
extern int beginGame(const void*),playFrame(int),layoutAt(void);
static unsigned char rom[1<<24];
int main(){
 assert(fread(rom,1,sizeof rom,stdin)==sizeof rom);
 assert(beginGame(rom));
 const char* seq="a4500 b90 r70 u70 w90 w80 r70 u90 w90 b15 w25 r70 u90 w90 r50 w100 d10 r60 w100 u8 w20 r12 w140 u25 w15 r28 w140 d54 w18 r29 w25 u80 w150 l14 w20 u65 w150 l16 w20 u60 w20 r45 w150 u24 w22 r35 w180 d27 w22 r44 w25 u70 w160 d40 w18 l18 w20 u68 w120 r16 w20 u70 w135 d26 w20 l10 w20 u70 w135 r6 w20 r5 w22 u65 w126 d18 w20 l6 w20 l5 w22 u55 w160 w100 d24 w15 l9 w21 l8 w21 u45 w140 d32 w20 l12 w20 r9 w20 u33 w160 l30 w170 d63 w25 l71 w22 d80 w120 l25 w20 d46 w140 r92 w25 u147 a450 a1900 d16 w22 r45 w15 u10 a740 a1100 b160 w40 d22 w22 r45 w15 u9 w20 b9 w30 b9 w30 b9 w30 d22 w20 r43 w16 u8 w18 a600 a1200 d95 a720 b12 w24 b12 w30 l34 w25 d90 a930";
 int last=-1;
 while(*seq){
  char key=*seq++;char *end;int n=strtol(seq,&end,10);seq=end+(*end==' ');
  int pad=key=='d'?32:key=='u'?16:key=='r'?128:key=='l'?64:key=='b'?1:0;
  for(int i=0;i<n;i++)last=playFrame(key=='a'&&i%12<5?256:pad);
 }
 printf("scene=%d layout=%x\n",last,layoutAt());assert(last==14&&layoutAt()==0x082e7790);
}
