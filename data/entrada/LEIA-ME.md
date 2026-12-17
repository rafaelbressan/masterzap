# Como mandar conversas para o MasterWhats

Este é o caminho para pôr uma conversa nova no site, ou acrescentar mensagens a
uma que já existe. Você escreve no formato de sempre, e um conversor transforma
o arquivo no formato do site. Se algo estiver errado, o próprio repositório diz
o quê, onde e como consertar.

## Em uma frase

**Salve a conversa em `data/entrada/<nome-da-conversa>.json`, no formato de
[`_exemplo.json`](_exemplo.json), e nunca mexa em `data/conversations/`.**

## Antes de enviar

O repositório é **público**, e o histórico do GitHub **não se apaga**. Leia
[O que nunca escrever](#o-que-nunca-escrever) antes do primeiro envio: o que
vai num commit fica visível para sempre, mesmo que depois seja corrigido.

Se puder, rode a conferência no seu computador antes de enviar (ou peça à sua
IA que rode):

```bash
npm run conferir
```

Só no seu computador ela mostra o trecho exato de cada problema de privacidade;
no GitHub o trecho não é repetido, porque o relatório de lá também é público.

## Passo a passo (pela interface do GitHub)

1. Abra a pasta `data/entrada/` no GitHub e clique em **Add file → Create new file**.
2. No nome, escreva o id da conversa: o nome do contato em minúsculas, sem
   acento, com hífen (`fulano-de-tal.json`). Para acrescentar mensagens a uma
   conversa que já existe, use **o mesmo nome** que ela tem em
   `data/conversations/`.
3. Cole a conversa no formato do [`_exemplo.json`](_exemplo.json).
4. Em **Commit changes**, escolha **Create a new branch and start a pull
   request**. O GitHub roda a conferência e mostra o resultado no próprio pull
   request, antes de qualquer coisa ir para o ar.
5. Precisa mudar outro arquivo no mesmo pull request (uma fonte nova, por
   exemplo)? Depois do primeiro commit você já está no branch novo: abra o
   outro arquivo, clique no lápis e, ao salvar, escolha **Commit directly to
   the `<seu-branch>` branch**.
6. Se a conferência falhar, veja [Deu erro, e agora?](#deu-erro-e-agora).
   Quando ela passar, quem mantém o projeto converte e publica; o seu arquivo
   sai de `data/entrada/` nessa hora.

Para mandar a conversa inteira ou só as mensagens novas, tanto faz: o conversor
reconhece as que já estão no site (mesmo remetente, dia e texto; o horário
desempata), e nunca apaga nada.

## O formato

Um arquivo JSON com `metadata` (quem é o contato) e `messages` (as mensagens,
na ordem do print). O [`esquema.json`](esquema.json) descreve cada campo; editores
como o VS Code mostram a descrição enquanto você escreve. Campos fora destas
tabelas são ignorados.

### `metadata`

| Campo | O que é | Exemplo |
|---|---|---|
| `participants` | `"DV"` e o nome do contato | `["DV", "Fulano de Tal"]` |
| `contact` | Como o contato aparece no site | `"Fulano de Tal"` |
| `saved_as` | Como o contato estava salvo no celular, se o print mostra | `"Fulano Banco"` |
| `phone` | Telefone, só dígitos, com país e DDD; `null` se não aparece | `"5561999999999"` |
| `note` | Uma observação sobre a conversa inteira, para o leitor. Só vale para conversa nova; num acréscimo é ignorada | `"Trechos de 2024."` |

### Cada mensagem

| Campo | O que é | Exemplo |
|---|---|---|
| `id` | Qualquer número; o conversor numera sozinho. Os avisos usam o **seu** número, para você achar a mensagem | `1` |
| `timestamp` | Data e hora, **hora de Brasília, sem fuso**; `null` se o print não mostra a hora | `"2024-05-02T09:10:00"` |
| `date` | O dia (`"2024-05-02"`) ou, se só souber o mês, o mês (`"2024-06"`) | `"2024-05-02"` |
| `time` | A hora; `null` se não aparece | `"09:10:00"` |
| `sender` | Quem mandou: `"DV"` (o celular do Vorcaro, bolha à direita) ou o nome do contato, **escrito igual** em todas | `"Fulano de Tal"` |
| `type` | `text`, `image`, `video`, `audio`, `sticker`, `document`, `deleted`, `call`, `system`, `contact`, `link`, `location`, `image_view_once`, `audio_view_once` | `"text"` |
| `content` | O texto, como está no print | `"Bom dia"` |
| `source_ref` | **De onde veio**: uma linha do [mapa de fontes](../contribuicoes/fontes-mapa.json), **copiada e colada inteira** (depois dela pode vir a página). **Vazio se não há fonte publicada** (vira "Exclusivo do MasterWhats") | `""` |
| `quoted` | Se é resposta: o texto citado | `"Bom dia, Daniel"` |
| `quoted_sender` | Quem escreveu o texto citado | `"Fulano de Tal"` |
| `forwarded` | `true` se aparece "Encaminhada" | `true` |
| `duration` | Duração de chamada ou áudio | `"03:50"` |
| `attachment` | Nome da mídia, **com o assunto, nunca o nome que o WhatsApp deu**. É só o nome: a imagem em si não entra por aqui | `"fulano-2024-05-02.webp"` |
| `notes` | Observação para o leitor sobre a **mensagem** (o que o texto não mostra, de onde veio a data). Nunca sobre o print ou sobre como ele chegou | `"Data aproximada pela matéria."` |
| `corrige` | Só para corrigir uma mensagem que já está no site: o número dela | `28` |

Uma chamada: `"type": "call"`, `content` como aparece (`"Chamada de voz"`) e,
em `sender`, **quem ligou**. Se o print não diz quem ligou, deixe `sender`
`null`: a chamada vira um aviso no meio da conversa.

## De onde veio: a fonte de cada mensagem

| Se a mensagem veio de… | Em `source_ref`, copie e cole do mapa | O site mostra |
|---|---|---|
| Documento oficial com o PDF no repositório (`data/source/`) | a linha do documento, com a página (`"PF, petição Jaques Wagner, p. 77"`) | Verificado |
| Matéria de jornal, revista, site | a linha da matéria, inteira (`"UOL — Natália Portinari, 13/11/2026"`) | Imprensa |
| Documento oficial sem o PDF | a linha do documento | Não verificado |
| Reportagem cujo veículo você não sabe | `"Reportagem"` | Não verificado |
| **Nenhuma fonte publicada** (material que chegou até nós e ninguém publicou) | **deixe vazio: `""`** | **Exclusivo do MasterWhats** |

O mapa usa travessão (—) e acentos: copie e cole, não digite. Um print de
jornal ou de site **é** fonte publicada: escreva o veículo, não "print". Se o
texto da mensagem já saiu numa reportagem, ela não é exclusiva, mesmo que você
tenha o print: use a reportagem.

Fonte publicada que ainda não está no mapa: veja
[fonte-desconhecida](#fonte-desconhecida).

## O que nunca escrever

O repositório é **público**, e o histórico do GitHub **não se apaga**: o que é
enviado fica visível para sempre, mesmo que depois seja corrigido. Por isso,
nunca escreva, em nenhum campo:

- **quando** você recebeu o material ("colado em 01/01", "recebido ontem");
- **de quem** ou **como** recebeu ("enviado pelo usuário", "anexado", "mandado por Fulano");
- a **numeração** das capturas ("imagem 2", "2ª captura", "fulano-1 a fulano-5");
- o **nome de arquivo** que o WhatsApp dá ("WhatsApp-Image-2026-01-01-at-10.00.00"),
  que traz a data e a hora em que a imagem chegou;
- num material **exclusivo**, nada sobre o **print** em si: o nome que aparece
  no alto da tela, o que foi tarjado, recortado ou marcado. Isso diz de que
  celular ou por que mãos ele passou.

Isso pode ajudar alguém a descobrir quem mandou. O conversor apaga esses
trechos e avisa (⚠), mas, se o arquivo já foi enviado assim, eles ficam no
histórico. Por isso vale rodar `npm run conferir` antes de enviar.

## Deu erro, e agora?

Quando você envia, o GitHub roda a conferência (o job **verify**). Se falhar:

1. Abra o pull request e clique em **Details** ao lado do ✗.
2. A página do job abre com o **resumo da conferência**: cada problema, com a
   mensagem (o seu número, a data, o começo do texto), o porquê e como
   corrigir. Os mesmos avisos aparecem marcados no próprio arquivo, na aba
   **Files changed**.
3. Corrija no mesmo arquivo e envie de novo, no mesmo branch.

Os sinais:

- **✗** precisa de você; nada entra enquanto houver um.
- **⚠** já foi tratado no site, mas leia: diz o que não fazer da próxima vez
  (ou o que quem mantém o projeto vai conferir).
- **✓ Arrumado sozinho** não precisa de nada.

No fim, **✓ Pode enviar** diz quantas mensagens são novas e quantas já
estavam no site.

## Cada aviso, explicado

<a name="lugar-errado"></a>
### Arquivo no lugar errado

O arquivo foi posto em `data/conversations/`. Essa pasta é **gerada** pelo
build a partir das fontes; o que se põe ali à mão some e quebra a build. Mova o
arquivo para `data/entrada/` com o mesmo nome (no GitHub: abra o arquivo, clique
no lápis e troque `conversations/` por `entrada/` no campo do nome). Se ele
tomou o lugar de uma conversa que já estava no site, ela some ao mover; tudo
bem, quem mantém o projeto a recria (o aviso
[conversa-nao-gerada](#conversa-nao-gerada) aparece até lá).

<a name="editada-a-mao"></a>
### Conversa gerada editada à mão

Um arquivo de `data/conversations/` não é o que o build gera. Se você o mudou,
desfaça a mudança e mande o que quer acrescentar ou corrigir em
`data/entrada/<conversa>.json`. Para corrigir uma mensagem, use
[`corrige`](#parece-correcao).

<a name="conversa-nao-gerada"></a>
### Conversa que o build gera e não está aqui

Falta um arquivo de `data/conversations/`. Se você moveu um arquivo de lá para
`data/entrada/`, está certo: diga no pull request, e quem mantém o projeto
recria o que falta.

<a name="json-invalido"></a>
### Arquivo que não é JSON válido

Falta ou sobra uma vírgula, aspa ou chave. O aviso diz a linha e a coluna; um
validador como jsonlint.com mostra onde.

<a name="formato-invalido"></a>
### Arquivo fora do formato

O arquivo abre, mas não tem o formato do exemplo: precisa ser um objeto com
`metadata` e `messages`, e `messages` uma lista de mensagens, cada uma com os
campos de texto entre aspas. Compare com [`_exemplo.json`](_exemplo.json).

<a name="nome-de-arquivo"></a>
### Nome de arquivo fora do padrão

O nome do arquivo é o endereço da conversa no site. `Fulano de Tal.json` ou
`fulano_de_tal.json` criariam uma conversa nova ao lado de `fulano-de-tal`.
Use minúsculas, sem acento, com hífen; o aviso sugere o nome.

<a name="fonte-desconhecida"></a>
### Fonte que ainda não está no mapa

O `source_ref` não começa com nenhuma linha do mapa. Se for erro de digitação,
o aviso sugere a linha parecida: copie e cole. Se é uma fonte publicada nova,
são **duas coisas, no mesmo pull request**:

1. No fim da lista `fontes` de
   [`data/contribuicoes/fontes-mapa.json`](../contribuicoes/fontes-mapa.json),
   antes do `]`:

   ```json
   {"padrao": "Folha — 01/01/2026", "source_id": "folha-2026-01-01", "verification": "imprensa", "destino": "contribuicoes"}
   ```

   Para matéria de imprensa, `verification` é sempre `"imprensa"` e `destino`
   sempre `"contribuicoes"`.

2. No fim da lista `sources` de `data/sources.json`, com `id` igual ao
   `source_id` acima:

   ```json
   {"id": "folha-2026-01-01", "kind": "imprensa", "titulo": "Título da matéria", "orgao_ou_veiculo": "Folha de S.Paulo", "data": "2026-01-01", "url": "https://…", "how": "Reportagem que reproduz as mensagens."}
   ```

Depois, em cada mensagem, `source_ref` é `"Folha — 01/01/2026"`. Se não há fonte
publicada, deixe `source_ref` vazio: a mensagem vira "Exclusivo do MasterWhats".

<a name="fonte-sem-registro"></a>
### Fonte do mapa sem registro

Uma linha do mapa aponta para um `source_id` que não está em
`data/sources.json`, ou o registro não tem `kind` ou `how`. Faça o passo 2 de
[fonte-desconhecida](#fonte-desconhecida).

<a name="rastro-de-origem"></a>
### Texto que diz como o material chegou

Veja [O que nunca escrever](#o-que-nunca-escrever). O aviso diz o campo
(`source_ref`, `notes`, `metadata.note`); no seu computador, `npm run
conferir` mostra também o trecho. Apague-o antes de enviar. Se já enviou, não
mande de novo só por isso: o conversor tira o trecho do site.

<a name="arquivo-com-data"></a>
### Nome de arquivo com a data de recebimento

Escreva em `attachment` um nome com o assunto (`fulano-2024-03-28.webp`), não o
que o WhatsApp deu.

<a name="sem-remetente"></a>
### Mensagem sem remetente

Toda bolha tem um lado. Ponha em `sender` `"DV"` (à direita) ou o nome do
contato (à esquerda), igual ao resto do arquivo. Aviso do WhatsApp ("Fulano é
um contato"): `"system"`.

<a name="remetente-desconhecido"></a>
### Remetente que não é da conversa

`sender` precisa ser `"DV"`, `"system"` ou o contato, **escrito igual** ao
`contact` (e ao que o site já mostra). "Fabio Faria" sem acento seria outra
pessoa, e a mensagem entraria duplicada. Num grupo, os outros vão em
`metadata.members`.

<a name="citacao-sem-autor"></a>
### Resposta sem o autor da mensagem citada

A mensagem responde a um texto que não está na conversa. No print, o nome de
quem escreveu aparece em cima do texto citado: ponha em `quoted_sender`. Se a
fonte é um documento (laudo, petição), veja a página e a figura indicadas.

<a name="parece-correcao"></a>
### Parece uma mensagem que já está no site

Mesmo remetente, mesmo horário, texto quase igual. Se você está **corrigindo**
essa mensagem, acrescente `"corrige": <número>` (o número que o aviso dá). Se é
**outra** mensagem, confira o horário no print.

<a name="correcao"></a>
### Correção de uma mensagem que já está no site

O arquivo traz `corrige`. A correção **não entra sozinha**: quem mantém o
projeto confere e aplica à mão. Diga no pull request o que muda e por quê.

<a name="corrige-inexistente"></a>
### Correção de uma mensagem que não existe

O número em `corrige` não é de nenhuma mensagem da conversa. No site, clique na
mensagem e copie o número do link (`…/msg/<número>`).

<a name="completa-existente"></a>
### Dado novo numa mensagem que já está no site

O seu arquivo traz algo sobre uma mensagem publicada (o horário, "Encaminhada")
que o site não mostra. Nada a fazer no arquivo: uma mensagem publicada não muda
sem alguém conferir. Se puder, diga no pull request de onde veio o dado.

<a name="tipo-desconhecido"></a>
### Tipo de mensagem que não existe

Use um dos tipos da tabela do [formato](#cada-mensagem).

<a name="data-invalida"></a>
### Data que não é data

Escreva `AAAA-MM-DD` (`"2024-03-28"`), ou `AAAA-MM` se só souber o mês. Se a
data não bate com o dia do `timestamp`, o aviso diz qual dos dois corrigir.

<a name="conversa-em-dois-lugares"></a>
### Conversa nova com fontes de dois lugares

Uma conversa nova de um documento com pasta própria (como o Inq 5.026) nasce
nessa pasta. Mande primeiro só as mensagens do documento; depois de entrarem,
mande as outras num segundo arquivo.

<a name="erro-no-build"></a>
### O build parou

Um problema nos arquivos do projeto que a conferência não sabe explicar. Abra
uma issue com o texto do aviso, ou avise quem mantém o projeto.

### Arrumados sozinhos

Estes não precisam de nada; aparecem só para você saber.

<a name="fuso"></a>
- **Horário com fuso** (`-03:00`): o site usa a hora de Brasília sem fuso; o conversor tira.

<a name="data-parcial"></a>
- **Data só com o mês**: o dia some, para não aparecer um dia que ninguém sabe.

<a name="chamada-sem-lado"></a>
- **Chamada sem lado**: sem saber quem ligou, vira aviso no meio da conversa.

<a name="visualizacao-unica"></a>
- **Áudio de visualização única**: entra como áudio, com essa nota.

## Para quem mantém o projeto

Depois que a conferência passa, `python3 scripts/importar_entrada.py
data/entrada/<conversa>.json --write` grava as mensagens (em
`data/contribuicoes/` ou na pasta do documento), e `python3
scripts/build_ipj_data.py` regenera `data/conversations/`. O arquivo de entrada
sai do repositório no mesmo commit. Avisos ⚠ de correção e de dado novo pedem
uma decisão sua: aplique à mão, se for o caso, na linha da mensagem.
