# Firered-native

Protótipo Android ARM64 em português. O projeto usa uma cópia local da tradução FireRed PT-BR v1.1. A ROM, o APK com a ROM, os saves e a chave de assinatura ficam fora do repositório.

## Versão 0.27

Na página Estatísticas do resumo, o nome em vermelho indica o atributo favorecido pela Nature e o azul indica o prejudicado. Lonely destaca Ataque em vermelho e Defesa em azul. HP, números e Natures neutras mantêm as cores originais. A mudança é visual e automática.

## Versão 0.26

- Integra a 0.25 do Claude com os controles da branch perf-map. SELECT e START ficam abaixo de A/B, inclusive no modo invertido. Arrastar o direcional mantém o mesmo grupo de toque.
- O protagonista e os NPCs passam de 80% para 90% do desenho original. Os pés permanecem ancorados e a sombra acompanha a mudança.
- No Túnel Rochoso, toque e solte L sozinho para iluminar os dois andares sem ensinar Flash. A iluminação é temporária e termina ao sair, reiniciar ou carregar um estado. Com a evolução por troca habilitada em Menu → Cheats, L + R continua pedindo a evolução. A combinação não acende o Flash.
- As pinturas opcionais da Rota 1 e da Floresta de Viridian usam o mesmo carregamento por partes das cidades da 0.25. Veja [PINTURAS.md](PINTURAS.md).

## Versão 0.25

- **Evolução por troca na tradução**: a 0.24 recusava a ROM PT-BR, que tem rotinas alteradas. A busca agora depende de menos trechos iguais. Se algo ainda faltar, o aviso mostra um código.

## Versão 0.24

- **Evoluir Pokémon de troca**: ligue em **Menu → Cheats** e, no mapa, aperte **L e R juntos**. O primeiro da equipe que evolui por troca evolui com a cena original. Quem precisa de item, como Onix, deve estar segurando o item, que é gasto. Com o cheat ligado, L e R não abrem a Ajuda no mapa.

## Versão 0.23

- **Proporção**: o personagem principal e todos os NPCs ficaram 20% menores, perto da altura das portas.

## Versão 0.22

- **Corrida refeita** de Red e Green: joelhos e cotovelos dobram, o calcanhar sobe, os braços vão contra as pernas e o corpo sai do chão entre as passadas.

## Versão 0.21

- **Todas as cidades de Kanto pintadas**: Viridian, Vermilion, Lavender, Celadon, Fuchsia, Cinnabar e Saffron se juntam a Pallet, Pewter e Cerulean.
- As rotas reaproveitam 1.595 blocos dessas pinturas.

## Versão 0.20

- **Cerulean pintada no Nano Banana** a partir do mapa exportado do jogo, com Pewter como referência de estilo.
- Montanhas, entradas de caverna, cercas brancas, sebes e margens de Cerulean passam para os outros mapas. Os blocos reaproveitados subiram de 340 para 809.

## Versão 0.19

- **Pewter usa a pintura completa** feita a partir do mapa exportado do jogo. O aplicativo aceita agora uma pintura por mapa, carregada aos poucos em volta da câmera.
- Os desenhos de Pewter (árvores, Centro Pokémon, loja, ginásio, toras, barrancos, arbustos, placas e flores) passam a valer em todas as cidades e rotas que usam os mesmos blocos. Grama, terra e calçamento também vêm dessa pintura.

## Versão 0.18

O mapa HD usa materiais de Pallet em telhados, arbustos, placas, cercas, grama e caminhos. A aplicação é feita durante a montagem do APK. Veja os [detalhes de cobertura](CONTINUIDADE.md).

## Versão 0.17

Nove folhas de personagens receberam novos cortes de cabelo com base nos sprites de mapa de FireRed. A [tabela de referências](CONTINUIDADE.md) indica o original de cada desenho.

## Versão 0.16

- O mapa HD reaproveita o terreno já desenhado durante a caminhada. Água, clima e personagens continuam animados. A preparação das texturas de cada região roda em segundo plano.
- Revisamos 72 folhas de NPCs a partir da arte do jogo. Ajustamos proporções, apoio dos pés e movimento da cabeça e recuperamos detalhes de roupas e acessórios. Os personagens com folhas próprias da versão 0.15 mantêm seus desenhos.

## Versão 0.15

- **Blue, Green, Professor Carvalho e Misty usam as próprias folhas de arte** (`docs/folha-*.jpg`), parados e andando em quatro direções. A Green também corre, pedala, pesca e surfa com o desenho da folha.
- **Brock, Lt. Surge, Erika, Koga, Sabrina, Blaine e Giovanni usam de frente a [folha dos líderes](docs/folha-lideres.jpg)**, com pose e acessórios. Costas e perfil, que a folha não traz, foram montados com a mesma arte recolorida.

## Versão 0.14

- **Todos os personagens usam a mesma arte do principal.** Os NPCs e a protagonista têm o corpo, o rosto, o traço e a animação da [folha de referência](docs/referencia-personagem.jpg), com cabelo, chapéu e roupa próprios.
- **Bicicleta, pesca, surfe e itens** também usam o desenho da folha. Não há mais personagem em 3D.

## Versão 0.13

- **Personagem principal igual à [folha de referência](docs/referencia-personagem.jpg).** Andar e correr usam o próprio desenho da folha, animado por partes em quatro direções. Bicicleta, pesca e surfe usam a mesma cabeça.
- **NPCs refeitos nesse estilo.** Cabeça menor e com queixo, olhos grandes, cabelo em mechas, bonés altos e contorno fino.

## Versão 0.12

- **Personagem principal refeito em 3D.** Andar, correr, pedalar, pescar e surfar usam um modelo próprio, visto do mesmo ângulo do cenário. A caminhada e a corrida têm passos intermediários, e o desenho original não reaparece ao correr.
- **NPCs no mesmo estilo.** Os personagens da ROM usam o mesmo tipo de modelo, com roupas e cores próprias. Pokémon, itens e objetos do mapa também foram redesenhados.
- **Interiores refeitos.** Casas, Centros Pokémon, lojas, ginásios, laboratórios e demais prédios ganharam pisos, paredes e móveis novos em 3D.

Veja [como é feito e os limites](CONTINUIDADE.md).

## Versão 0.11

Todos os mapas usam a [referência visual aprovada](docs/referencia-hd.jpg), em estilo de maquete 3D vista de cima. Com **Menu → Mapa e batalhas → HD** ligado, os 364 mapas da ROM são desenhados com 64 × 64 pixels por bloco. Terra, grama, água, mato alto, árvores, flores e placas vêm da referência. Pallet usa a própria imagem. Prédios, móveis, cavernas e interiores foram redesenhados a partir da ROM com a mesma paleta, contornos suaves e sombras projetadas.

- A variante sem ROM (**FireRed HD**) instala ao lado da versão anterior e pede o arquivo `.gba` na primeira abertura.
- **Menu → Importar save (.sav)** recebe o arquivo criado por **Exportar save** em outra instalação.

Veja [como a arte é produzida e os limites](CONTINUIDADE.md).

## Versão 0.10

**Menu → Mapa e batalhas → HD** ativa a camada gráfica durante a campanha. Pallet usa o desenho aprovado. Os demais mapas recebem materiais compartilhados e mantêm detalhes da ROM. Veja a [cobertura e os limites da versão](CONTINUIDADE.md).

## Versão 0.9

O exterior em **Menu → Explorar Pallet HD • prévia** usa a [arte aprovada](docs/pallet-conceito.png) e uma [folha de nove poses](hd/trainer.png). O botão abaixo do direcional troca o visual. A campanha permanece separada.

## Versão 0.8

Abra **Menu → Explorar Pallet HD • prévia** para testar o exterior em 2,5D. A exploração é separada da campanha. Veja [proposta, entrega e próximos passos](CONTINUIDADE.md).

## Versão 0.7

Abra **Menu → Cheats** na campanha. Cada interruptor controla um efeito do núcleo. Todos começam desligados em um processo novo. Use **Desligar todos** para limpar a seleção atual. Os estados de jogo não guardam a seleção de cheats.

- EXP para toda a equipe estende a recompensa aos integrantes no banco com HP, abaixo do nível 100 e fora de ovos. A divisão inicial usa os participantes reais. O item Exp. Share mantém seus próprios bônus.
- EXP em dobro multiplica o valor final de cada recompensa de batalha, até 32.767 por entrega. Pode ser combinado com a EXP para toda a equipe.
- Captura 100% garante o resultado ao lançar uma bola em encontros que permitem captura. A bola continua sendo consumida. Treinadores e eventos especiais mantêm suas regras.
- Sem encontros aleatórios usa a opção interna do jogo para encontros comuns ao andar ou surfar. Eventos de história, pesca e treinadores seguem as regras do jogo.
- Turbo A repete o botão quando mantido pressionado e também pode confirmar opções em diálogos.
- Ataque e defesa incluem os atributos especiais. Velocidade, precisão e evasão elevam os respectivos estágios do Pokémon em campo.
- Dano extremo aumenta o poder ofensivo do jogador e reduz a defesa do adversário. Imunidades e golpes com dano fixo podem manter suas regras.

Use um estado antes de experimentar. Os efeitos de atributos são temporários. Os três novos interruptores atuam durante a distribuição da EXP e o cálculo da captura. As consequências de ações realizadas, como vitórias e experiência, permanecem na partida. A implementação depende da revisão PT-BR verificada pelo build.

## Interface e campanha

A tela cheia é ativada depois que a janela recebeu foco e os controles foram anexados. Os cenários são convertidos para RGB565 durante a compilação com tools/PackArt.java. Em caso de falha de leitura, a tela informa a etapa sem substituir o save.

Abra o jogo na horizontal. Os dois lados do celular aceitam toque simultâneo. Em **Menu → Controles**, troque a cruz por alavanca virtual, aumente os botões, inverta os lados e ative ou desative a resposta tátil. As preferências ficam salvas.

Na campanha, o botão superior esquerdo alterna entre 1×, 2×, 3× e 4×. A aceleração depende do dispositivo. O áudio volta em 1×. **Salvar** e **Carregar** usam três espaços privados para estados do núcleo, com data e confirmação antes de substituir. Carregar retorna à velocidade normal. Os estados permanecem no armazenamento do app e podem depender da versão do núcleo. Mantenha também o save pelo menu do próprio jogo.

A campanha abre com o núcleo mGBA 0.10.5 compilado para ARM64. O código de jogo da campanha roda sob emulação. O item Menu → Explorar Pallet nativa abre o protótipo independente em C++ da versão 0.2. Voltar retorna à campanha. As duas posições são independentes.

Use START e o menu de salvar do jogo para gravar a campanha. A aplicação persiste a memória Flash de 128 KiB em campanha.sav no armazenamento privado a cada 180 quadros e ao pausar. Use Menu → Exportar save após concluir SALVAR para guardar um arquivo .sav fora do app. Desinstalar o app apaga os dados locais. A mudança para o segundo plano não cria um ponto de restauração da sessão.

Toque em Menu → Mapa e batalhas para alternar entre o visual do GBA e as ilustrações em perspectiva. O renderizador identifica o mapa pela estrutura em 0x02036E18 e a camada BG3 pela tabela de blocos em VRAM. A substituição mantém sprites e interface. A vegetação é animada por grupos de lâminas com fases distintas e a água por deslocamento horizontal.

| Arquivo | Locais |
| --- | --- |
| places.png | Ginásio de Brock e Floresta de Viridian |
| gyms.png | Cerulean, Vermilion, Celadon, Fuchsia, Saffron, Cinnabar, Viridian e laboratório de Carvalho |
| league.png | Salas da Elite dos Quatro e do Campeão, Torre Pokémon, esconderijo Rocket e Silph Co. |
| journey.png | Convés e interior do navio, Zona Safari, usina, mansão, caverna de gelo, Monte Lua e Floresta das Frutas |
| routes.png | Oito paisagens de rotas, incluindo píer, ciclovia e caminho para a Liga |
| islands.png | Dojô, Cassino, Torre de Treinadores e paisagens das ilhas |
| summits.png | Cavernas, rochedos, vulcão e ruínas |
| harbors.png | Sete vistas da água nas cidades e uma vila insular |
| scenes.png | Fundos por terreno para rotas, mar, cavernas, areia e interiores |

As ilustrações são 2D. O enquadramento reserva o primeiro plano ao jogador e a faixa superior ao adversário. O ponto de vista é fixo por local. Os demais locais compartilham fundos por terreno. Transições, escurecimentos e alguns ataques podem diferir do visual original.

## Testes e limites

Há 242 identificadores de mapas em [native/locations.h](native/locations.h). Vários andares e rotas compartilham uma ilustração. O terreno também influencia a escolha, por exemplo em encontros na água. O pacote tem 63 fundos carregados, incluindo alternativas genéricas.

Testes no Linux com o núcleo da campanha

- Abertura, seleção do inicial e batalha do rival com seleção automática do laboratório.
- Troca entre fundo original e redesenhado durante a batalha.
- Fim do combate no laboratório e encontro selvagem na Rota 1. O teste JNI verificou o cenário e a variação de pixels na grama entre quadros.
- Renderização isolada de 242 mapas por injeção do identificador e do terreno de teste, comparando 38.400 pixels por quadro.
- Gravação de um save pela interface do jogo, encerramento do processo e retorno ao quarto em novo processo usando Continuar.
- Estado recuperado em outro processo, com comparação dos quadros após 240 passos em 1×, 2×, 3× e 4×.
- Testes da geometria dos controles em seis formatos e oito combinações de preferências.

A exportação pelo seletor de arquivos, os botões por toque e a reprodução no dispositivo ainda precisam de testes Android. A campanha não foi jogada até os créditos. A recompilação nativa integral segue em aberto.

## Referências e fontes

- [Instruções de compilação](BUILD.md) e [análise inicial da tradução](ANALISE.md).
- [mGBA 0.10.5](https://github.com/mgba-emu/mgba/tree/26b7884bc25a5933960f3cdcd98bac1ae14d42e2). Código modificado disponível pelo patch core.patch e pelos cabeçalhos em native. As alterações nesses arquivos do núcleo seguem a [MPL 2.0](LICENSE-mGBA).
- [pret/pokefirered](https://github.com/pret/pokefirered/tree/ce6406d8c2eaf46d543c8a2606de0c3cb1951982) para entender layouts, eventos e camadas gráficas.
- [Eidos](https://github.com/Project-Holon/eidos/blob/c5019e6/docs/battle-backdrop.md) como referência de enquadramento por local. Nenhum código ou modelo do projeto foi incorporado.
