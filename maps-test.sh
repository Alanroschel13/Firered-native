#!/bin/bash
# Desenha todos os mapas com o compositor. Requer o núcleo de jni-test.sh em /tmp/jnicheck.
set -eu
D=${TOOLS_DIR:-/tmp/build}
temp=$(mktemp -d); mkdir -p "$temp/maps"
java -jar "$D/ecj.jar" -8 -proc:none -d "$temp" tests/Campaign.java tests/Maps.java tests/Save.java SaveFile.java
java -Djava.awt.headless=true -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.Save "$1"
java -Djava.awt.headless=true -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.Maps "$1" "${HD_TILES:-build/hd}" "$temp/maps"
echo "$temp/maps"
