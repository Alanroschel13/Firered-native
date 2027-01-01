# Pallet v0.2

Exploração de cinco mapas com direcional e A para seguir na direção atual. Entre pelas portas e saia pelos tapetes. A posição é salva ao pausar. A versão distribuída usa a chave da v0.1. Builds locais usam chave temporária a menos que SIGN_KEY indique um keystore de teste compatível.


## Compilação no Linux x86_64

Use Java 21, zip, Bash e as ferramentas abaixo extraídas em TOOLS_DIR (padrão /tmp/build).

- Android Build Tools 35 (build-tools_r35_linux.zip extraído em android-15)
- Android SDK Platform 35 (android-35/android.jar)
- NDK r27c (android-ndk-r27c)
- Eclipse ECJ 3.38.0 como ecj.jar

Na raiz do código, execute:

    g++ -std=c++17 native/dialog.cpp -o /tmp/dialog
    /tmp/dialog "/caminho/rom.gba"
    bash build.sh "/caminho/rom.gba"

O resultado será FireRed.apk. O teste de diálogo acima é da versão anterior. Para testar a renderização execute g++ native/world.cpp -o /tmp/world e depois /tmp/world 0 < jogo.gba > cena.bgra. Os primeiros 384×320 pixels são o mapa e o restante são sprites. IDs de mapa de 0 a 4. Use apenas a ROM original enviada, verificada no build.
