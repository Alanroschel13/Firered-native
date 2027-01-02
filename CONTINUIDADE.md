# Continuidade do FireRed PT-BR HD

## Versão 0.27

O código em `native/nature.h` lê a personalidade da cópia exibida no resumo e usa o resto da divisão por 25. Converte a ordem interna dos atributos para a ordem das linhas e recolore texto e fundo no quadro RGB565 entregue ao Android. A ROM e o save ficam intactos. Os offsets e a paleta foram validados na PT-BR v1.1. Rever ambos ao trocar de tradução.

Com as dependências do teste JNI instaladas, execute `NATURE_TEST=1 bash jni-test.sh caminho.gba`. O replay chega ao laboratório, abre Estatísticas e testa os 25 IDs em cópias temporárias do estado. O teste compara o quadro inteiro com uma referência neutra e exporta lonely.png. Falta conferir em celular físico e no resumo aberto pelo PC.

## Versão 0.26

- Integra a 0.25 do Claude com os controles da branch perf-map. SELECT e START ficam abaixo de A/B, inclusive no modo invertido. Arrastar o direcional mantém o mesmo grupo de toque.
- O protagonista e os NPCs passam de 80% para 90% do desenho original. Os pés permanecem ancorados e a sombra acompanha a mudança.
- No Túnel Rochoso, toque e solte L sozinho para iluminar os dois andares sem ensinar Flash. A iluminação é temporária e termina ao sair, reiniciar ou carregar um estado. Com a evolução por troca habilitada em Menu → Cheats, L + R continua pedindo a evolução. A combinação não acende o Flash.
- As pinturas opcionais da Rota 1 e da Floresta de Viridian usam o mesmo carregamento por partes das cidades da 0.25. Veja [PINTURAS.md](PINTURAS.md).

## Versão 0.19 — pinturas em qualquer mapa e blocos reaproveitados

- `hd/maps/NNN.jpg` e `.png` guardam a pintura do layout NNN (64 px por bloco) e a máscara de água. Existem as de todas as cidades: 078 a 086 e 207 (Saffron). Os originais estão em `docs/maps`.
- `tools/painting.py` encaixa uma pintura nova. Mede a deriva contra o cenário de `MapExport`, corrige com um polinômio suave e amplia com Real-ESRGAN. Em Pewter o resíduo mediano foi de 0,74 px a 28 px por bloco. Se o resíduo passar de 2 px ou muitos recortes forem rejeitados, a pintura mudou o traçado e precisa ser refeita.
- `tools/paintings.py` regrava `native/paintings.h`, que diz de quais mapas vizinhos cada pintura aparece.
- `tools/Paintings.java` corta as pinturas em quadrados de 16x16 blocos no build. `fieldWants` pede os que cercam a câmera, sem segurar o quadro. Até chegarem, vale o atlas. São no máximo 9 quadrados de 4 MiB na memória. Com pouca memória `fieldDrop` solta todos, o atlas segue na tela e as pinturas voltam a ser pedidas 30 s depois.
- A câmera é localizada pelos blocos do mapa e depois acompanhada pela rolagem. Um bloco que o jogo altera (porta, árvore cortada) volta ao atlas.
- `tools/harvest.py` recorta das pinturas os desenhos repetidos e grava `hd/blocks.*` e `hd/ground.png`. A identificação é pelos pixels do desenho original, sem o chão. `Materials.java` cola esses blocos nos atlas. Pallet fica fora porque a pintura não segue a grade com precisão.
- Na máscara dos atlas, o bit 16 marca desenho com sombra própria e os 4 bits baixos guardam a sombra pintada sobre o chão. O compositor esmaece essa sombra até o bloco vizinho.

Cada cidade pintada melhora as demais: depois de acrescentar uma, rode `paintings.py` e `harvest.py`. Ainda vêm do atlas antigo água aberta, portões, trapiches das rotas, Indigo, mato alto, floresta de Viridian, Ilhas Sevii, cavernas e interiores.

### Quadros das outras cidades

`tools/frame.py` monta o quadro quadrado com as rotas vizinhas. `painting.py` recebe o mesmo `X,Y,LADO`.

| Mapa | Quadro | Recusas |
|---|---|---|
| 079, 081, 083, 085 | `0,-4,48` | |
| 082, 086 | `0,-2,24` | |
| 084 Celadon | `3,-6,52` | `8,25,8,6` |
| 207 Saffron | `11,6,44` | |

Fora do quadro e nas recusas a máscara vale 255 e o aplicativo usa o atlas. Em Celadon a recusa troca o ginásio, que saiu com telhado vermelho de Centro Pokémon, pelo dourado de Pewter.

### Como foi gerada Cerulean

Nano Banana 3, quadro 1:1, duas referências: o cenário exportado e `docs/maps/080.jpg`. O gerador só aceita 16:9, 9:16 e 1:1, então o mapa de 48x40 blocos recebeu 4 linhas em cima e 4 embaixo, tiradas das rotas vizinhas, e `painting.py` recebeu o quadro `0,-4,48`. O resultado saiu com 1024 px e deslocamento de até 0,6 px. Ele acrescentou uma trilha de terra entre a ponte e a rua, onde o jogo tem grama. É só visual.


## Pinturas por mapa após a 0.18

O exportador de cenários gera 357 referências completas. Dos 364 layouts testados, seis são sobras sem uso (4, 14, 46, 52, 53 e 54) e o 78 já possui a pintura de Pallet. O pacote inicial repete quatro exemplos dos pacotes 01 e 02. Os arquivos de referência não incluem sprites dinâmicos, controles ou HUD. O material de entrada e o prompt estão descritos em BUILD.md e tools/map-prompt.txt.

Começar por Cerulean (081, 48 × 40 blocos). Verificar no retorno do artista se o quadro está completo, alinhar o resultado por soleiras, pontes, margens e saídas, comparar as áreas transitáveis e corrigir desvios locais. A pintura deve ser usada somente como fundo. Manter a lógica da ROM, as máscaras de água e grama alta, as portas em movimento, os objetos e as mudanças de estado. Desde a 0.19 o núcleo aceita pinturas em qualquer layout. Veja a seção seguinte. O exportador não altera o APK.

## Versão 0.18 — materiais de Pallet no mapa

O empacotador aplica `tools/Materials.java` aos 62 atlas durante o build. As amostras vêm da pintura `hd/maps/078.jpg`. Os arquivos em `build/hd` continuam sendo a base limpa. Evite usar atlas extraídos do APK como entrada de outro build porque os efeitos seriam aplicados novamente.

- O terreno recebe tufos e pedras no material compartilhado e relevo nas transições de terra e grama. O motor já posiciona esse material em coordenadas do mundo.
- Placas, cercas e arbustos usam recortes da pintura. A máscara identifica os pixels que recebem a sombra e a textura do chão. As colisões continuam sob controle da ROM.
- Os intervalos de telhado são locais a cada conjunto de blocos. Cerulean inclui pedaços de cerca no próprio telhado e tem tratamento específico. Para acrescentar um intervalo use linha, primeira e última coluna, a partir de zero. O índice dos conjuntos secundários começa em 640 na ROM.
- A pintura original de Pallet, os personagens e o código executado a cada quadro foram preservados. Foi conferido um enquadramento de Pallet idêntico à 0.17 e foram inspecionadas cenas de Cerulean, Viridian, Pewter, Vermilion, Celadon e Rota 1.
- Validação no host com os novos atlas em 364 mapas e 2.166 telas, zero blocos desconhecidos e zero telas parciais. Isso verifica a cobertura técnica. A revisão artística individual de todos os prédios, interiores e transições e o desempenho no celular ainda estão em aberto.

## Versão 0.17 — cabelos dos NPCs

A referência visual é a [pasta de sprites de mapa do FireRed](https://github.com/pret/pokefirered/tree/ce6406d8c2eaf46d543c8a2606de0c3cb1951982/graphics/object_events/pics/people). Compare os três primeiros quadros de cada arquivo com a frente, as costas e o perfil do personagem HD. As formas são adaptações desenhadas para as proporções da folha HD.

| Folha HD | Referência GBA | Ajuste |
|---|---|---|
| Rocker | rocker.png | Topete loiro lateral, sem faixa nem óculos |
| CooltrainerM | cooltrainer_m.png | Franja roxa repartida |
| Scientist | scientist.png | Risca e volume lateral |
| PokeManiac | poke_maniac.png | Corte arredondado com abertura sobre os óculos |
| Bill | bill.png | Mechas largas nas laterais |
| WorkerM | worker_m.png | Ondas curtas e testa visível |
| Lance | lance.png | Mechas vermelhas curtas no topo |
| UnusedMan | unused_man.png | Pontas concentradas no alto |
| RSBrendan | rs_brendan.png | Gorro branco sobre o cabelo escuro |

Para reproduzir as nove folhas, execute `python3 tools/people.py Rocker CooltrainerM Scientist PokeManiac Bill WorkerM Lance UnusedMan RSBrendan` e depois `python3 tests/NpcSheets.py`. Em `tools/cast.py`, os campos `cut` e `fringe` escolhem os contornos em `tools/npc.py`. As folhas especiais de Blue, Carvalho e dos líderes continuam independentes.

## Versão 0.16 — mapa e NPCs

Base de trabalho em `6435efd`. O compositor guarda até 4 MiB de terreno em coordenadas do mundo. A troca de um bloco invalida os vizinhos por causa das sombras e das bordas da grama. Mudanças de mapa ou atlas invalidam o conjunto. Personagens, água e efeitos continuam separados. O Android prepara os atlas em segundo plano e escreve o resultado diretamente no bitmap. O limite de recuperação de quadros diminuiu para evitar sequências longas após uma pausa.

O gerador de NPCs continua usando a folha do protagonista e os desenhos de cada personagem. Foram revistas 72 folhas. O teste de 1.665 poses verifica os limites dos desenhos e o apoio dos pés na caminhada. As folhas especiais da 0.15 foram preservadas.

Validação adicional em 364 mapas e 2.166 telas, sem blocos desconhecidos ou telas parciais. A Rota 1 agora verifica amostras visíveis da máscara de grama alta. A comparação anterior usava uma cor fixa que deixou de existir com os atlas JPEG.

### Medições no Linux

Cada linha de `tests/FrameTime.java` inclui 192 quadros após aquecimento. Usamos os mesmos atlas nas duas versões. Os CRCs das sequências coincidiram.

| Layout | CRC32 | Mediana 0.15 → 0.16 (ms) | P95 0.15 → 0.16 (ms) |
|---|---|---|---|
| 082ef5e8 | 4490ca89 | 1,993 → 0,601 | 2,477 → 2,451 |
| 082f2354 | 1e2c7ee4 | 3,510 → 0,685 | 3,974 → 3,828 |
| 082e7790 | d2053d47 | 3,272 → 0,569 | 4,083 → 2,995 |
| 082f76f4 | 270f68ec | 3,546 → 0,590 | 4,715 → 3,870 |

O teste isola a composição. Ainda falta medir no celular a apresentação, a primeira entrada nas cidades, a corrida junto à água e as trocas de cenário em 1× e 4×. Para esta compilação os móveis foram renderizados com 40 amostras sem redução de ruído porque o Blender disponível não incluía OpenImageDenoise. Os arquivos locais gerados ficam fora do Git.

## Versão 0.15 — personagens principais com folha própria

- `tools/sheets.py` corta `docs/folha-gary|leaf|misty|oak.jpg`. O esqueleto coincide com o da folha do principal, então `hero.Front` e `hero.Side` animam os quatro; só mudam os contornos de tronco, barra e braços. A Green usa os braços da Misty com a pulseira escurecida, pois na folha dela o cabelo e a bolsa os cobrem.
- `sheets.leader` leva a frente dos líderes (`docs/folha-lideres.jpg`) às proporções do elenco: cabeça ampliada e corpo encurtado numa única deformação contínua.
- `sheets.rear` faz costas e perfil dos líderes: folha do Blue recolorida (Brock, Surge, Koga), folha do professor (Blaine, Giovanni) ou roupa de `npc.Walker` com cabelo das folhas (Erika, Sabrina). Se chegar uma folha de nove poses de um líder, basta acrescentar os cortes em `CORE` e o nome em `WHO`.

## Versão 0.14 — NPCs sobre a folha do principal

- `tools/npc.py` monta cada NPC com os braços, as pernas, o rosto e o boné da folha, recoloridos sem perder a sombra. Cabelo, chapéus e roupas são desenhados por curvas, com o mesmo contorno. As coordenadas são as da folha.
- As poses especiais (bicicleta, pesca, surfe, itens, sentado, deitado) saem do mesmo boneco, inclusive as do principal.
- `tools/cast.py` continua sendo a lista de cores e peças. `tools/people.py` gera tudo em cerca de um minuto e meio, sem Blender.
- `tools/doll.py` ficou só com as formas básicas usadas pelos móveis. `tools/ink.py` saiu.

## Versão 0.13 — personagens na folha de referência

O corpo 3D dos NPCs descrito aqui foi substituído na 0.14.

A direção dos personagens é [docs/referencia-personagem.jpg](docs/referencia-personagem.jpg). Ela substitui a cabeça arredondada da 0.12.

- `tools/hero.py` recorta tronco, braços e pernas da folha e gera o andar (16 passos) em frente, costas e perfil. `tools/running.py` gera o correr (24 quadros): `GAIT` traz os ângulos de coxa, joelho e pé, e `swing` os do braço. No aplicativo a corrida tem relógio próprio, com um ciclo a cada 24 quadros (0,4 s), sem depender dos três desenhos do jogo.
- `tools/Stature.java` reduz as folhas de `hd/people` para 90% ao montar o APK, com os pés fixos. O tamanho é `SCALE`; a sombra em `native/actors.h` acompanha o mesmo valor. As folhas do repositório continuam no tamanho original. Também fornece a cabeça para as poses de bicicleta, pesca, surfe e itens.
- `native/trade.h` faz a evolução por troca com L+R. A 0.24 exigia oito trechos iguais e falhou na ROM PT-BR. Agora só rotinas pequenas usam assinatura (`native/routines.h`, gerado por `tools/routines.py`), o mapa é reconhecido durante o jogo e a memória usa os endereços já conhecidos da tradução. O código do aviso é a soma dos itens `NO_*`. `tests/Trade.java` passa na rev 1 e em duas compilações do pret com endereços e rotinas alterados, uma com os endereços conhecidos da PT-BR. Na 0.26 o teste passou também na ROM PT-BR, incluindo cancelamento e evolução com item. O teste fecha diálogos iniciados pela repetição de A antes de verificar a caminhada.
- `tools/doll.py` segue as medidas da folha: cerca de 23 pixels do GBA de altura, rosto com queixo, olhos pintados de frente e de perfil, boné alto. A câmera fica quase de frente, como na folha.
- `tools/ink.py` desenha o contorno externo e as linhas entre as peças.
- A protagonista feminina usa o modelo 3D, porque a folha só traz o personagem masculino.

## Versão 0.12 — personagens e interiores

### Personagens

1. `tools/doll.py` e `tools/cast.py` descrevem os modelos 3D (corpo, cabelo, roupa, poses). `tools/people.py` renderiza no Blender as folhas de `hd/people`, que são arte própria e ficam no Git.
2. `tools/things.py` redesenha Pokémon, itens e objetos a partir da ROM. O resultado vai para `build/hd/people` e fica fora do Git.
3. `tools/actors.py` gera `native/people.h`, a lista que liga cada personagem da ROM à sua folha.
4. `native/actors.h` encontra os gráficos na ROM, reconhece cada sprite na tela, apaga o original e desenha a folha com sombra, reflexo e o tom da paleta. Entre dois quadros do jogo entram passos intermediários. Campaign.loadCast carrega as folhas em segundo plano e o núcleo guarda até 28.

Um personagem aparece com o desenho original só enquanto a folha dele carrega, ou se ela faltar.

### Interiores

`tools/furniture.py` modela os móveis em 3D. `tools/rooms.py` os encontra nos mapas internos, limpa o piso e a parede atrás deles e coloca o modelo no lugar. Pisos, paredes e peças sem modelo próprio são repintados a partir da ROM.

### Limites

- Ginásios têm piso, paredes, plantas e estátuas novos. Mecanismos e peças exclusivas mantêm a forma original, repintada.
- Janela de diálogo, menus e batalhas não mudaram.
- Conferir em aparelho a fluidez em 1× a 4×, o uso de memória e a troca de mapas.

## Versão 0.11 — todos os mapas na referência 3D

A direção visual é [docs/referencia-hd.jpg](docs/referencia-hd.jpg). Ela substitui o conceito da 0.9 e a camada genérica da 0.10.

### Produção da arte

1. `tools/reference.py` lê a referência e grava em `hd/` os materiais contínuos de 256 × 256, os recortes em `hd/sprites` e a pintura de Pallet encaixada na grade de 24 × 20 blocos.
2. `tools/gba.py` lê da ROM a tabela de mapas, os conjuntos de blocos, paletas e atributos. Os formatos vêm do [pret/pokefirered](https://github.com/pret/pokefirered). Aceita a FireRed 1.1 original e a tradução, cujas tabelas ficam 0x120b8 bytes adiante.
3. `tools/paint.py` define as regras: troca de cores da ROM pelas da referência, material de cada pixel, bordas de terra e grama, árvores, flores, placas e barrancos.
4. `tools/tiles.py` pinta os 10.167 blocos. Cada um é ampliado 4× pelo Real-ESRGAN junto com a vizinhança mais comum nos mapas. O resultado em `build/hd` tem dois arquivos por conjunto, cor e material, e fica fora do Git por derivar da ROM.

### Composição no jogo

`native/field.h` procura cada bloco visível pelas 12 entradas que o jogo grava nas três camadas, sem depender do mapa. Campaign.loadTiles carrega os atlas do mapa atual e o núcleo guarda até sete conjuntos. O compositor soma o detalhe do material, anima a água, recorta a borda do mato alto, projeta sombras dos objetos e repete os escurecimentos da paleta. Personagens, textos e efeitos continuam vindos da ROM, suavizados por Scale2x. Red mantém o atlas próprio.

### Limites

- A geometria não é 3D em tempo real. A câmera, as colisões e as proporções continuam as do jogo.
- Prédios e móveis preservam o desenho original ampliado. Os modelos da referência só existem para Pallet.
- Portas em animação e efeitos com transparência podem mostrar blocos originais.
- Conferir em aparelho o tempo de quadro, a troca de conjuntos ao mudar de mapa e as cores.

## Histórico da 0.10 — camada de mapa na campanha principal

**Menu → Mapa e batalhas** alterna entre HD e GBA. A opção aproveita a preferência de cenários anterior. Quem já tinha desativado os cenários precisa reativá-los. A exploração independente da 0.9 continua disponível.

### Como a arte entra no jogo

- O núcleo continua responsável por movimentos, colisões, NPCs, eventos, diálogos e saves. Campaign.Pad chama fieldFrame uma vez por quadro apresentado, inclusive nas velocidades de 2× a 4×. A camada de 960 × 640 usa texturas próprias. O quadro original permanece disponível para voltar ao modo GBA.
- native/field.h reconhece os registros das três camadas de cenário e lê as peças em VRAM, com suas paletas e orientação. O compositor só troca o fundo quando a cor observada coincide com a do cenário. O conteúdo da camada de texto é protegido. Efeitos de mistura, menus e transições que não correspondem a um quadro de exploração podem voltar ao original.
- Em Pallet a posição da câmera é estimada pelas construções e caminhos visíveis. Se faltar referência suficiente, entra o tratamento compartilhado. O treinador parado da imagem é coberto com piso adjacente. As nove poses de Red são selecionadas pela correspondência do sprite em memória, com recorte em caso de oclusão inferior. Outros personagens e poses especiais continuam com sprites originais.
- As demais áreas usam peças compartilhadas, incluindo árvores, flores, água, grama, grama alta com vento e pisos. hd/materials.png fornece variações de superfície para os detalhes que mantêm os desenhos e a paleta da ROM. O tratamento é parcial. Prédios, móveis, NPCs e ginásios ainda não têm todos arte exclusiva. Os 63 cenários de batalha anteriores continuam separados da camada de exploração.

### Verificação e continuidade

A tabela desta revisão contém 181 layouts com o conjunto geral e 183 com o conjunto de edifícios. A contagem exclui referências nulas e Unused1. CheckHD examina os ponteiros da ROM e as dimensões dos arquivos no pacote. Essa verificação não simula uma visita aos 364 layouts.

O replay JNI verifica a ativação nas casas, em Pallet, no laboratório e na Rota 1, a seleção de Red e a saída da camada durante batalhas. O teste em computador não executa a composição final do Canvas do Android. Em aparelho ARM64, conferir câmera em movimento, placas, portas, oclusão na grama e desempenho. Priorizar revisão visual da Floresta de Viridian, ginásios, cavernas escuras, surfe, bicicleta e Ilhas Sevii. Para ampliar o nível de detalhe, cadastrar novas peças e fachadas por conjunto secundário, mantendo os eventos dinâmicos da ROM visíveis.

## Histórico da versão 0.9 — direção aprovada

A prioridade é reconhecer FireRed à primeira vista. Preservar a câmera, os caminhos verde-menta, as árvores em camadas, as proporções do mapa e os contornos do treinador.

Em **Menu → Explorar Pallet HD • prévia**, o exterior usa o [conceito aprovado](docs/pallet-conceito.png) de 1374 × 1145. O build inclui a imagem sem conversão. Main.Game.landscape cobre o treinador fixo com um trecho do caminho e desenha o [atlas independente](hd/trainer.png) de 1254 × 1254 em nove poses. O movimento lateral direito usa espelhamento. Ao alterar a arte, revisar recortes, âncoras dos pés, cobertura do caminho e posições das portas.

A prévia continua separada da história. Próximo passo após validar o exterior no aparelho é sincronizar a arte com o mapa e os atores da campanha. Usar a direção aprovada para os interiores. O plano anterior de modelos 3D fica arquivado. O material de Blender da 0.8 está em legacy08/ e fica fora do APK.

## Histórico da 0.8

## Proposta

Reconstruir Kanto em 2,5D com personagens volumétricos, materiais nítidos, câmera levemente inclinada e animação ambiental. A arte deve ser produzida em alta resolução desde a origem. A campanha continua usando a ROM PT-BR v1.1 e o núcleo mGBA para preservar as regras, os saves, a tradução e os cheats. O objetivo de longo prazo é renderizar em OpenGL ES 3 com meta de 1080p e 60 quadros por segundo em aparelhos compatíveis. Esses números ainda precisam de medição.

## Entrega 0.8

Na campanha, abra **Menu → Explorar Pallet HD • prévia**. Use o botão abaixo do direcional para comparar HD e clássico na mesma posição. Voltar retorna à campanha. A exploração tem posição própria e não avança a história.

- O Blender gera a cidade com casas, laboratório, árvores, jardim, lago, iluminação e sombras estáticas. A câmera ortográfica mantém as portas alinhadas à grade de 24 × 20 blocos.
- O treinador tem boné, mochila, três orientações e três poses por orientação. O jogo espelha a lateral para andar à direita. A câmera do personagem tem inclinação própria para mostrar os olhos sob o boné.
- O Android compõe as imagens pré-renderizadas em Canvas. O mapa tem 1920 × 1600 pixels e cada pose tem 192 × 192 com transparência. Na escala atual a janela mostra 1200 × 800 pixels da arte. A câmera acompanha a caminhada e para nas bordas. Há brilho animado na água, grama ao vento ao sul e sombra sob o personagem.
- Os interiores usam a arte clássica. Não há NPCs na prévia. O botão HD aparece no exterior. As colisões continuam em native/world.cpp e as transições em Main.java.

## Como retomar

Os modelos são procedurais. O arquivo editável é tools/pallet.py, que constrói as malhas, materiais, luz e câmeras. Os PNGs originais em legacy08/ já permitem compilar sem Blender. Para alterar a arte, execute na raiz com Blender 4.3 e Cycles em CPU.

```sh
blender -b --python-exit-code 1 -P tools/pallet.py -- town
blender -b --python-exit-code 1 -P tools/pallet.py -- hero
```

Siga BUILD.md para montar o núcleo e assinar o APK com a mesma chave. Com JDK 11 ou superior, execute `java tests/CheckHD.java FireRed.apk`. O teste abre o APK e verifica dimensões, transparência e poses distintas. Mantenha a ROM, o APK, a chave e os saves fora do Git.

## Plano original da 0.8, substituído pela revisão acima

1. Testar em Android ARM64. Caminhar das casas até o laboratório e o lago, atravessar cada porta, alternar HD e clássico, girar o aparelho e voltar à campanha. Conferir o uso de memória e a fluidez em 1× e 4×. Registrar modelo, resolução, tempo de quadro e eventuais problemas.
2. Instrumentar a campanha em native/bridge.h. Identificar mapa, deslocamento da câmera, orientação, pose e coordenadas dos atores a cada quadro apresentado. Validar primeiro com uma sobreposição de diagnóstico durante um replay por Pallet. Preservar diálogos, transições e menus.
3. Separar terreno, elementos de primeiro plano e atores. Usar profundidade para ocultar o treinador atrás de obstáculos. Ativar HD apenas nos mapas e estados reconhecidos, voltando automaticamente ao quadro original nas demais situações. Não desenhar o herói duas vezes.
4. Exportar malhas e materiais para renderização em tempo real, medir o custo no Android e validar sombras, reflexos e animação antes de expandir para interiores, Rota 1, Viridian e batalhas.

## Conclusão desta etapa

A versão 0.8 permite avaliar o estilo e a navegação no exterior de Pallet. O pacote e a arte podem ser verificados em computador. A validação em telefone, a sincronização com a campanha e a renderização 3D em tempo real seguem pendentes. Considerar a integração de Pallet concluída quando uma partida real atravessar a cidade, conversar com NPCs, entrar e sair de edifícios, salvar e carregar sem perder posições, controles ou diálogos.
