// Trade evolutions on request. L+R on the map evolves the first team member that
// would evolve when traded, through the game's own evolution scene.
#include "routines.h"
enum { TRADE_NONE = 1, TRADE_ITEM, TRADE_DEX, TRADE_UNAVAILABLE, TRADE_STARTED };
enum { KEY_L = 1024, KEY_R = 2048, EVERSTONE = 195, CALL_SIZE = 100, FREE = 4096 };
static struct {
  uint32_t at[ROUTINES];   // 0 when the ROM has other code
  uint32_t call;           // free end of the ROM, holds the call below
  int wait, notice;
  bool ready, held, mute;   // mute: L and R stay hidden until released
} trade;

static uint32_t wordAt(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static void putWord(uint8_t *p, uint32_t v) { for (int i = 0; i < 4; i++) p[i] = (uint8_t)(v >> 8 * i); }

// The translation moved the code, so each routine is found by its instructions.
static bool findRoutines(const uint8_t *rom, uint32_t *at) {
  uint32_t start[sizeof SIGNS / sizeof SIGNS[0]];
  for (unsigned b = 0; b < sizeof SIGNS / sizeof SIGNS[0]; b++) {
    int found = 0;
    for (uint32_t p = 0; p < 0x200000; p += 2) {
      int i = 0;
      while (i < SIGNS[b].size && (SIGNS[b].code[i] < 0 || readPair(rom + p + 2 * i) == SIGNS[b].code[i])) i++;
      if (i == SIGNS[b].size) { start[b] = p; found++; }
    }
    if (found != 1) return false;
  }
  for (int i = 0; i < ROUTINES; i++) {
    uint32_t p = start[PLACES[i].block] + PLACES[i].at;
    at[i] = PLACES[i].pointer ? wordAt(rom + p) : 0x08000001u + p;
  }
  const int work[] = {R_gPlayerParty, R_gPlayerAvatar, R_gPaletteFade, R_gQuestLogState};
  const int fast[] = {R_gMain, R_gSaveBlock2Ptr, R_gCB2_AfterEvolution, R_sLockFieldControls};
  for (int i = 0; i < 4; i++) {
    if (at[work[i]] >> 24 != 2 || (at[work[i]] & 0xffffff) > 0x3f000) return false;
    if (at[fast[i]] >> 24 != 3 || (at[fast[i]] & 0xffffff) > 0x7000) return false;
  }
  // Kadabra becomes Alakazam by trade.
  const uint8_t *e = rom + (at[R_gEvolutionTable] & 0xffffff) + 64 * 40;
  return at[R_gEvolutionTable] >> 24 == 8 && readPair(e) == 5 && readPair(e + 4) == 65;
}
static void tradeBegin(const uint8_t *rom) {
  memset(&trade, 0, sizeof trade);
  // A long run of equal bytes is unused space, not a drawing.
  for (uint32_t p = 0x1000000 - FREE; p > 0xe00000 && !trade.call; p -= FREE) {
    int i = 1;
    while (i < FREE && rom[p + i] == rom[p]) i++;
    if (i == FREE && (rom[p] == 255 || !rom[p])) trade.call = p + FREE - CALL_SIZE;
  }
  trade.ready = trade.call && findRoutines(rom, trade.at);
}

// Returns the slot, or -1 with the reason in *why.
static int tradeCandidate(const uint8_t *rom, const uint8_t *party, bool national, int *species, bool *uses, int *why) {
  // Position of the growth block for each personality % 24.
  static const uint8_t growth[24] = {0,0,0,0,0,0, 1,1,2,3,2,3, 1,1,2,3,2,3, 1,1,2,3,2,3};
  *why = TRADE_NONE;
  for (int slot = 0; slot < 6; slot++) {
    const uint8_t *mon = party + 100 * slot;
    if ((mon[19] & 7) != 2) continue;   // empty, egg or damaged
    uint32_t key = wordAt(mon) ^ wordAt(mon + 4);
    uint32_t data = wordAt(mon + 32 + 12 * growth[wordAt(mon) % 24]) ^ key;
    unsigned who = data & 0xffff, item = data >> 16;
    if (!who || who > 411 || item == EVERSTONE) continue;
    const uint8_t *e = rom + (trade.at[R_gEvolutionTable] & 0xffffff) + who * 40;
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

// Runs in place of CB1_Overworld for one frame: put it back, use up the held item,
// free the map windows, choose where to return and open the evolution scene.
static void writeCall(uint8_t *rom, int slot, int species, bool uses) {
  static const uint16_t code[28] = {
    0xb510,0x480d,0x490d,0x6001,0x480d,0x2101,0x2200,0x4c0d,0xf000,0xf810,0x4c0c,0xf000,0xf80d,0x480c,
    0x490c,0x6001,0x4807,0x490c,0x4a0c,0x4b0d,0x4c0d,0xf000,0xf803,0xbc10,0xbc01,0x4700,0x4720,0x4770};
  const uint32_t *at = trade.at;
  const uint32_t data[11] = {
    at[R_gMain], at[R_CB1_Overworld], at[R_gPlayerParty] + 100 * slot,
    uses ? at[R_GetEvolutionTargetSpecies] : (0x08000000 | trade.call) + 54 + 1,
    at[R_CleanupOverworldWindowsAndTilemaps], at[R_gCB2_AfterEvolution],
    at[R_CB2_ReturnToFieldContinueScriptPlayMapMusic], species,
    !uses,   // B cancels, except when the item is already spent
    slot, at[R_BeginEvolutionScene]};
  uint8_t *p = rom + trade.call;
  for (int i = 0; i < 28; i++) { p[2 * i] = (uint8_t)code[i]; p[2 * i + 1] = code[i] >> 8; }
  for (int i = 0; i < 11; i++) putWord(p + 56 + 4 * i, data[i]);
}

// Before each frame. Returns the buttons the game sees; *call tells that the scene was requested.
static int tradeFrame(int keys, uint8_t *rom, uint8_t *work, uint8_t *fast, bool *call) {
  *call = false;
  bool both = (keys & (KEY_L | KEY_R)) == (KEY_L | KEY_R), pressed = both && !trade.held;
  trade.held = both;
  if (!(cheatMask & TRADE_EVOLUTION)) { trade.wait = 0; return keys; }
  if (!trade.ready) {
    if (pressed) trade.notice = TRADE_UNAVAILABLE;
    return keys;
  }
  if (!(keys & (KEY_L | KEY_R))) trade.mute = false;
  if (trade.mute) keys &= ~(KEY_L | KEY_R);
  const uint32_t *at = trade.at;
  const uint8_t *main = fast + (at[R_gMain] & 0x7fff);
  uint8_t log = work[at[R_gQuestLogState] & 0x3ffff];
  if (wordAt(main) != at[R_CB1_Overworld] || wordAt(main + 4) != at[R_CB2_Overworld] || log == 2 || log == 3) {
    trade.wait = 0;
    return keys;
  }
  // In a conversation or menu the buttons keep their normal use.
  if (fast[at[R_sLockFieldControls] & 0x7fff]) { trade.wait = 0; return keys; }
  uint32_t save = wordAt(fast + (at[R_gSaveBlock2Ptr] & 0x7fff));
  if (save >> 24 != 2 || (save & 0xffffff) > 0x3f000) return keys;
  save &= 0x3ffff;
  // They would open the help screen. With the option L=A, L alone still works as A.
  if (both || ((keys & (KEY_L | KEY_R)) && work[save + 19] != 2)) {
    trade.mute = true;
    keys &= ~(KEY_L | KEY_R);
  }
  if (pressed) trade.wait = 60;
  if (!trade.wait) return keys;
  trade.wait--;
  // Wait for the end of a step or a fade.
  if (work[(at[R_gPlayerAvatar] & 0x3ffff) + 3] || work[(at[R_gPaletteFade] & 0x3ffff) + 7] >> 7) return 0;
  bool national = work[save + 27] == 0xb9, uses = false;
  int species = 0, why;
  int slot = tradeCandidate(rom, work + (at[R_gPlayerParty] & 0x3ffff), national, &species, &uses, &why);
  if (slot < 0) { trade.notice = why; trade.wait = 0; return 0; }
  writeCall(rom, slot, species, uses);
  putWord(fast + (at[R_gMain] & 0x7fff), (0x08000000 | trade.call) + 1);
  *call = true;
  return 0;
}
// After that frame. The request never stays in memory, so it cannot reach a saved state.
static void tradeDone(uint8_t *fast) {
  uint8_t *main = fast + (trade.at[R_gMain] & 0x7fff);
  if (wordAt(main) == (0x08000000 | trade.call) + 1) putWord(main, trade.at[R_CB1_Overworld]);   // try again
  else { trade.wait = 0; trade.notice = TRADE_STARTED; }
}
