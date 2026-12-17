# Instruções para a IA que transcreve conversas

Você vai transformar prints ou textos numa conversa para o MasterWhats.

1. Leia `data/entrada/LEIA-ME.md` inteiro antes de começar. O formato está em
   `data/entrada/_exemplo.json` e cada campo em `data/entrada/esquema.json`.
2. Grave o arquivo em `data/entrada/<conversa>.json`. Nunca em
   `data/conversations/`, que é gerada pelo build.
3. `source_ref` é a fonte publicada, como está em
   `data/contribuicoes/fontes-mapa.json`, ou vazio quando não há fonte
   publicada. Nunca escreva em nenhum campo quando, como ou de quem o material
   chegou: nada de "fornecido pelo usuário", "colado em", "imagem 2" ou nome de
   arquivo do WhatsApp. O repositório é público e o histórico não se apaga.
4. Horário de Brasília, sem fuso. Data que o print não mostra: só o mês, sem
   inventar o dia.
5. Material exclusivo (sem fonte publicada): nada sobre o print em si nas
   notas (o nome no alto da tela, o que foi tarjado, recortado ou marcado).
   Um print de jornal é fonte publicada: use a linha do veículo no mapa.
6. Antes de entregar, rode `npm run conferir`. Corrija tudo o que aparecer
   com ✗, e apague os trechos que aparecem em ⚠ "Texto que diz como o
   material chegou" (no seu computador ela mostra cada um). Os itens
   "arrumado sozinho" não precisam de nada.
