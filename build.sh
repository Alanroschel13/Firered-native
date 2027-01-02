#!/bin/bash
set -eu
root=$PWD
D=${TOOLS_DIR:-/tmp/build}
export PATH="$D/android-15:$PATH"
sdk="$D/android-35/android.jar"
clang="$D/android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android24-clang++"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp"/{assets,classes,lib/arm64-v8a}
# Com ROM: pacote br.firered completo. Sem argumento: variante br.firered.hd, que
# pede a ROM no aparelho e pode ser usada sem incluir a ROM.
out=FireRed.apk; rename=""; cp AndroidManifest.xml "$tmp/manifest.xml"
if [ $# -gt 0 ]; then
  echo "51ab6d001412cdc3d6da16fb824ab8084123b1dd  $1" | sha1sum -c -
  cp "$1" "$tmp/assets/game.gba"
else
  out=FireRed-sem-ROM.apk; rename="--rename-manifest-package br.firered.hd"
  sed -i 's/FireRed PT-BR/FireRed HD/' "$tmp/manifest.xml"
fi
atlas=${HD_TILES:-build/hd}
[ "$(ls "$atlas"/08*.jpg | wc -l)" -ge 55 ] || { echo "Gere os blocos com tools/tiles.py" >&2; exit 1; }
mkdir -p "$tmp/assets/hd"
mkdir -p "$tmp/assets/hd/people"
cp "$atlas"/people/t*.png "$tmp/assets/hd/people/"
cp hd/maps/078.jpg "$tmp/assets/hd/pallet.jpg"   # fundo da tela inicial
cp hd/materials.png "$atlas"/08*.{jpg,png} "$tmp/assets/hd/"
cp LICENSE-mGBA "$tmp/assets/"
java -jar "$D/ecj.jar" -8 -proc:none -d "$tmp/packer" tools/PackArt.java tools/Materials.java tools/Paintings.java tools/Stature.java tools/MapTextures.java
java -Xmx384m -Djava.awt.headless=true -cp "$tmp/packer" br.firered.Stature hd/people "$tmp/assets/hd/people"
java -Xmx384m -Djava.awt.headless=true -cp "$tmp/packer" br.firered.Materials "$atlas" "$tmp/assets/hd"
java -Xmx384m -Djava.awt.headless=true -cp "$tmp/packer" br.firered.Paintings hd/maps "$tmp/assets/hd"
java -Xmx384m -Djava.awt.headless=true -cp "$tmp/packer" br.firered.MapTextures "${MAP_ART:-build/paintings-source}" "$tmp/routes"
java -Xmx384m -Djava.awt.headless=true -cp "$tmp/packer" br.firered.Paintings "$tmp/routes" "$tmp/assets/hd"
java -Djava.awt.headless=true -cp "$tmp/packer" br.firered.PackArt "$tmp/assets/battle.rgb565"
cp /tmp/arm/libmgba_libretro.so "$tmp/lib/arm64-v8a/"
cd "$tmp"
java -jar "$D/ecj.jar" -8 -proc:none -classpath "$sdk" -d classes "$root/Main.java" "$root/Campaign.java" "$root/Deck.java" "$root/ConsoleView.java" "$root/Rom.java" "$root/SaveFile.java"
d8 --min-api 24 --lib "$sdk" classes/br/firered/*.class
aapt2 compile --dir "$root/res" -o icons.zip
aapt2 link icons.zip -I "$sdk" --manifest manifest.xml -A assets $rename -o base.apk
"$clang" -O2 -shared -fPIC -nostdlib++ -Wl,-z,max-page-size=16384 "$root/native/world.cpp" -o lib/arm64-v8a/libfirered.so
zip -q base.apk classes.dex lib/arm64-v8a/*.so
zipalign -f 4 base.apk aligned.apk
if [ -n "${SIGN_KEY:-}" ]; then cp "$SIGN_KEY" test.jks; else
keytool -genkeypair -keystore test.jks -storepass android -keypass android -alias test -keyalg RSA -validity 3650 -dname CN=Debug
fi
apksigner sign --ks test.jks --ks-pass pass:android --out signed.apk aligned.apk
apksigner verify --verbose signed.apk
cp signed.apk "$root/.$out.new"
mv "$root/.$out.new" "$root/$out"
