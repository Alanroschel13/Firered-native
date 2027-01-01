#!/bin/bash
set -eu
root=$PWD
D=${TOOLS_DIR:-/tmp/build}
export PATH="$D/android-15:$PATH"
sdk="$D/android-35/android.jar"
clang="$D/android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android24-clang++"
tmp=$(mktemp -d)
mkdir -p "$tmp"/{assets,classes,lib/arm64-v8a}
echo "51ab6d001412cdc3d6da16fb824ab8084123b1dd  $1" | sha1sum -c -
cp "$1" "$tmp/assets/game.gba"
cp -R hd "$tmp/assets/"
cp docs/pallet-conceito.png "$tmp/assets/hd/pallet.png"
cp LICENSE-mGBA "$tmp/assets/"
java -jar "$D/ecj.jar" -8 -proc:none -d "$tmp/packer" tools/PackArt.java
java -Djava.awt.headless=true -cp "$tmp/packer" br.firered.PackArt "$tmp/assets/battle.rgb565"
cp /tmp/arm/libmgba_libretro.so "$tmp/lib/arm64-v8a/"
cd "$tmp"
java -jar "$D/ecj.jar" -8 -proc:none -classpath "$sdk" -d classes "$root/Main.java" "$root/Campaign.java" "$root/Deck.java" "$root/ConsoleView.java"
d8 --min-api 24 --lib "$sdk" classes/br/firered/*.class
aapt2 compile --dir "$root/res" -o icons.zip
aapt2 link icons.zip -I "$sdk" --manifest "$root/AndroidManifest.xml" -A assets -o base.apk
"$clang" -O2 -shared -fPIC -nostdlib++ -Wl,-z,max-page-size=16384 "$root/native/world.cpp" -o lib/arm64-v8a/libfirered.so
zip -q base.apk classes.dex lib/arm64-v8a/*.so
zipalign -f 4 base.apk aligned.apk
if [ -n "${SIGN_KEY:-}" ]; then cp "$SIGN_KEY" test.jks; else
keytool -genkeypair -keystore test.jks -storepass android -keypass android -alias test -keyalg RSA -validity 3650 -dname CN=Debug
fi
apksigner sign --ks test.jks --ks-pass pass:android --out signed.apk aligned.apk
apksigner verify --verbose signed.apk
cp signed.apk "$root/.FireRed.new.apk"
mv "$root/.FireRed.new.apk" "$root/FireRed.apk"
