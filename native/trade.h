// Trade evolutions on request. L+R on the map evolves the first team member that
// would evolve when traded, through the game's own evolution scene.
#include "routines.h"
enum { TRADE_NONE = 1, TRADE_ITEM, TRADE_DEX, TRADE_UNAVAILABLE, TRADE_STARTED };
enum { KEY_L = 1024, KEY_R = 2048, EVERSTONE = 195, CALL_SIZE = 84, FREE = 1024 };
// What could not be found, for the message on the screen.
enum { NO_SPACE = 1, NO_MAIN = 2, NO_BEGIN = 4, NO_AFTER = 8, NO_CLEAN = 16, NO_RETURN = 32, NO_LOCK = 64, NO_TABLE = 128, NO_TEAM = 256 };
static struct {
  uint32_t call;    // free end of the ROM, holds the call below
  uint32_t begin, clean, back;                 // routines
  uint32_t main, after, lock, save, table;     // save: 0 when unknown
  uint32_t party, avatar, fade;
  uint32_t map, slot;                          // CB1 of the map, team member being evolved
  int wait, notice, missing;
  bool held, mute, uses;   // mute: L and R stay hidden until released
} trade;

static uint32_t wordAt(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static void putWord(uint8_t *p, uint32_t v) { for (int i = 0; i < 4; i++) p[i] = (uint8_t)(v >> 8 * i); }
// Thumb: pointer read by "ldr rX, [pc, n]" and target of "bl", or 0.
static uint32_t literal(const uint8_t *rom, uint32_t p) {
  unsigned op = readPair(rom + p);
  return op >> 11 == 9 ? wordAt(rom + ((p + 4) & ~3u) + (op & 255) * 4) : 0;
}
static uint32_t branch(const uint8_t *rom, uint32_t p) {
  unsigned a = readPair(rom + p), b = readPair(rom + p + 2);
  if (a >> 11 != 30 || b >> 11 != 31) return 0;
  return 0x08000000 | ((p + 4 + ((a & 0x7ff) << 12 | (b & 0x7ff) << 1) - ((a & 0x400) << 13)) & 0xffffff);
}
static bool fastPointer(uint32_t v) { return v >> 24 == 3 && (v & 0xffffff) < 0x7c00; }

// The translation moved and changed parts of the code. Small routines are found by their
// instructions, and the rest by following them. Returns 0 unless there is exactly one.
static uint32_t findBlock(const uint8_t *rom, int block) {
  uint32_t at = 0;
  for (uint32_t p = 0; p < 0x200000; p += 2) {
    int i = 0;
    while (i < SIGNS[block].size && (SIGNS[block].code[i] < 0 || readPair(rom + p + 2 * i) == SIGNS[block].code[i])) i++;
    if (i < SIGNS[block].size) continue;
    if (at) return 0;
    at = p;
  }
  return at;
}
static void findReturn(const uint8_t *rom) {
  // CB2_ReturnToFieldContinueScriptPlayMapMusic stores FieldCB_ContinueScriptHandleMusic,
  // which locks the controls, plays the music, fades in and creates one task.
  for (uint32_t p = 0; p < 0x200000; p += 2) {
    if (readPair(rom + p) != 0xb500 || readPair(rom + p + 10) != 0x6008 || readPair(rom + p + 16) != 0xbc01 ||
        readPair(rom + p + 18) != 0x4700 || !branch(rom, p + 2) || !branch(rom, p + 12) ||
        !fastPointer(literal(rom, p + 6))) continue;
    uint32_t f = literal(rom, p + 8);
    if (f >> 21 != 0x08000000 >> 21 || !(f & 1)) continue;
    f &= 0xfffffe;
    if (readPair(rom + f) != 0xb500 || readPair(rom + f + 16) != 0x210a || !branch(rom, f + 18) ||
        !branch(rom, f + 2) || !branch(rom, f + 6) || !branch(rom, f + 10)) continue;
    uint32_t lock = literal(rom, branch(rom, f + 2) & 0xffffff);
    if (trade.back) { trade.back = 0; return; }
    trade.back = 0x08000001 | p;
    trade.lock = fastPointer(lock) ? lock : 0;
  }
}
static void tradeBegin(const uint8_t *rom) {
  memset(&trade, 0, sizeof trade);
  // A long run of equal bytes is unused space, not a drawing.
  for (uint32_t p = 0x1000000 - FREE; p > 0x800000 && !trade.call; p -= FREE) {
    int i = 1;
    while (i < FREE && rom[p + i] == rom[p]) i++;
    if (i == FREE && (rom[p] == 255 || !rom[p])) trade.call = p + FREE - CALL_SIZE;
  }
  // SetMainCallback2: gMain.callback2 = r0; gMain.state = 0.
  static const uint16_t setMain[] = {0x6048, 0x2087, 0x00c0, 0x1809, 0x2000, 0x7008, 0x4770};
  uint32_t set = 0;
  for (uint32_t p = 0; p < 0x10000 && !set; p += 2) {
    int i = 0;
    while (i < 7 && readPair(rom + p + 2 + 2 * i) == setMain[i]) i++;
    if (i == 7 && fastPointer(literal(rom, p))) { set = 0x08000000 | p; trade.main = literal(rom, p); }
  }
  uint32_t p = findBlock(rom, S_BEGIN);
  if (p) {
    trade.begin = 0x08000001 | p;
    // The scene ends with SetMainCallback2(gCB2_AfterEvolution), in the same source file.
    for (uint32_t q = p; q < p + 0x4000; q += 2) {
      uint32_t v = literal(rom, q);
      int r = readPair(rom + q) >> 8 & 7;
      if (!fastPointer(v) || readPair(rom + q + 2) != (0x6800 | r << 3) || !set || branch(rom, q + 4) != set) continue;
      if (trade.after && trade.after != v) { trade.after = 0; break; }
      trade.after = v;
    }
  }
  if ((p = findBlock(rom, S_CLEAN))) trade.clean = 0x08000001 | p;
  findReturn(rom);
  // gEvolutionTable: Bulbasaur at 16 and Ivysaur at 32, 40 bytes per species.
  static const uint8_t first[] = {4, 0, 16, 0, 2, 0}, second[] = {4, 0, 32, 0, 3, 0};
  for (p = 0x200000; p < 0xff0000 && !trade.table; p += 4)
    if (!memcmp(rom + p, first, 6) && !memcmp(rom + p + 40, second, 6)) trade.table = p - 40;
  if ((p = findBlock(rom, S_DEX))) trade.save = wordAt(rom + p + P_gSaveBlock2Ptr);
  if (!fastPointer(trade.save)) trade.save = 0;
  // Work memory: known in the translation, as in cheats.h. Variables near the map header moved 0x1c.
  if (tableShift) { trade.party = 0x2429c; trade.avatar = 0x37094; trade.fade = 0x37ad4; }
  else {
    uint32_t party = findBlock(rom, S_STONE), avatar = findBlock(rom, S_AVATAR);
    if (party && avatar) {
      trade.party = wordAt(rom + party + P_gPlayerParty) & 0x3ffff;
      trade.avatar = wordAt(rom + avatar + P_gPlayerAvatar) & 0x3ffff;
      trade.fade = trade.avatar + 0xa40;
    }
  }
  trade.missing = (trade.call ? 0 : NO_SPACE) | (trade.main ? 0 : NO_MAIN) | (trade.begin ? 0 : NO_BEGIN) |
    (trade.after ? 0 : NO_AFTER) | (trade.clean ? 0 : NO_CLEAN) | (trade.back ? 0 : NO_RETURN) |
    (trade.lock ? 0 : NO_LOCK) | (trade.table ? 0 : NO_TABLE) | (trade.party ? 0 : NO_TEAM);
}
// On the map, callback 1 is CB1_Overworld, which starts by comparing callback 2 with CB2_Overworld.
static bool onMap(const uint8_t *rom, const uint8_t *work, const uint8_t *main) {
  uint32_t one = wordAt(main), two = wordAt(main + 4);
  if (one >> 21 != 0x08000000 >> 21 || two >> 21 != 0x08000000 >> 21 || !(one & 1) || !(two & 1)) return false;
  uint32_t p = one & 0xfffffe;
  bool map = false;
  for (int i = 0; i < 16 && !map; i++) map = literal(rom, p + 2 * i) == two;
  if (!map) return false;
  trade.map = one;
  // The recap after CONTINUE also moves on the map: gQuestLogState 2 or 3.
  for (int i = 0; i < 32; i++) {
    uint32_t v = literal(rom, p + 2 * i);
    if (v >> 24 == 2 && readPair(rom + p + 2 * i + 2) == 0x7800 && readPair(rom + p + 2 * i + 4) == 0x2802) {
      int log = work[v & 0x3ffff];
      return log != 2 && log != 3;
    }
  }
  return true;
}

// Position of the growth data for each personality % 24.
static uint8_t *growthOf(uint8_t *mon) {
  static const uint8_t place[24] = {0,0,0,0,0,0, 1,1,2,3,2,3, 1,1,2,3,2,3, 1,1,2,3,2,3};
  return mon + 32 + 12 * place[wordAt(mon) % 24];
}
// The held item is spent. The checksum is the sum of the plain data.
static void spendItem(uint8_t *mon) {
  uint32_t key = wordAt(mon) ^ wordAt(mon + 4);
  uint8_t *growth = growthOf(mon);
  unsigned item = (wordAt(growth) ^ key) >> 16, sum = readPair(mon + 28) - item;
  putWord(growth, ((wordAt(growth) ^ key) & 0xffff) ^ key);
  mon[28] = (uint8_t)sum;
  mon[29] = (uint8_t)(sum >> 8);
}

// Returns the slot, or -1 with the reason in *why.
static int tradeCandidate(const uint8_t *rom, uint8_t *party, bool national, int *species, bool *uses, int *why) {
  *why = TRADE_NONE;
  for (int slot = 0; slot < 6; slot++) {
    uint8_t *mon = party + 100 * slot;
    if ((mon[19] & 7) != 2) continue;   // empty, egg or damaged
    uint32_t key = wordAt(mon) ^ wordAt(mon + 4);
    uint32_t data = wordAt(growthOf(mon)) ^ key;
    unsigned who = data & 0xffff, item = data >> 16;
    if (!who || who > 411 || item == EVERSTONE) continue;
    const uint8_t *e = rom + trade.table + who * 40;
    for (int i = 0; i < 5; i++, e += 8) {
      int method = readPair(e), target = readPair(e + 4);
      if (method != 5 && method != 6) continue;
      if (method == 6 && readPair(e + 2) != item) { if (*why < TRADE_ITEM) *why = TRADE_ITEM; continue; }
      // As in the game, species after Mew wait for the National Dex.
      if (target > 151 && !national) { *why = TRADE_DEX; continue; }
      *species = target;
      *uses = method == 6;
      return slot;
    }
  }
  return -1;
}

// Runs in place of CB1_Overworld for one frame: put it back, free the map windows,
// choose where to return and open the evolution scene.
static void writeCall(uint8_t *rom, int slot, int species, bool uses) {
  static const uint16_t code[22] = {
    0xb510,0x480a,0x490a,0x6001,0x4c0a,0xf000,0xf80d,0x480a,0x490a,0x6001,0x480a,0x490b,0x4a0b,0x4b0c,0x4c0c,0xf000,0xf803,0xbc10,0xbc01,0x4700,0x4720,0x46c0};
  const uint32_t data[10] = {
    trade.main, trade.map, trade.clean, trade.after, trade.back,
    0x02000000 + trade.party + 100 * slot, species,
    !uses,   // B cancels, except when the item is spent
    slot, trade.begin};
  uint8_t *p = rom + trade.call;
  for (int i = 0; i < 22; i++) { p[2 * i] = (uint8_t)code[i]; p[2 * i + 1] = code[i] >> 8; }
  for (int i = 0; i < 10; i++) putWord(p + 44 + 4 * i, data[i]);
}

// Before each frame. Returns the buttons the game sees; *call tells that the scene was requested.
static int tradeFrame(int keys, uint8_t *rom, uint8_t *work, uint8_t *fast, bool *call) {
  *call = false;
  bool both = (keys & (KEY_L | KEY_R)) == (KEY_L | KEY_R), pressed = both && !trade.held;
  trade.held = both;
  if (!(cheatMask & TRADE_EVOLUTION)) { trade.wait = 0; return keys; }
  if (trade.missing) {
    if (pressed) trade.notice = TRADE_UNAVAILABLE | trade.missing << 4;
    return keys;
  }
  if (!(keys & (KEY_L | KEY_R))) trade.mute = false;
  if (trade.mute) keys &= ~(KEY_L | KEY_R);
  uint8_t *main = fast + (trade.main & 0x7fff);
  // In a conversation or menu the buttons keep their normal use.
  if (!onMap(rom, work, main) || fast[trade.lock & 0x7fff]) { trade.wait = 0; return keys; }
  uint32_t save = trade.save ? wordAt(fast + (trade.save & 0x7fff)) : 0;
  const uint8_t *options = save >> 24 == 2 && (save & 0xffffff) < 0x3f000 ? work + (save & 0x3ffff) : NULL;
  // They would open the help screen. With the option L=A, L alone still works as A.
  if (both || ((keys & (KEY_L | KEY_R)) && !(options && options[19] == 2))) {
    trade.mute = true;
    keys &= ~(KEY_L | KEY_R);
  }
  if (pressed) trade.wait = 60;
  if (!trade.wait) return keys;
  trade.wait--;
  // Wait for the end of a step or a fade.
  if (work[trade.avatar + 3] || work[trade.fade + 7] >> 7) return 0;
  bool uses = false;
  int species = 0, why;
  int slot = tradeCandidate(rom, work + trade.party, options && options[27] == 0xb9, &species, &uses, &why);
  if (slot < 0) { trade.notice = why; trade.wait = 0; return 0; }
  writeCall(rom, slot, species, uses);
  trade.slot = slot;
  trade.uses = uses;
  putWord(main, (0x08000000 | trade.call) + 1);
  *call = true;
  return 0;
}
// After that frame. The request never stays in memory, so it cannot reach a saved state.
static void tradeDone(uint8_t *work, uint8_t *fast) {
  uint8_t *main = fast + (trade.main & 0x7fff);
  if (wordAt(main) == (0x08000000 | trade.call) + 1) { putWord(main, trade.map); return; }   // try again
  if (trade.uses) spendItem(work + trade.party + 100 * trade.slot);
  trade.wait = 0;
  trade.notice = TRADE_STARTED;
}
