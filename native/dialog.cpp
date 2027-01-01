#include <stddef.h>
#include <stdint.h>

bool decode(const uint8_t* rom, size_t size, char* out, size_t capacity) {
    if(size != 16777216 || !capacity) return false;
    for(int i=0;i<4;i++) if(rom[172+i]!="BPRE"[i]) return false;
    unsigned sum=25;
    for(int i=160;i<=189;i++) sum+=rom[i];
    if((sum&255) || rom[188]!=1) return false;
    size_t n=0;
    // Primeiro diálogo de teste na tradução enviada, incluindo a interjeição inicial.
    for(size_t p=0x172cdf;p<0x172d09;p++){
        auto c=rom[p];
        if(c==255){out[n]=0; return n>0;}
        char a=0;
        if(c>=187 && c<=238) a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"[c-187];
        else if(c==0) a=' ';
        else if(c==171) a='!';
        else if(c==254) a='\n';
        else if(c==250) a='\f';
        else if(c==27 || c==28){
            if(n+2>=capacity) return false;
            out[n++]=char(0xc3);
            a=char(c==27?0xa9:0xaa);
        } else return false;
        if(n+1>=capacity) return false;
        out[n++]=a;
    }
    return false;
}
#ifdef __ANDROID__
#include <jni.h>
extern "C" JNIEXPORT jstring JNICALL
Java_br_firered_Main_dialog(JNIEnv* env, jobject, jbyteArray bytes){
    if(!bytes) return nullptr;
    auto size=env->GetArrayLength(bytes);
    auto data=env->GetByteArrayElements(bytes,nullptr);
    if(!data) return nullptr;
    char text[128];
    bool ok=decode(reinterpret_cast<uint8_t*>(data),size,text,sizeof(text));
    env->ReleaseByteArrayElements(bytes,data,JNI_ABORT);
    return ok?env->NewStringUTF(text):nullptr;
}
#else
#include <cstdio>
#include <cstring>
#include <cassert>
int main(int argc,char** argv){
    static uint8_t rom[16777217];
    if(argc!=2) return 2;
    FILE* f=fopen(argv[1],"rb");
    if(!f) return 2;
    auto size=fread(rom,1,sizeof(rom),f);
    fclose(f);
    char text[128];
    if(!decode(rom,size,text,sizeof(text))) return 1;
    puts(text);
    assert(!strcmp(text,"Ei! Você tem POKéMON!\nSim!\fBora batalhar!"));
    assert(!decode(rom,size-1,text,sizeof(text)));
    assert(!decode(rom,size,text,4));
    rom[189]^=1;
    assert(!decode(rom,size,text,sizeof(text)));
}
#endif
