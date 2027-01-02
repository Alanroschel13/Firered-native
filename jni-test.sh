#!/bin/bash
set -eu
D=${TOOLS_DIR:-/tmp/build}
temp=$(mktemp -d)
mkdir -p /tmp/jnicheck/include
cp "$D/android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/include/jni.h" /tmp/jnicheck/include/
cp native/*.h /tmp/mgba/src/platform/libretro/
bash core.sh jnicheck "-DCMAKE_C_FLAGS=-DTEST_JNI -I/tmp/jnicheck/include"
java -jar "$D/ecj.jar" -8 -proc:none -d "$temp" tests/Campaign.java tests/Maps.java tests/Natures.java tools/PackArt.java
bash hd-test.sh "$temp/hd"
java -Djava.awt.headless=true -cp "$temp" br.firered.PackArt "$temp/frame.png.rgb565"
if [[ ${NATURE_TEST:-0} == 1 ]]; then
  java -Dhd="$temp/hd" -DnatureState="$temp/lab.state" -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.Campaign "$1" "$temp/frame.png"
  java -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.Natures "$1" "$temp/lab.state" "$temp/lonely.png"
  echo "$temp/lonely.png"
  exit 0
fi
java -Xcheck:jni -Dhd="$temp/hd" -Djava.awt.headless=true -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.Campaign "$1" "$temp/frame.png"
java -Xcheck:jni -Dhd="$temp/hd" -Djava.awt.headless=true -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.Campaign "$1" "$temp/frame.png" cold
echo "$temp/frame.png"
