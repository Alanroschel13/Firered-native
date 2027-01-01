set -eu
gcc test.c /tmp/linux/libmgba_libretro.so -Wl,-rpath,/tmp/linux -o /tmp/testScene
/tmp/testScene "$2"/graphics/battle_terrain/{grass,building,water}/terrain.bin < "$1"
gcc replay.c /tmp/linux/libmgba_libretro.so -Wl,-rpath,/tmp/linux -o /tmp/replay
/tmp/replay < "$1"
temp=$(mktemp -d)
gcc -std=c11 tests/cheats.c -o "$temp/cheats"
"$temp/cheats"
gcc save_test.c /tmp/linux/libmgba_libretro.so -Wl,-rpath,/tmp/linux -o "$temp/check"
"$temp/check" save "$temp/test.sav" < "$1"
"$temp/check" restore "$temp/test.sav" < "$1"
