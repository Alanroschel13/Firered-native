#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern int beginGame(const void*), playFrame(int), layoutAt(void);
extern void* retro_get_memory_data(unsigned);
static char rom[1 << 24];
static void run(const char* seq) {
  while (*seq) {
    char key = *seq++;
    char* end;
    int n = strtol(seq, &end, 10);
    seq = end + (*end == ' ');
    int pad = key == 'd' ? 32 : key == 'b' ? 1 : key == 's' ? 8 : 0;
    for (int i = 0; i < n; i++) playFrame(key == 'a' && i % 12 < 5 ? 256 : pad);
  }
}
int main(int argc, char** argv) {
  assert(argc == 3);
  assert(fread(rom, 1, sizeof rom, stdin) == sizeof rom);
  assert(beginGame(rom));
  unsigned char* flash = retro_get_memory_data(0);
  assert(flash);
  if (!strcmp(argv[1], "save")) {
    run("a4500 b10 w30 b10 w30 b10 w30 s7 w40 b10 w35 s6 w45 w70 b10 w35 s7 "
        "w60 d5 w15 d5 w20 a800");
    int writes = 0;
    for (int i = 0; i < 131072; i++) writes += flash[i] != 255;
    assert(writes > 10000);
    FILE* f = fopen(argv[2], "wb");
    assert(f && fwrite(flash, 1, 131072, f) == 131072);
    fclose(f);
  } else {
    FILE* f = fopen(argv[2], "rb");
    assert(f && fread(flash, 1, 131072, f) == 131072);
    fclose(f);
    run("a370 w160 a110 w220");
    printf("Restored layout %x\n", layoutAt());
    assert(layoutAt() == 0x082e7424);
  }
}
