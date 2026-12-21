![MasterWhats — Conversas Vazadas de Daniel Vorcaro](public/assets/og-image.jpg)

# MasterWhats

> Visualizador interativo das 93.990 mensagens de WhatsApp extraídas dos celulares apreendidos de Daniel Vorcaro (Banco Master), em 85 conversas — de Martha Graeff a Alexandre de Moraes.

**[Acesse ao vivo: www.masterwhats.com.br](https://www.masterwhats.com.br/)**

---

Feito por **[Rafael Bressan](https://linkedin.com/in/rafaelbressan)** com **[Claude Code](https://claude.ai/code)**.


## Sobre o Projeto

As mensagens vêm dos celulares apreendidos de Daniel Vorcaro — ex-dono do Banco Master, preso pela Polícia Federal em novembro de 2025 — e chegaram ao público aos poucos, por caminhos diferentes:

- **Março de 2026 — as conversas com Martha Graeff.** 65.772 mensagens trocadas com a então noiva vazaram para a imprensa e revelaram conexões com autoridades dos Três Poderes, apelidos que viralizaram nas redes e detalhes do maior escândalo bancário da história do Brasil.
- **Setembro de 2026 — o relatório da PF sobre Alexandre de Moraes.** Caiu o sigilo da IPJ-A nº 3298613/2026, em que a Polícia Federal reconstrói, a partir do iPhone de Vorcaro, seus contatos com o ministro do STF e outras 22 pessoas. Não é um export de WhatsApp: as mensagens estavam em imagens dentro do laudo e foram transcritas uma a uma — veja [`data/ipj-3298613/README.md`](data/ipj-3298613/README.md).
- **Depois — imprensa, outros inquéritos, fontes anônimas e vazamentos exclusivos.** Mais 27.603 mensagens: trechos publicados pela imprensa (O Globo, piauí, Veja, UOL, Poder360, Metrópoles e outros), duas representações da PF ao STF (Inq 5.026 e Pet 15.497), quatro grupos de WhatsApp e as conversas inteiras com Ana Matos, Flávio Carneiro, Fred Kachar e Lilian Tahan, de fonte anônima. O que não tem fonte verificável leva o selo "Não verificado"; cada mensagem mostra o selo da sua fonte.
- **Vazamentos exclusivos.** O MasterWhats também publica material que chegou até nós e que nenhum veículo publicou antes. Cada mensagem assim é marcada como **"Exclusivo do MasterWhats"**, e a origem não é divulgada. Para mandar uma conversa, veja [`data/entrada/LEIA-ME.md`](data/entrada/LEIA-ME.md).

O MasterWhats transforma essas conversas em uma experiência de leitura no estilo WhatsApp Web: navegável, pesquisável e compartilhável. Cada contato tem um perfil que explica quem é a pessoa, o que o material revela e de onde vem a informação. Um novo vazamento entra como mais uma conversa.

### Origem do nome

O nome do repositório — **masterzap** — é uma referência ao projeto original [MasterZap](https://www.reddit.com/r/brasil/s/xQeqrG27p8), criado por **Lucas Matheus** no Replit com Grok. O MasterWhats foi construído a partir dessa inspiração, reimaginando a experiência com uma nova arquitetura e funcionalidades adicionais.

## Funcionalidades

- **Busca inteligente** — pesquisa com suporte a acentos e resultados em tempo real
- **Navegação por calendário** — salte para qualquer data entre fevereiro de 2024 e agosto de 2025
- **Compartilhamento via link direto** — clique com o botão direito em qualquer mensagem, copie o link e compartilhe. Quem clicar é levado direto para a mensagem exata na conversa — ideal para citar trechos específicos
- **Perfis investigativos** — biografia de Vorcaro e Martha com contexto e links para as reportagens
- **Menu de contexto** — copie texto, responda ou compartilhe qualquer mensagem
- **Links internos** — clique nos trechos citados pela imprensa e vá direto para a mensagem original
- **Totalmente responsivo** — experiência completa no celular e no desktop, um diferencial em relação ao [MasterZap](https://www.reddit.com/r/brasil/s/xQeqrG27p8) original

## Tecnologia

| Stack | Detalhe |
|-------|---------|
| **Frontend** | Vanilla JS — zero frameworks |
| **Build** | Vite |
| **Dados** | 93.990 mensagens em 85 conversas, divididas em arquivos JSON por data |
| **Carregamento** | Lazy loading com cache LRU por dia |
| **Deploy** | Vercel com headers de segurança (HSTS, CSP, X-Frame-Options) |
| **SEO** | Open Graph, Twitter Cards, JSON-LD, sitemap |

## Como Rodar Localmente

```bash
git clone https://github.com/rafaelbressan/masterzap.git
cd masterzap
npm install
npm run split-data    # Gera os arquivos JSON por data em public/data/
npm run export        # Gera o export limpo (Markdown, JSON, zip) em public/export/
npm run prerender     # Depois do vite build: páginas /chat/<id>, llms-full.txt e sitemap em dist/
npm run dev           # Inicia o servidor de desenvolvimento
```

### Outros comandos

```bash
npm run build         # Build de produção
npm run preview       # Preview do build
npm run test          # Testes unitários (Vitest)
npm run test:e2e      # Testes E2E (Playwright)
```
## 🐳 Usando com Docker

Se preferir executar o projeto isoladamente utilizando o Docker, você pode compilar e rodar a aplicação através de um container Nginx.

### Pré-requisitos
- Docker instalado em sua máquina.

### Passos para execução:

1. **Construir a imagem Docker:**
   No diretório raiz do projeto, execute o comando abaixo (o Dockerfile já inclui o suporte ao Python necessário para processar os scripts de dados):
   ```bash
   docker build -t masterzap-app .

## Estrutura do Projeto

```
src/                  # Código-fonte (styles, lib, components)
public/data/          # Dados por data (gitignored, gerado por split-data)
public/export/        # Export limpo por conversa e completo (gitignored, gerado por export)
public/assets/        # Assets estáticos (favicon, background, SVGs)
data/                 # Dados originais (messages.json, index.json)
scripts/              # Scripts de build (split_data.py)
tests/unit/           # Testes unitários (Vitest)
tests/e2e/            # Testes E2E (Playwright)
```

## Exportar os dados

Tudo que o site mostra sai limpo, sem precisar do site:

- **Por conversa** — no menu `⋮` de cada chat, "Exportar (.md)" ou "Exportar (.json)".
- **Tudo** — no menu `⋮` da lista de conversas, "Exportar tudo (.zip)": os 85 pares `.md`/`.json` mais um `README.md`.
- **Por URL** — `/export/masterwhats-<conversa>.md`, `/export/masterwhats-<conversa>.json`, `/export/masterwhats.md`, `/export/masterwhats.json`, `/export/masterwhats-export.zip`.

O `.md` se explica sozinho: proveniência (fonte, documento e seu sha256, período, fuso), quem é o contato com fontes, e as mensagens dia a dia — as do relatório da PF citam `laudo p. N, fig. M`. O `.json` traz os mesmos metadados e perfil, mais todas as mensagens com os campos originais e `timestamp` com fuso (`-03:00`). Gerado no build por `scripts/export.mjs`, que importa os perfis do próprio app para não descolar.

## Limitações Conhecidas

- **Apenas mensagens de texto** — imagens, áudios, vídeos, stickers e documentos não foram incluídos nos vazamentos. As mensagens de mídia aparecem com placeholder indicando o tipo de conteúdo.
- **Conversas do relatório da PF são trechos** — exceto a de Alexandre de Moraes, as outras 22 aparecem no laudo apenas nos pontos que a PF citou; a conversa completa não consta do documento.

Se novas mídias ou conversas se tornarem públicas, o projeto está preparado para incorporá-las.

## Contribua

Pull requests são bem-vindos! Algumas formas de contribuir:

- **Correções e melhorias** — bugs, acessibilidade, performance
- **Novas conversas vazadas** — se outros diálogos se tornarem públicos, o sistema de dados suporta expansão
- **Mídias** — se imagens, áudios ou documentos forem disponibilizados, há espaço para integrá-los
- **Funcionalidades de compartilhamento** — novas formas de citar e compartilhar trechos
- **Insights e análises** — visualizações, estatísticas, destaques automáticos

O projeto usa **Vitest** para testes unitários e **Playwright** para testes E2E.

### Antes de subir

A Vercel publica o site a cada push no `main`, então tudo passa pelo `npm run verify`. Ele roda três etapas, nesta ordem, e para na primeira que falhar:

| Etapa | Comando | O que pega |
|---|---|---|
| 1. Build | `npm run build` | Gera os dados (`split_data.py`, canal, export), compila o site (Vite) e pré-renderiza as páginas `/chat/<id>`. Falha se uma mensagem não cumpre o esquema de fonte e selo (ex.: `verificado` sem o PDF no repo), se um destaque cita um trecho que não existe mais na conversa, ou se um áudio aponta para um arquivo que não está em `public/audio/`. |
| 2. Testes unitários | `npm run test` | Python (`tests/python/`: esquema das mensagens, importação dos documentos) e Vitest (`tests/unit/`: busca, dados, perfis, export, pré-render, roteamento e o resto da lógica, em jsdom). |
| 3. E2E | `npm run test:e2e` | Playwright (`tests/e2e/`) num Chromium de verdade, em desktop e celular: lista de conversas, rolagem, busca, áudios, canal de voos, menus, tema, e as páginas pré-renderizadas. Pega o que o jsdom não vê. |

Leva uns 8 minutos numa máquina boa e uns 15 no GitHub. Ele roda em dois lugares:

- **Na sua máquina:** o `npm install` liga o hook `pre-push` (`.githooks/pre-push`), que roda o `verify` antes de cada push e cancela o push se algo falhar. Na primeira vez, instale o navegador dos testes: `npx playwright install chromium`. Em emergência, `git push --no-verify` pula o hook.
- **No GitHub:** o workflow `verify` (`.github/workflows/verify.yml`) roda a mesma coisa em todo push no `main` e em todo PR. Se falhar, o relatório do Playwright fica nos artefatos da execução. A Vercel espera esse check (Deployment Checks) antes de pôr um push do `main` no ar: se ele falhar, o site continua na versão anterior.

## Roadmap

A arquitetura já está ~80% preparada para escalar. O `DataStore` é agnóstico por conversa, o router suporta `#/chat/{conversationId}` para qualquer diálogo, e o sidebar renderiza uma lista dinâmica.

| Prioridade | Item | Status |
|------------|------|--------|
| Alta | Suporte a múltiplas conversas vazadas | Feito — 85 conversas de várias fontes |
| Alta | Cache de índice de busca por conversa | Feito — cache por conversa |
| Média | Busca cruzada entre conversas | Não iniciado |
| Média | Suporte a mídias (imagens, áudio, vídeo) | Aguardando disponibilidade do conteúdo |
| Média | Compartilhamento de intervalos de mensagens | Não iniciado |
| Baixa | Otimização para 100+ conversas (paginação, cache namespacing) | Não iniciado |

## Aviso Legal

As informações compiladas neste projeto são de domínio público, extraídas de reportagens jornalísticas e fontes abertas. Este projeto não tem vinculação com nenhuma das partes envolvidas.

---

## English Summary

**MasterWhats** is an interactive viewer for 93,990 WhatsApp messages recovered from the seized phones of Daniel Vorcaro (former owner of Banco Master, arrested by Brazil's Federal Police), across 85 conversations: the leaked exchanges with Martha Graeff, the Federal Police report on his contacts with Supreme Court Justice Alexandre de Moraes (unsealed in September 2026), and 27,440 more messages from press reports, other Federal Police filings, four WhatsApp groups and full conversations from an anonymous source. Every message carries a seal saying where it comes from: verified, press, unverified or reconstructed. Built with vanilla JS and Vite, it features smart search with accent support, calendar navigation, direct message link sharing, investigative profiles, and a fully responsive WhatsApp Web-like interface optimized for mobile.

The repo name "masterzap" references the original [MasterZap](https://www.reddit.com/r/brasil/s/xQeqrG27p8) project by Lucas Matheus (built on Replit with Grok), which inspired this reimagined version.

**Contributions welcome** — new leaked conversations, media support, sharing improvements, and bug fixes. See the Roadmap section above. Only text messages are currently available; images, audio, and video were not part of the leaks.

**[Live: www.masterwhats.com.br](https://www.masterwhats.com.br/)** | **Author: [Rafael Bressan](https://linkedin.com/in/rafaelbressan)**
