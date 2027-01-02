# Build Linux x86_64

Requer Bash, GCC, Make, CMake 3.30, JDK 21, zip e Git. Extraia em /tmp/build o Android Build Tools 35 (diretório android-15), SDK Platform 35 (android-35/android.jar), NDK r27c (android-ndk-r27c) e Eclipse ECJ 3.38.0 como ecj.jar. Use ambiente de build isolado com diretórios temporários livres. A ROM local deve ter SHA-1 51ab6d001412cdc3d6da16fb824ab8084123b1dd.

## Integração 0.26

Após compilar os núcleos e preparar a arte local, execute na raiz do projeto. SAVE_TESTE aponta para um save de teste com a equipe no mapa e CAPTURA para um PNG de gameplay. O endereço da equipe abaixo é da tradução PT-BR.

```bash
dest=$(mktemp -d)
bash hd-test.sh "$dest"
java -jar /tmp/build/ecj.jar -8 -proc:none -d "$dest/classes" Deck.java tests/{Campaign,Maps,Preview,Paintings,Flash}.java
java -ea -cp "$dest/classes" br.firered.Preview "$CAPTURA" "$dest/controle-"
java -Djava.library.path=/tmp/jnicheck -cp "$dest/classes" br.firered.Flash /tmp/game.gba
java -Djava.library.path=/tmp/jnicheck -cp "$dest/classes" br.firered.Paintings /tmp/game.gba "$dest"
java -Djava.library.path=/tmp/jnicheck -cp "$dest/classes" br.firered.Maps /tmp/game.gba "$dest"
bash trade-test.sh /tmp/game.gba "$SAVE_TESTE" 2429c
```

## Pinturas da versão 0.19

```bash
python3 tools/painting.py 80 docs/maps/080.jpg CENARIO_EXPORTADO.jpg ROM PESOS.pth
python3 tools/paintings.py ROM_ORIGINAL_REV1 POKEFIRERED
python3 tools/harvest.py ROM
```

O cenário exportado vem de `tools/MapExport.java`. Para pinturas feitas num quadro com margem ou recorte, acrescente `build/hd X,Y,LADO`, como mostra a tabela de `CONTINUIDADE.md`. Nos testes de mapas use uma pasta preparada com Materials e também com `br.firered.Paintings hd/maps "$dest"`.

## Materiais da versão 0.18

O `build.sh` prepara as texturas no diretório temporário do APK, sem alterar os originais. Para reproduzir o teste das texturas finais com o núcleo de host compilado por `jni-test.sh`, execute na raiz

```bash
dest=$(mktemp -d)
cp build/hd/08*.{jpg,png} "$dest/"
java -jar /tmp/build/ecj.jar -8 -proc:none -d "$dest" tools/Materials.java tools/Paintings.java tests/{Campaign,Maps}.java
java -Xmx384m -cp "$dest" br.firered.Materials build/hd "$dest"
java -Xmx384m -cp "$dest" br.firered.Paintings hd/maps "$dest"
java -Djava.library.path=/tmp/jnicheck -cp "$dest" br.firered.Maps /tmp/game.gba "$dest"
```

Sem o terceiro argumento, Maps testa os mesmos enquadramentos e dispensa gravar as 364 capturas. Use um diretório vazio como terceiro argumento para inspecioná-las.

## Exportação para pintura de cenários

A partir dos atlas finais da seção anterior, use a árvore de pret/pokefirered na revisão ce6406d8c2eaf46d543c8a2606de0c3cb1951982 para os nomes e eventos. Defina PRET com o caminho local. Mantenha o destino privado e fora do repositório. Requer Python 3.9+, NumPy e Pillow no host.

```bash
java -jar /tmp/build/ecj.jar -8 -proc:none -d "$dest" tools/MapExport.java tests/{Campaign,Maps}.java
python3 tools/map-packs.py /tmp/game.gba "$PRET" "$dest" "$dest" /tmp/jnicheck /tmp/mapas-privados
```

Acrescente `--reuse` para reempacotar as imagens existentes em `renders` sem renderizar novamente. Não reutilize após trocar os atlas ou o núcleo. O índice de cada ZIP registra tamanho e escala. As posições em entradas-pret.csv são centros de blocos em pixels desde o canto superior esquerdo. Layouts compartilhados podem corresponder a vários mapas. Os eventos são referências do pret e podem divergir de ROMs alteradas.

## Validação da versão 0.16

Reaplique `core.patch` sobre uma cópia limpa do núcleo na revisão indicada abaixo e recompile para ARM64. O Android agora usa `libjnigraphics` para desenhar diretamente no bitmap. O teste de host usa um buffer direto e o mesmo compositor. Com os mapas gerados e o ambiente de compilação configurado, execute

```bash
python3 tests/NpcSheets.py
bash jni-test.sh /tmp/game.gba
bash maps-test.sh /tmp/game.gba
java -jar /tmp/build/ecj.jar -8 -proc:none -d /tmp/bench16 tests/{Campaign,Maps,FrameTime}.java
java -Djava.library.path=/tmp/jnicheck -cp /tmp/bench16 br.firered.FrameTime /tmp/game.gba build/hd
```

Compare as duas primeiras colunas da última saída com uma execução de referência usando os mesmos mapas. A mediana e o percentil 95 medem apenas a composição nativa após 32 quadros de aquecimento. Para comparar com a 0.15, compile FrameTime com as classes Campaign e Maps daquela versão e use o núcleo correspondente.

## Arte dos mapas

Com Python 3, `pip install torch numpy scipy pillow opencv-python-headless` e os pesos [RealESRGAN_x4plus_anime_6B.pth](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.2.2.4) (SHA-256 f872d837d3c90ed2e05227bed711af5671a6fd1c9f7d7e91c911a61f155e99da), execute:

~~~sh
python3 tools/reference.py   # só quando a referência mudar
python3 tools/furniture.py build/furniture
python3 tools/things.py "/caminho/jogo.gba" RealESRGAN_x4plus_anime_6B.pth build/hd
python3 tools/tiles.py "/caminho/jogo.gba" RealESRGAN_x4plus_anime_6B.pth build/hd
~~~

Os móveis usam também `pip install bpy`. Leva cerca de dez minutos em quatro núcleos. Os personagens de `hd/people` já estão prontos. Para mudá-los, edite `tools/cast.py` (cores e peças), `tools/npc.py` (desenho), `tools/hero.py` (principal) ou `tools/sheets.py` (personagens com folha própria) e rode `tools/people.py`. Se a lista mudar, rode `python3 tools/actors.py PASTA_DO_POKEFIRERED`. Sem a tradução, a ROM `pokefirered_rev1.gba` compilada do pret/pokefirered (SHA-1 dd5945db9b930750cb39d00c84da8571feebf417) também serve, com os textos de placas em inglês.

## Aplicativo

Execute a partir da raiz do repositório. Sem argumento, `bash build.sh` gera FireRed-sem-ROM.apk, que pede a ROM no aparelho e usa o pacote br.firered.hd.

~~~sh
git clone --depth 1 --branch 0.10.5 https://github.com/mgba-emu/mgba /tmp/mgba
git -C /tmp/mgba apply "$PWD/core.patch"
cp native/*.h /tmp/mgba/src/platform/libretro/
bash core.sh arm -DCMAKE_TOOLCHAIN_FILE=/tmp/build/android-ndk-r27c/build/cmake/android.toolchain.cmake -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=24 -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,max-page-size=16384
bash build.sh "/caminho/jogo.gba"
~~~

FireRed.apk inclui a ROM local. Não publique o arquivo. O script gera chave de depuração temporária. Para atualizar uma instalação de desenvolvimento use a mesma chave local com SIGN_KEY apontando para um caminho absoluto de keystore de teste com senha android. Não use uma chave de produção.

## Testes locais

~~~sh
git clone https://github.com/pret/pokefirered /tmp/fire
git -C /tmp/fire checkout ce6406d8c2eaf46d543c8a2606de0c3cb1951982
bash core.sh linux
bash test.sh "/caminho/jogo.gba" /tmp/fire
~~~

O replay começa com Flash limpa e deve terminar com scene=14 layout=82e7790. Ao editar os cabeçalhos, repita a cópia e recompile os núcleos.

A suíte também testa gravação e restauração em processos separados. Para testar o caminho JNI no Linux, execute `bash jni-test.sh "/caminho/jogo.gba"` após preparar o código do mGBA conforme as instruções acima. O teste usa o JDK local, o cabeçalho JNI do NDK e um leitor das artes em Java AWT. A saída indica o caminho dos quadros salvos. A atividade Android e o seletor de arquivos requerem validação separada.

## Testes da versão 0.5

O teste JNI também restaura o estado em outro processo e compara o quadro resultante com a referência. Para testar as áreas de toque e gerar prévias com a mesma geometria da tela, defina FRAME com o caminho do arquivo frame.png.route.png produzido pelo teste JNI.

~~~sh
out=$(mktemp -d)
java -jar /tmp/build/ecj.jar -8 -proc:none -d "$out" Deck.java tests/Preview.java
java -ea -Djava.awt.headless=true -cp "$out" br.firered.Preview "$FRAME" "$out/preview"
~~~

O ícone fica em res/drawable-nodpi. Os recursos Android são compilados com aapt2. O APK usa o mesmo identificador de aplicativo da 0.4. Para manter os dados locais em uma atualização, use a mesma chave e evite desinstalar a versão anterior.

A suíte de testes inclui tests/cheats.c com as 256 combinações simuladas dos oito interruptores. O replay JNI executa a mesma caminhada com e sem encontros e repete uma batalha da Rota 1 para comparar ataque normal, aumentado, dano extremo, Turbo A e o retorno ao dano normal.

Na versão 0.7, tests/cheats.c também verifica os três novos efeitos com as 2.048 combinações de interruptores. O teste JNI duplica o inicial em uma cópia do estado da Rota 1 e verifica as quatro combinações de EXP. Para a captura, o teste despacha diretamente o comando de lançar uma Poké Bola e confere os scripts de falha, sucesso e bloqueio por treinador. Essa simulação não testa a interface da mochila ou o consumo da bola.

Ao alterar native/*.h, recopie os arquivos antes de compilar os núcleos. `bash maps-test.sh "/caminho/jogo.gba"` desenha todas as telas dos 364 mapas no emulador e falha se algum bloco ou personagem não for reconhecido. Aceita também a ROM original 1.1. `java tests/CheckHD.java FireRed.apk` confere o pacote.
