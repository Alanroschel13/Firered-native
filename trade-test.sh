#!/bin/bash
# Evolução por troca. Uso: trade-test.sh ROM SAVE_NO_MAPA ENDERECO_DA_EQUIPE, depois de jni-test.sh.
# A equipe fica em 2429c na PT-BR e em 24284 na revisão 1 original.
set -eu
D=${TOOLS_DIR:-/tmp/build}
temp=$(mktemp -d)
java -jar "$D/ecj.jar" -8 -proc:none -d "$temp" tests/Campaign.java tests/Maps.java tests/Trade.java
java -Djava.awt.headless=true -Djava.library.path=/tmp/jnicheck -cp "$temp" br.firered.Trade "$1" "$2" "$3"
