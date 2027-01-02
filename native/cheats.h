// FireRed PT-BR BPRE rev 1 only. The APK builder verifies this exact ROM.
// Each temporary change lasts one emulated frame, not the lifetime of the
// toggle.
enum {
  QUIET_GRASS = 1,
  RAPID_A = 2,
  OFFENSE = 4,
  DEFENSE = 8,
  PRIORITY_SPEED = 16,
  ACCURACY = 32,
  EVASION = 64,
  EXTREME_DAMAGE = 128,
  TEAM_EXP = 256,
  DOUBLE_EXP = 512,
  ALWAYS_CATCH = 1024,
  TRADE_EVOLUTION = 2048
};
static unsigned cheatMask, rapidPhase;

typedef struct {
  uint8_t *address;
  uint16_t oldValue, applied;
  bool wide;
} CheatChange;

typedef struct {
  CheatChange entry[32];
  unsigned count;
} CheatFrame;

static uint16_t readPair(const uint8_t *p) { return p[0] | (p[1] << 8); }
static void temporary(CheatFrame *f, uint8_t *p, uint16_t value, bool wide) {
  uint16_t old = wide ? readPair(p) : *p;
  if (old == value || f->count >= 32) return;
  f->entry[f->count++] = (CheatChange){p, old, value, wide};
  p[0] = (uint8_t)value;
  if (wide) p[1] = value >> 8;
}
static void undoCheats(CheatFrame *f) {
  while (f->count) {
    CheatChange c = f->entry[--f->count];
    // Respect real changes made by the game itself.
    if ((c.wide ? readPair(c.address) : *c.address) != c.applied) continue;
    c.address[0] = (uint8_t)c.oldValue;
    if (c.wide) c.address[1] = c.oldValue >> 8;
  }
}
static int cheatButtons(int keys) {
  if (!(cheatMask & RAPID_A) || !(keys & 256)) {
    rapidPhase = 0;
    return keys;
  }
  bool pressed = rapidPhase < 4;
  rapidPhase = (rapidPhase + 1) % 10;
  return pressed ? keys : keys & ~256;
}
static void applyCheats(CheatFrame *f, uint8_t *ram, bool battle) {
  if (cheatMask & QUIET_GRASS) {
    // sWildEncountersDisabled, used by StandardWildEncounter.
    if (!ram[0x386f8]) temporary(f, ram + 0x386f8, 1, false);
  }
  if (!battle) return;
  // gBattlersCount, gBattleMons and BattlePokemon.statStages.
  const int count = ram[0x23be4];
  if (count != 2 && count != 4) return;
  for (int slot = 0; slot < count; slot++) {
    uint8_t *mon = ram + 0x23bfc + slot * 0x58;
    if (!readPair(mon) || readPair(mon) > 411 || !mon[42] || mon[42] > 100 ||
        !readPair(mon + 40) || readPair(mon + 40) > readPair(mon + 44))
      continue;
    if (slot & 1) {
      if (cheatMask & EXTREME_DAMAGE) {
        temporary(f, mon + 4, 1, true);
        temporary(f, mon + 10, 1, true);
      }
      continue;
    }
    const unsigned bits[] = {0,       OFFENSE, DEFENSE,  PRIORITY_SPEED,
                             OFFENSE, DEFENSE, ACCURACY, EVASION};
    for (int i = 1; i < 8; i++)
      if ((cheatMask & bits[i]) && mon[24 + i] < 12)
        temporary(f, mon + 24 + i, 12, false);
    if (cheatMask & EXTREME_DAMAGE) {
      temporary(f, mon + 2, 999, true);
      temporary(f, mon + 8, 999, true);
    }
  }
}

// One-shot decisions inside the game's battle script handlers.
static void rewardHook(uint32_t site, int32_t *regs, uint8_t *ram) {
  if (site == 0x080221DC && (cheatMask & TEAM_EXP)) {
    // Cmd_getexp already divided the pool among the actual participants.
    // Extend only the working recipient mask, preserving battle history.
    for (int i = 0; i < 6; ++i) {
      const uint8_t *mon = ram + 0x2429c + 100 * i;
      if ((mon[19] & 7) == 2 && mon[84] && mon[84] < 100 && readPair(mon + 86))
        regs[4] |= 1 << i;
    }
  } else if (site == 0x08022478 && (cheatMask & DOUBLE_EXP) && regs[0] == 0x02023d68) {
    // Final amount before message and controller dispatch (signed 16 bits).
    uint8_t *amount = ram + 0x23d68;
    unsigned exp = readPair(amount);
    if (amount[2] || amount[3] || exp > 32767) return;
    exp = exp > 16383 ? 32767 : exp * 2;
    amount[0] = (uint8_t)exp;
    amount[1] = exp >> 8;
  } else if (site == 0x0802DC18 && (cheatMask & ALWAYS_CATCH)) {
    // Cmd_handleballthrow has already handled trainers and special cases.
    regs[6] = 255;
  }
}
