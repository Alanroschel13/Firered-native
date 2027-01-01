set -eu
gcc test.c /tmp/linux/libmgba_libretro.so -Wl,-rpath,/tmp/linux -o /tmp/testScene
/tmp/testScene "$2"/graphics/battle_terrain/{grass,building}/terrain.bin < "$1"
gcc replay.c /tmp/linux/libmgba_libretro.so -Wl,-rpath,/tmp/linux -o /tmp/replay
/tmp/replay < "$1"
