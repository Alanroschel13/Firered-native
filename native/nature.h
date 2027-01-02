// Summary > Skills. Only touch the final video copy, never GBA memory.
static void natureLabels(const uint8_t *ram, uint16_t *frame) {
  // PT-BR v1.1 has a larger summary structure before the page fields.
  unsigned ptr = wordAt(ram + (tableShift ? 0x3b15c : 0x3b140));
  if (ptr < 0x02000010 || ptr > 0x0200c000 || (ptr & 3)) return;
  const uint8_t *info = ram + (ptr - 0x02000000) + (tableShift ? 0x321c : 0x3200);
  if (info[0] || info[4] || info[0x14] != 1 || info[0x44]) return; // eggs or page transition
  const uint8_t *mon = info + 0x90;
  if (!mon[84] || mon[84] > 100) return;
  unsigned nature = wordAt(mon) % 25;
  if (nature / 5 == nature % 5) return;
  // Internal order: Atk, Def, Speed, SpAtk, SpDef.
  static const unsigned row[] = {0,1,4,2,3};
  for (int down = 0; down < 2; down++) {
    unsigned top = 40 + 13 * row[down ? nature % 5 : nature / 5];
    // Darken the gray capsule for contrast. Match only the unfaded palette.
    uint16_t *line = frame + top * 240;
    if (line[2*240+125] != 0x7c12 || line[2*240+165] != 0x7c12) continue;
    line -= 240;
    for (int y = 0; y < 10; y++, line += 240)
      for (int x = 124; x <= 166; x++) {
        if (line[x] == 0xffdf) line[x] = down ? 0x657f : 0xfaaa;
        else if (line[x] == 0x7c12) line[x] = down ? 0x08e7 : 0x3002;
      }
  }
}
