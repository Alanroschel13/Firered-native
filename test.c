#include <assert.h>
#include <stdint.h>
#include <stdio.h>
extern int beginGame(const void*), playFrame(int),
    probe(unsigned, const unsigned char*, int);
extern uint16_t frame565[];
static unsigned char rom[1 << 24], map[4096];
int main(int argc, char** argv) {
  assert(argc == 4);
  assert(fread(rom, 1, sizeof rom, stdin) == sizeof rom);
  assert(beginGame(rom));
  for (int i = 0; i < 1200; i++) playFrame(i % 12 < 5 ? 256 : 0);
  int changed = 0;
  for (int i = 1; i < 38400; i++) changed += frame565[i] != frame565[0];
  assert(changed > 1000);
  struct {
    unsigned layout;
    int id;
  } cases[] = {
#include "native/locations.h"
  };
  for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; i++) {
    FILE* fp = fopen(argv[cases[i].id >= 55 && cases[i].id <= 61 ? 3 : cases[i].id ? 2 : 1], "rb");
    assert(fp && fread(map, 1, 4096, fp) == 4096);
    fclose(fp);
    int hits = probe(cases[i].layout, map, cases[i].id);
    fprintf(stderr, "map %x: %d pixels\n", cases[i].layout, hits);
    assert(hits == 38400);
  }
}
