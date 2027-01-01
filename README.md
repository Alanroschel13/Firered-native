# Firered-native

Protótipo Android ARM64 em português. O projeto usa uma cópia local da tradução FireRed PT-BR v1.1. A ROM, o APK com a ROM, os saves e a chave de assinatura ficam fora do repositório.

## Versão 0.4

A campanha abre com o núcleo mGBA 0.10.5 compilado para ARM64. O código de jogo da campanha roda sob emulação. O item Menu → Explorar Pallet nativa abre o protótipo independente em C++ da versão 0.2. Voltar retorna à campanha. As duas posições são independentes.

Use START e o menu de salvar do jogo para gravar a campanha. A aplicação persiste a memória Flash de 128 KiB em campanha.sav no armazenamento privado a cada três segundos e ao pausar. Use Menu → Exportar save após concluir SALVAR para guardar um arquivo .sav fora do app. Desinstalar o app apaga os dados locais. A mudança para o segundo plano não cria um ponto de restauração da sessão.

Toque em Cenários para alternar entre o visual do GBA e as ilustrações em perspectiva. O renderizador identifica o mapa pela estrutura em 0x02036E18 e a camada BG3 pela tabela de blocos em VRAM. A substituição mantém sprites e interface. A vegetação é animada por grupos de lâminas com fases distintas e a água por deslocamento horizontal.

| Arquivo | Locais |
| --- | --- |
| places.png | Ginásio de Brock e Floresta de Viridian |
| gyms.png | Cerulean, Vermilion, Celadon, Fuchsia, Saffron, Cinnabar, Viridian e laboratório de Carvalho |
| league.png | Salas da Elite dos Quatro e do Campeão, Torre Pokémon, esconderijo Rocket e Silph Co. |
| journey.png | Convés e interior do navio, Zona Safari, usina, mansão, caverna de gelo, Monte Lua e Floresta das Frutas |
| routes.png | Oito paisagens de rotas, incluindo píer, ciclovia e caminho para a Liga |
| scenes.png | Fundos por terreno para rotas, mar, cavernas, areia e interiores |

As ilustrações são 2D. O enquadramento reserva o primeiro plano ao jogador e a faixa superior ao adversário. O ponto de vista é fixo por local. Os demais locais compartilham fundos por terreno. Transições, escurecimentos e alguns ataques podem diferir do visual original.

## Testes e limites

Há 167 identificadores de mapas em [native/locations.h](native/locations.h). Vários andares e rotas compartilham uma ilustração. O terreno também influencia a escolha, por exemplo em encontros na água. O pacote tem 39 fundos carregados, incluindo alternativas genéricas.

Testes no Linux com o núcleo da campanha

- Abertura, seleção do inicial e batalha do rival com seleção automática do laboratório.
- Troca entre fundo original e redesenhado durante a batalha.
- Fim do combate no laboratório e encontro selvagem na Rota 1. O teste JNI verificou o cenário e a variação de pixels na grama entre quadros.
- Renderização isolada de 167 mapas por injeção do identificador e do terreno de teste, comparando 38.400 pixels por quadro.
- Gravação de um save pela interface do jogo, encerramento do processo e retorno ao quarto em novo processo usando Continuar.

A exportação pelo seletor de arquivos, os botões por toque e a reprodução no dispositivo ainda precisam de testes Android. A campanha não foi jogada até os créditos. A recompilação nativa integral segue em aberto.

## Referências e fontes

- [Instruções de compilação](BUILD.md) e [análise inicial da tradução](ANALISE.md).
- [mGBA 0.10.5](https://github.com/mgba-emu/mgba/tree/26b7884bc25a5933960f3cdcd98bac1ae14d42e2). Código modificado disponível pelo patch core.patch e pelos cabeçalhos em native. As alterações nesses arquivos do núcleo seguem a [MPL 2.0](LICENSE-mGBA).
- [pret/pokefirered](https://github.com/pret/pokefirered/tree/ce6406d8c2eaf46d543c8a2606de0c3cb1951982) para entender layouts, eventos e camadas gráficas.
- [Eidos](https://github.com/Project-Holon/eidos/blob/c5019e6/docs/battle-backdrop.md) como referência de enquadramento por local. Nenhum código ou modelo do projeto foi incorporado.
