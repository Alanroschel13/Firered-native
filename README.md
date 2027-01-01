# FireRed PT-BR em Android ARM64

Referência analisada em https://github.com/pret/pokefirered/tree/ce6406d

Execute `python3 tools/rom.py "arquivo.gba"` com Python 3. O teste conta padrões binários, não diálogos únicos. A barra vertical representa quebra de linha. F4 parece representar ã em vez do ä de charmap.txt. Confirmar visualmente na fonte e verificar outros acentos antes da conversão.

## Plano de integração

1. Seguir INSTALL.md da referência e executar `make compare_firered_rev1`. Conferir o SHA-1 inglês dd5945db9b930750cb39d00c84da8571feebf417. A ROM enviada tem SHA-1 51ab6d001412cdc3d6da16fb824ab8084123b1dd. A revisão do cabeçalho é uma pista. Comparar código e tabelas antes de assumir offsets iguais.
2. Usar símbolos do ELF inglês para localizar scripts e seguir referências na tradução. Começar pelo texto em 0x1730ae, que pode estar no meio de uma mensagem. Identificar o início real e o script que o exibe. Preservar comandos, variáveis, paginação e terminadores. Validar a largura das linhas com a fonte traduzida.
3. Em src/script.c e src/scrcmd.c, separar endereços GBA de 32 bits dos ponteiros nativos. Resolver dados por região e limites, funções por tabela explícita. Nunca executar endereços da ROM diretamente.
4. Isolar em src/main.c a leitura de teclas, interrupções, DMA, vídeo e áudio. Começar com uma janela SDL e um diálogo real acionado pelo script. Conferir caracteres, quebra e avanço com A. Só depois ligar ao NDK arm64-v8a e testar toque e retomada.
5. Para saves, preservar os setores e os dois slots de include/save.h. Testar ida e volta com cópia de um save de 128 KiB. Verificar checksums e carregamento após reinício.

Apenas a inspeção binária foi executada. O pacote não contém a ROM nem o código do jogo.
