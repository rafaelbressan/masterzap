# Contribuições diretas

Conversas e acréscimos mandados diretamente ao MasterWhats desde dezembro de
2026. Ninguém escreve aqui à mão: quem contribui grava em
[`data/entrada/`](../entrada/LEIA-ME.md), e `scripts/importar_entrada.py`
converte para estes arquivos.

| Arquivo | Conteúdo |
|---|---|
| `conversas.json` | Uma entrada por conversa nova: o contato (`name`), como estava salvo (`saved_as`), o telefone, a fonte e o selo padrão |
| `mensagens.jsonl` | Uma linha por mensagem, no formato de `data/fork/mensagens.jsonl`, com `id` estável; um acréscimo a uma conversa que já existe traz `after` (a mensagem que vem antes dela no mesmo dia) |
| `fontes-mapa.json` | De `source_ref` (o começo do nome da fonte, como quem contribui escreve) para `source_id` e selo de `data/sources.json`. A primeira linha que casar vale; a de `padrao` vazio é a das mensagens sem fonte publicada |

## Fonte e selo

| De onde veio | Selo |
|---|---|
| Documento oficial com o PDF em `data/source/` (vai para a pasta do documento, como `data/inq-5026/`) | `verificado` |
| Veículo de imprensa identificado | `imprensa` |
| Documento oficial sem o PDF; reportagem de veículo não identificado | `nao-verificado` |
| Paráfrase ou resumo | `reconstruido` |
| Sem fonte publicada | `exclusivo` (fonte `masterwhats-exclusivo`): "Exclusivo do MasterWhats" |

Nenhum campo diz como ou quando o material chegou: o conversor tira esses
trechos (`rastro-de-origem`) e recusa nome de arquivo com a data de recebimento.
