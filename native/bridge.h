#include "scene.h"
#include "cheats.h"
#include "trade.h"
#include "nature.h"
static int buttons;
uint16_t frame565[160*240];
static int16_t pcm[8192];
static int used;
static bool envFn(unsigned cmd,void* val){return cmd==RETRO_ENVIRONMENT_SET_PIXEL_FORMAT;}
static void pollFn(void){}
static int16_t keyFn(unsigned port,unsigned dev,unsigned index,unsigned id){return id<16?((buttons>>id)&1):0;}
static void videoFn(const void* buf,unsigned w,unsigned h,size_t pitch){
 if(buf&&w==240&&h==160)for(int y=0;y<160;y++)memcpy(frame565+y*240,(const char*)buf+y*pitch,480);
}
static size_t soundFn(const int16_t* buf,size_t n){
 if(used+2*n<=8192){memcpy(pcm+used,buf,n*4);used+=n*2;}return n;
}
// Flash is a display shortcut. The game masks the outside of WIN0 in Rock
// Tunnel. Expose the same layers there as inside, without changing the save,
// the party, the ROM or the game's GPU registers. Keep ordinary L elsewhere.
static bool tunnelLight, lightPending, chord;
static void resetLight(void){tunnelLight=lightPending=chord=false;}
static bool lightFrame(struct GBA* g,int input){
 unsigned layout=g->memory.wram[headerWord]+0x120b8-tableShift;
 const uint16_t* io=g->memory.io;
 if(layout!=0x0832520c && layout!=0x08326130){
  resetLight();
  return false;
 }
 if((io[0]&0x3ec7)!=0x3e40 || (io[5]&0xffbf)!=0x1d01 ||
    (io[6]&0xffbf)!=0x1c02 || (io[7]&0xffbf)!=0x1e03 ||
    (io[0x48/2]&31)!=31 || (io[0x4a/2]&31)!=1){
  lightPending=false;
  chord=(input&(KEY_L|KEY_R))!=0;
  return false;
 }
 // Wait for release: either shoulder may start the trade gesture.
 if(input&KEY_R){chord=true;lightPending=false;}
 if(input&KEY_L){
  buttons&=~KEY_L;
  lightPending=!chord;
 }else if(!(input&KEY_R)){
  if(lightPending&&!chord)tunnelLight=true;
  lightPending=chord=false;
 }
 if(!tunnelLight)return false;

 struct GBAVideoRenderer* r=g->video.renderer;
 r->writeVideoRegister(r,0x4a,(io[0x4a/2]&0xff00)|(io[0x48/2]&0x3f));
 return true;
}
static void endLightFrame(struct GBA* g){
 struct GBAVideoRenderer* r=g->video.renderer;
 r->writeVideoRegister(r,0x4a,g->memory.io[0x4a/2]);
}
int beginGame(const void* romBuf){
 resetLight();findTables(romBuf);looksReady=false;tradeBegin(romBuf);
 retro_set_environment(envFn);retro_set_video_refresh(videoFn);retro_set_audio_sample_batch(soundFn);
 retro_set_input_poll(pollFn);retro_set_input_state(keyFn);retro_init();
 struct retro_game_info info={.data=romBuf,.size=16777216};
 return retro_load_game(&info);
}
int playFrame(int input){
 used=0;
 struct GBA* machine=core->board;
 uint8_t* fast=(uint8_t*)machine->memory.iwram;
 bool call;
 buttons=cheatButtons(tradeFrame(input,(uint8_t*)machine->memory.rom,(uint8_t*)machine->memory.wram,fast,&call));
 if(!(animFrame%3)){
  biome=enabledScene&&((machine->memory.io[7]>>8)&31)==26?detect((const unsigned char*)machine->video.vram,machine->memory.wram):-1;
  if(biome>=0)paintScene(biome,animFrame);
 }
 CheatFrame changes;
 changes.count=0;
 if(cheatMask){
  bool combat=(cheatMask & 252u) && ((machine->memory.io[7]>>8)&31)==26 &&
   detect((const unsigned char*)machine->video.vram,machine->memory.wram)>=0;
  applyCheats(&changes,(uint8_t*)machine->memory.wram,combat);
 }
 animFrame++;
 bool lit=lightFrame(machine,input);
 retro_run();
 if(lit)endLightFrame(machine);
 if(call)tradeDone((uint8_t*)machine->memory.wram,fast);
 undoCheats(&changes);
 return biome;
}
#if defined(__ANDROID__) || defined(TEST_JNI)
#include <jni.h>
#include "field.h"
JNIEXPORT void JNICALL Java_br_firered_Campaign_setCheats(JNIEnv* e,jclass cls,jint mask){
 cheatMask=mask&4095u;
 rapidPhase=0;
}
// Result of the last L+R, once. See the names in trade.h.
JNIEXPORT jint JNICALL Java_br_firered_Campaign_tradeNotice(JNIEnv* e,jclass cls){
 int n=trade.notice;
 trade.notice=0;
 return n;
}
JNIEXPORT jbyteArray JNICALL Java_br_firered_Campaign_capture(JNIEnv* e,jclass cls){
 size_t len=retro_serialize_size();
 if(!len||len>8*1024*1024)return NULL;
 jbyteArray data=(*e)->NewByteArray(e,len);
 if(!data)return NULL;
 jbyte* out=(*e)->GetByteArrayElements(e,data,NULL);
 if(!out)return NULL;
 bool ok=retro_serialize(out,len);
 (*e)->ReleaseByteArrayElements(e,data,out,0);
 return ok?data:NULL;
}
JNIEXPORT jboolean JNICALL Java_br_firered_Campaign_restore(JNIEnv* e,jclass cls,jbyteArray data){
 if(!data)return 0;
 int len=(*e)->GetArrayLength(e,data);
 if(len<1024||len>8*1024*1024)return 0;
 jbyte* src=(*e)->GetByteArrayElements(e,data,NULL);
 if(!src)return 0;
 bool ok=retro_unserialize(src,len);
 (*e)->ReleaseByteArrayElements(e,data,src,JNI_ABORT);
 if(ok){resetLight();rapidPhase=buttons=used=animFrame=trade.wait=0;biome=-1;}
 return ok;
}
JNIEXPORT void JNICALL Java_br_firered_Campaign_advance(JNIEnv* e,jclass cls,jint keys,jint extra,jboolean fancy){
 enabledScene=fancy;
 for(int i=0;i<extra&&i<3;i++)playFrame(keys);
}
JNIEXPORT jboolean JNICALL Java_br_firered_Campaign_boot(JNIEnv* e,jclass cls,jbyteArray bytes,jshortArray art,jbyteArray save){
 jbyte* src=(*e)->GetByteArrayElements(e,bytes,NULL);
 if(!src)return 0;
 int ok=beginGame(src);
 (*e)->ReleaseByteArrayElements(e,bytes,src,JNI_ABORT);
 if(!ok)return 0;
 (*e)->GetShortArrayRegion(e,art,0,63*38400,(jshort*)atlas);
 if(save)(*e)->GetByteArrayRegion(e,save,0,131072,(jbyte*)savedata);
 return 1;
}
// Replaces the Flash contents and restarts the game from the title screen.
JNIEXPORT jboolean JNICALL Java_br_firered_Campaign_replaceSave(JNIEnv* e,jclass cls,jbyteArray save){
 if(!core||!save||(*e)->GetArrayLength(e,save)!=131072)return 0;
 (*e)->GetByteArrayRegion(e,save,0,131072,(jbyte*)savedata);
 retro_reset();
 resetLight();rapidPhase=buttons=used=animFrame=trade.wait=0;biome=-1;
 return 1;
}
JNIEXPORT jint JNICALL Java_br_firered_Campaign_step(JNIEnv* e,jclass cls,jint keys,jshortArray video,jshortArray audio,jboolean fancy){
 enabledScene=fancy;playFrame(keys);
 natureLabels((const uint8_t*)((struct GBA*)core->board)->memory.wram, frame565);
 (*e)->SetShortArrayRegion(e,video,0,38400,(jshort*)frame565);
 (*e)->SetShortArrayRegion(e,audio,0,used,pcm);return used;
}
JNIEXPORT void JNICALL Java_br_firered_Campaign_backup(JNIEnv* e,jclass cls,jbyteArray bytes){
 (*e)->SetByteArrayRegion(e,bytes,0,131072,(jbyte*)savedata);
}
#endif
#include "probe.h"

void fireRedBattleHook(uint32_t site, int32_t *regs) {
 struct GBA* machine=core->board;
 rewardHook(site,regs,(uint8_t*)machine->memory.wram);
}
