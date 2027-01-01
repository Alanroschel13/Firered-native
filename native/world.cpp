#include <stdint.h>
#include <string.h>
static unsigned char rom[1<<24],tiles[32768];
static int pixels[384*320],hero[9*512];
static int word(int i){return rom[i]+256*rom[i+1];}
static int color(int p){
 int c=word(p);
 return 0xff000000u|((c&31)*255/31<<16)|((c>>5&31)*255/31<<8)|(c>>10&31)*255/31;
}
static void unpack(int p,int i){
 int end=i+word(p+1);p+=4;
 while(i<end){
  int flags=rom[p++];
  for(int f=128;f&&i<end;f>>=1){
   if(flags&f){
    int a=rom[p++],d=(a%16)*256+rom[p++]+1;
    for(int n=3+a/16;n--&&i<end;i++) tiles[i]=tiles[i-d];
   }else tiles[i++]=rom[p++];
  }
 }
}
static int layouts[]={0x2ef5e8,0x2e7328,0x2e7424,0x2e7790,0x2e754c};
static int ptr(int p){return word(p)+rom[p+2]*65536;}
static int w,h,base;
static int block(int x,int y){return word(base+2*(x+y*w));}
static void render(int id){
 int layout=layouts[id],a=ptr(layout+16),b=ptr(layout+20);
 w=word(layout);h=word(layout+4);base=ptr(layout+12);
 memset(pixels,0,sizeof pixels);memset(tiles,0,sizeof tiles);
 unpack(ptr(a+4),0); unpack(ptr(b+4),640*32);
 for(int y=0;y<h*16;y++)for(int x=0;x<w*16;x++){
  int m=block(x/16,y/16)&1023;
  int p=m<640?ptr(a+12)+m*16:ptr(b+12)+(m-640)*16;
  for(int l=0;l<2;l++){
   int t=word(p+8*l+2*((x/8&1)+2*(y/8&1)));
   int u=(x&7)^((t&1024)?7:0),v=(y&7)^((t&2048)?7:0);
   int c=tiles[(t&1023)*32+4*v+u/2]>>(4*(u&1))&15;
   int pal=t>>12;
   if(c||!l)pixels[y*384+x]=color((pal<7?ptr(a+8):ptr(b+8))+32*pal+2*c);
  }
 }
 for(int i=0;i<9*512;i++){
  int x=i%16,y=i/16;
  int c=rom[0x36dc90+y/8*64+x/8*32+y%8*4+x%8/2]>>(4*(x&1))&15;
  hero[i]=c?color(0x36da90+2*c):0;
 }
}
#ifndef __ANDROID__
#include <stdio.h>
int main(int argc,char** argv){fread(rom,1,sizeof rom,stdin);render(argc>1?argv[1][0]-48:0);fwrite(pixels,1,sizeof pixels,stdout);fwrite(hero,1,sizeof hero,stdout);}
#endif
#ifdef __ANDROID__
#include <jni.h>
extern "C" JNIEXPORT void JNICALL Java_br_firered_Main_load(JNIEnv* e,jclass,jbyteArray bytes){
 e->GetByteArrayRegion(bytes,0,sizeof rom,(jbyte*)rom);
}
extern "C" JNIEXPORT void JNICALL Java_br_firered_Main_drawMap(JNIEnv* e,jclass,jint id,jintArray buffer,jintArray sprites,jintArray walls){
 if(id<0||id>4)return;
 render(id);
 int data[480]={};
 for(int y=0;y<h;y++)for(int x=0;x<w;x++)
  data[y*24+x]=(block(x,y)&3072)||(!id&&x>=7&&x<=10&&y>=17);
 e->SetIntArrayRegion(buffer,0,384*320,pixels);
 e->SetIntArrayRegion(sprites,0,9*512,hero);
 e->SetIntArrayRegion(walls,0,480,data);
}
#endif
