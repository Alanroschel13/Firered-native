# Pinturas de mapa

## Versão 0.26

As cidades agora vêm de hd/maps da 0.25. As instruções abaixo sobre as pinturas de cidade da 0.19 são históricas. Para incluir a Rota 1 e a Floresta de Viridian, extraia apenas 089.jpg e 117.jpg conforme os comandos abaixo. MapTextures gera os fundos de 64 pixels por bloco e Paintings divide cada um em quadrados para o carregador da 0.25. Sem esses dois arquivos, os mapas continuam usando os atlas. O ajuste de estatura fica em tools/Stature.java e native/actors.h.

## Reproduzir a 0.19

O repositório inclui a arte de Pewter e a configuração de cinco fundos. Para o mesmo conteúdo dos APKs privados, use os JPEGs originais do arquivo Maps 1.zip. Na raiz, com a variável MAPS_ZIP apontando para esse arquivo, execute

```bash
mkdir -p build/paintings-source
unzip -p "$MAPS_ZIP" Cerulean.jpeg > build/paintings-source/081.jpg
unzip -p "$MAPS_ZIP" Gemini_Generated_Image_0f5732f8b81878f0.jpeg > build/paintings-source/079.jpg
unzip -p "$MAPS_ZIP" Gemini_Generated_Image_f875ecedaadf58cb.jpeg > build/paintings-source/089.jpg
unzip -p "$MAPS_ZIP" Gemini_Generated_Image_ace6f74a4303ec58.jpeg > build/paintings-source/117.jpg
```

Recompile o núcleo com os novos cabeçalhos e gere o APK conforme BUILD.md. O build aceita outra pasta pela variável MAP_ART. Sem um JPEG opcional, o mapa utiliza os blocos da 0.18. Não adicione o ZIP, os JPEGs particulares ou o APK ao Git.

## Método usado em Pewter

1. Exporte o fundo da ROM usando MapExport. Anote a proporção e os pontos de entrada do CSV. Em Pewter são 48 × 40 blocos, com proporção 6:5. O centro da porta do museu está em (17,5 / 48, 6,5 / 40).
2. Use a exportação como primeira referência e mantenha o mapa inteiro. Use Viridian e Pallet para orientar a pintura. Preserve o eixo das ruas, a direção das fachadas, a cor dos telhados e cada recorte entre árvores. Peça copas sobrepostas em camadas, sombras curtas para baixo e à direita, esquadrias com relevo, telhas individuais, grama em tufos e pavimento local. Em Pewter, mantenha a pedra clara e o museu rosa. Exclua personagens, animais, itens e textos.
3. Compare o resultado com o original nas entradas e bordas. Em MapTextures.Surface, cada par relaciona uma linha da grade à coordenada na pintura. Ajuste nos dois eixos. Os retângulos de exclusão buscam textura em áreas próximas para evitar figuras fixas. Para novas pinturas, prefira fundos já vazios. Se uma porta sumiu ou uma estrada mudou de lado, peça uma correção local antes de integrar.
4. Cadastre o ID e o tamanho em native/field.h e no carregador de Campaign.java. Confira os limites da grade de paintedOrigin, hoje 54 × 69, e a largura usada para codificar a posição. Adicione uma cena de teste em tests/Paintings.java.
5. Confira a travessia de portas, a transição para rotas vizinhas, a água, as batalhas, o movimento dos NPCs e o retorno de um estado salvo. Em áreas repetitivas, observe se a imagem alterna para o atlas antigo. Teste o consumo de memória na floresta, o maior fundo do lote.

O método depende de revisão visual. As coordenadas de uma pintura não devem ser reaproveitadas para outra sem conferência.
