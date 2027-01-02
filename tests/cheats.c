#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdbool.h>
#include <string.h>
#include "../native/cheats.h"
static unsigned tableShift;
#include "../native/trade.h"

int main(void) {
  static uint8_t ram[0x40000], initial[0x40000];
  ram[0x23be4] = 4;
  for (int i=0;i<4;++i) {
    uint8_t *mon=ram+0x23bfc+88*i;
    mon[0]=7; mon[40]=mon[44]=22; mon[42]=6;
    memset(mon+24,6,8);
  }
  memcpy(initial,ram,sizeof ram);
  for (cheatMask=0;cheatMask<256;cheatMask++){
    CheatFrame f={0};
    applyCheats(&f,ram,true);
    assert(ram[0x386f8]==(cheatMask&1));
    for (int i=0;i<4;i++){
      uint8_t *mon=ram+0x23bfc+88*i;
      const int flags[]={0,4,8,16,4,8,32,64};
      for(int j=0;j<8;j++)assert(mon[24+j]==(!(i&1)&&(cheatMask&flags[j])?12:6));
      assert(readPair(mon+2)==((i%2==0&&(cheatMask&128))?999:0));
      assert(readPair(mon+4)==((i%2==1&&(cheatMask&128))?1:0));
    }
    undoCheats(&f);
    assert(!memcmp(ram,initial,sizeof ram));
    applyCheats(&f,ram,false);
    assert(f.count==(cheatMask&1));
    undoCheats(&f);
    for(int n=0;n<20;n++) assert(cheatButtons(257)==((cheatMask&2)&&n%10>=4?1:257));
    cheatButtons(0);
  }
  // Active, healthy bench, egg, fainted, max level, empty.
  for (int i = 0; i < 5; ++i) {
    uint8_t *mon = ram + 0x2429c + 100*i;
    mon[19] = i == 2 ? 6 : 2;
    mon[84] = i == 4 ? 100 : 20;
    mon[86] = i == 3 ? 0 : 12;
  }
  for (cheatMask = 0; cheatMask < 2048; ++cheatMask) {
    int32_t regs[16] = {0x02023d68};
    regs[4] = 1;
    ram[0x23d68] = 31;
    rewardHook(0x080221DC, regs, ram);
    rewardHook(0x08022478, regs, ram);
    rewardHook(0x0802DC18, regs, ram);
    assert(regs[4] == ((cheatMask & TEAM_EXP) ? 3 : 1));
    assert(readPair(ram + 0x23d68) == ((cheatMask & DOUBLE_EXP) ? 62 : 31));
    assert(regs[6] == ((cheatMask & ALWAYS_CATCH) ? 255 : 0));
  }
  // L+R without the routines: the game gets its buttons and the player a notice.
  bool call;
  cheatMask = TRADE_EVOLUTION; trade.missing = NO_BEGIN;
  assert(tradeFrame(3072, NULL, ram, NULL, &call) == 3072 && !call && trade.notice == (TRADE_UNAVAILABLE | NO_BEGIN << 4));
  cheatMask = 0; trade.notice = 0; trade.held = false;
  assert(tradeFrame(3072, NULL, ram, NULL, &call) == 3072 && !call && !trade.notice);
  puts("256 frame combinations and 2048 reward combinations OK");
}
