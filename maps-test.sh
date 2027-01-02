#!/bin/bash
# Desenha todos os mapas com o compositor. Requer o núcleo de jni-test.sh em /tmp/jnicheck.
set -eu
D=${TOOLS_DIR:-/tmp/build}
temp=$(mktemp -d); mkdir -p "$temp/maps" "$temp/people"
bash hd-test.sh "$temp/hd"
java -jar "$D/ecj.jar" -8 -proc:none -d "$temp" tests/Campaign.java tests/Maps.java tests/People.java tests/Save.java SaveFile.java
java -Djava.awt.headless=true -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.Save "$1"
java -Djava.awt.headless=true -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.Maps "$1" "$temp/hd" "$temp/maps"
java -Djava.awt.headless=true -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.People "$1" "$temp/hd" "$temp/people"
echo "$temp/maps"
