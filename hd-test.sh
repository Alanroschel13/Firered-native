#!/bin/bash
# Prepara em $1 os mesmos atlas e pinturas que vão para o APK, para os testes.
set -eu
D=${TOOLS_DIR:-/tmp/build}
atlas=${HD_TILES:-build/hd}
mkdir -p "$1"
cp "$atlas"/08*.{jpg,png} "$1/"
mkdir -p "$1/people"
cp "$atlas"/people/t*.png "$1/people/"
java -jar "$D/ecj.jar" -8 -proc:none -d "$1/classes" tools/Materials.java tools/Paintings.java tools/Stature.java tools/MapTextures.java
java -Xmx384m -Djava.awt.headless=true -cp "$1/classes" br.firered.Materials "$atlas" "$1"
java -Xmx384m -Djava.awt.headless=true -cp "$1/classes" br.firered.Paintings hd/maps "$1"
java -Xmx384m -Djava.awt.headless=true -cp "$1/classes" br.firered.MapTextures "${MAP_ART:-build/paintings-source}" "$1/routes"
java -Xmx384m -Djava.awt.headless=true -cp "$1/classes" br.firered.Paintings "$1/routes" "$1"
java -Xmx384m -Djava.awt.headless=true -cp "$1/classes" br.firered.Stature hd/people "$1/people"
