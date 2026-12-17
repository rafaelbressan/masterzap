#!/usr/bin/env python3
"""Turn a conversation dropped in data/entrada/ into our own lines.

A contributor writes a conversation in the format they already use (the one
data/entrada/_exemplo.json shows): one JSON with metadata and messages, each
message saying where it came from in ``source_ref``. This script reads it and
writes what the build reads:

* a new conversation → its header in data/contribuicoes/conversas.json and
  its lines in data/contribuicoes/mensagens.jsonl (or, when every message is
  from a police document that has its own folder, in data/<document>/);
* messages for a conversation that already exists → lines with ``after`` (the
  message they follow), numbered after the conversation's highest id.

What is mechanical it fixes and says so ("arrumado"): offsets, a call with no
side, field names, traces of where the material came from. What only someone
who saw the print can answer is an error ("erro"), explained in Portuguese
with how to fix it and a link to data/entrada/LEIA-ME.md.

The contributor's ids are ignored: a message that is already here is found by
what it says, and keeps its id (an id is an address, data/README.md). Nothing
is ever deleted: a file may bring the whole conversation or only what is new.

    python3 scripts/importar_entrada.py data/entrada/<conversa>.json        # só confere
    python3 scripts/importar_entrada.py data/entrada/<conversa>.json --write

The file is only parsed, never run.
"""

import difflib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from message_schema import TYPES, date_precision, to_local  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GUIDE = "data/entrada/LEIA-ME.md"
MAP_PATH = ROOT / "data" / "contribuicoes" / "fontes-mapa.json"
EXCLUSIVE = ("masterwhats-exclusivo", "exclusivo")

# ── what each problem means, for the person who has to fix it ────────────────
#
# One entry per code. ``problema`` and ``como_corrigir`` may use {fields} from
# the item's ``dados``. Every code has a section of the same name in the guide.

CATALOG = {
    "fuso": dict(
        titulo="Horário com fuso",
        gravidade="arrumado",
        problema="O horário veio com fuso ({valor}).",
        por_que="Todo horário do site é a hora de Brasília, escrita sem fuso.",
        como_corrigir="Nada: o conversor tirou o fuso. Da próxima vez, pode escrever só \"2024-02-09T12:43:14\".",
        exemplo='"timestamp": "2024-02-09T12:43:14"'),
    "data-parcial": dict(
        titulo="Data só com o mês",
        gravidade="arrumado",
        problema="A data só tem o mês ({valor}), mas o horário dizia um dia e uma hora.",
        por_que="Um dia que ninguém sabe não pode aparecer como se fosse certo.",
        como_corrigir="Nada: ficou só o mês. Quando não souber o dia, escreva \"date\": \"2023-11\" e \"timestamp\": null.",
        exemplo='"date": "2023-11", "timestamp": null'),
    "chamada-sem-lado": dict(
        titulo="Chamada sem lado",
        gravidade="arrumado",
        problema="Uma chamada sem remetente.",
        por_que="Sem saber quem ligou, a chamada não pode ficar de um lado da conversa.",
        como_corrigir="Nada: ela virou um aviso no meio da conversa, como o WhatsApp faz. Se o print mostra quem ligou, ponha em \"sender\".",
        exemplo='"sender": "Fábio Faria"'),
    "visualizacao-unica": dict(
        titulo="Áudio de visualização única",
        gravidade="arrumado",
        problema="Áudio de visualização única.",
        por_que="O site ainda não desenha esse tipo à parte.",
        como_corrigir="Nada: entrou como áudio, com a nota \"Áudio de visualização única\".",
        exemplo='"type": "audio_view_once"'),
    "rastro-de-origem": dict(
        titulo="Texto que diz como o material chegou",
        gravidade="aviso",
        problema="Em \"{valor}\", um trecho diz como ou quando o material chegou, ou descreve o print de um material exclusivo.",
        por_que=("O repositório é público e o histórico do GitHub não se apaga. Data em que um print chegou, "
                 "de quem, numeração de capturas, o nome no alto do print ou o que foi tarjado podem ajudar "
                 "a descobrir quem mandou."),
        como_corrigir=("Apague o trecho antes de enviar (no seu computador, a conferência mostra qual é; no GitHub "
                       "ele não é repetido, porque o relatório também é público). Se o arquivo já foi enviado, "
                       "não precisa mandar de novo: o conversor tira o trecho do site. Sem fonte publicada, "
                       "deixe \"source_ref\" vazio."),
        exemplo='"source_ref": ""'),
    "sem-remetente": dict(
        titulo="Mensagem sem remetente",
        gravidade="erro",
        problema="A mensagem não diz quem mandou (\"sender\" vazio).",
        por_que="Toda bolha do WhatsApp tem um lado: à direita a do dono do celular (\"DV\"), à esquerda a do contato.",
        como_corrigir="Olhe o print e ponha em \"sender\" \"DV\" ou o nome do contato, como está no resto do arquivo. Se for um aviso do WhatsApp, use \"system\".",
        exemplo='"sender": "DV"'),
    "citacao-sem-autor": dict(
        titulo="Resposta sem o autor da mensagem citada",
        gravidade="erro",
        problema="Esta mensagem responde a \"{valor}\", que não está na conversa, e não diz quem escreveu o texto citado.",
        por_que="A bolha de resposta mostra o nome de quem escreveu a mensagem citada, como no WhatsApp.",
        como_corrigir="No print, o nome aparece em cima do texto citado: ponha-o em \"quoted_sender\".",
        exemplo='"quoted": "Melhor encarar", "quoted_sender": "Fábio Faria"'),
    "parece-correcao": dict(
        titulo="Parece uma mensagem que já está no site",
        gravidade="erro",
        problema="Parece a mensagem {valor} que já está no site, com o texto um pouco diferente.",
        por_que="Se for a mesma, entrar de novo criaria uma duplicata; se for outra, precisa entrar como nova.",
        como_corrigir=("Se é a mesma mensagem e você está corrigindo o texto, acrescente \"corrige\": {valor}. "
                       "Se é outra mensagem, confira o horário no print e corrija-o."),
        exemplo='"corrige": {valor}'),
    "fonte-desconhecida": dict(
        titulo="Fonte que ainda não está no mapa",
        gravidade="erro",
        problema="A fonte \"{valor}\" ainda não está no mapa de fontes.",
        por_que="Toda mensagem mostra de onde veio; uma fonte nova precisa de nome, veículo e selo antes de entrar.",
        como_corrigir=("Se a fonte é uma matéria ou documento publicado, acrescente uma linha em "
                       "data/contribuicoes/fontes-mapa.json (veja a seção do guia). Se não há fonte publicada, deixe \"source_ref\" vazio: vira exclusivo."),
        exemplo='{"padrao": "Folha — 01/01/2026", "source_id": "folha-2026-01-01", "verification": "imprensa", "destino": "contribuicoes"}'),
    "arquivo-com-data": dict(
        titulo="Nome de arquivo com a data de recebimento",
        gravidade="erro",
        problema="O nome do arquivo \"{valor}\" traz a data e a hora em que a imagem foi recebida.",
        por_que="O nome é publicado e pode ajudar a descobrir quem mandou a imagem.",
        como_corrigir="Renomeie o arquivo com o assunto (ex.: \"fabio-faria-2024-03-28.webp\") e ponha esse nome em \"attachment\".",
        exemplo='"attachment": "fabio-faria-2024-03-28.webp"'),
    "tipo-desconhecido": dict(
        titulo="Tipo de mensagem que não existe",
        gravidade="erro",
        problema="O tipo \"{valor}\" não existe no site.",
        por_que="O site só sabe desenhar os tipos da lista.",
        como_corrigir="Use um destes: " + ", ".join(TYPES) + ".",
        exemplo='"type": "text"'),
    "data-invalida": dict(
        titulo="Data que não é data",
        gravidade="erro",
        problema="A data \"{valor}\" não é uma data.",
        por_que="A mensagem precisa cair num dia (ou ao menos num mês) da conversa.",
        como_corrigir="Escreva AAAA-MM-DD (\"2024-03-28\"), ou AAAA-MM se só souber o mês.",
        exemplo='"date": "2024-03-28"'),
    "conversa-em-dois-lugares": dict(
        titulo="Conversa nova com fontes de dois lugares",
        gravidade="erro",
        problema="Esta conversa nova tem mensagens de um documento com pasta própria ({valor}) e de outras fontes.",
        por_que="Uma conversa nova nasce num lugar só; o resto entra depois como acréscimo.",
        como_corrigir="Mande primeiro só as mensagens do documento; depois de entrarem, mande as outras num segundo arquivo.",
        exemplo=""),
    "remetente-desconhecido": dict(
        titulo="Remetente que não é da conversa",
        gravidade="erro",
        problema="O remetente \"{valor}\" não é \"DV\", nem \"system\", nem o contato da conversa.",
        por_que="Um nome escrito de outro jeito vira outra pessoa: a bolha aparece como de um estranho, e uma mensagem que já está no site entraria de novo.",
        como_corrigir="Escreva o nome exatamente como em \"contact\" (ou como o site já mostra a conversa). Se for mesmo outra pessoa, num grupo, ponha-a em \"members\".",
        exemplo='"sender": "Fábio Faria"'),
    "completa-existente": dict(
        titulo="Dado novo numa mensagem que já está no site",
        gravidade="aviso",
        problema="A mensagem {valor} já está no site, e o seu arquivo traz algo que o site não mostra.",
        por_que="Uma mensagem publicada não muda sem alguém conferir: o dado novo pode vir de outra fonte que a da mensagem.",
        como_corrigir="Nada a fazer no arquivo. Quem mantém o projeto confere e decide se acrescenta. Se puder, diga no pull request de onde veio o dado.",
        exemplo=""),
    "correcao": dict(
        titulo="Correção de uma mensagem que já está no site",
        gravidade="aviso",
        problema="O arquivo corrige a mensagem {valor}.",
        por_que="Corrigir uma mensagem publicada muda o que já foi citado; alguém confere no print antes.",
        como_corrigir="Nada a fazer no arquivo. A correção não entra sozinha: quem mantém o projeto a aplica à mão. Diga no pull request o que muda e por quê.",
        exemplo='"corrige": {valor}'),
    "corrige-inexistente": dict(
        titulo="Correção de uma mensagem que não existe",
        gravidade="erro",
        problema="\"corrige\" aponta para a mensagem {valor}, que não existe nesta conversa.",
        por_que="A correção precisa saber qual mensagem do site ela corrige.",
        como_corrigir="Abra a conversa no site, clique na mensagem e copie o número do link (…/msg/<número>). Se é uma mensagem nova, tire \"corrige\".",
        exemplo='"corrige": 183'),
    "formato-invalido": dict(
        titulo="Arquivo fora do formato",
        gravidade="erro",
        problema="O arquivo está fora do formato: {valor}.",
        por_que="O conversor só entende o formato do exemplo.",
        como_corrigir="Compare com data/entrada/_exemplo.json: um objeto com \"metadata\" e \"messages\", e cada mensagem um objeto cujos campos de texto estão entre aspas.",
        exemplo='{"metadata": {…}, "messages": [{…}, {…}]}'),
    "nome-de-arquivo": dict(
        titulo="Nome de arquivo fora do padrão",
        gravidade="erro",
        problema="O nome \"{valor}\" não é um id de conversa.",
        por_que="O nome do arquivo é o endereço da conversa no site (/#/chat/<nome>). Um nome diferente cria outra conversa ao lado da que já existe.",
        como_corrigir="Renomeie: minúsculas, sem acento, palavras separadas por hífen.",
        exemplo="data/entrada/fabio-faria.json"),
    "lugar-errado": dict(
        titulo="Arquivo no lugar errado",
        gravidade="erro",
        problema="Este arquivo está em data/conversations/, mas o que tem ali é gerado pelo build.",
        por_que="O build reescreve data/conversations/ a partir das fontes: o que for posto ali à mão some na próxima vez, e o arquivo não está no formato do site.",
        como_corrigir=("Mova o arquivo para {valor}. No GitHub: abra o arquivo, clique no lápis e mude o caminho no campo "
                       "do nome (apague \"conversations/\" e escreva \"entrada/\"). Se ele tomou o lugar de uma conversa "
                       "que já estava no site, ela some ao mover; tudo bem: quem mantém o projeto a recria."),
        exemplo="data/entrada/<conversa>.json"),
    "editada-a-mao": dict(
        titulo="Conversa gerada editada à mão",
        gravidade="erro",
        problema="O arquivo {valor} não é o que o build gera.",
        por_que="O build reescreve esse arquivo a partir das fontes: uma mudança à mão some, e os ids (os endereços dos links) podem mudar.",
        como_corrigir=("Se você mudou o arquivo, desfaça a mudança e mande o que quer acrescentar num arquivo em "
                       "data/entrada/ com o nome da conversa. Se você mantém o projeto e acabou de rodar o conversor, "
                       "rode python3 scripts/build_ipj_data.py."),
        exemplo="data/entrada/<conversa>.json"),
    "conversa-nao-gerada": dict(
        titulo="Conversa que o build gera e não está aqui",
        gravidade="erro",
        problema="Falta o arquivo {valor}, que o build gera.",
        por_que="O site só mostra as conversas que estão em data/conversations/.",
        como_corrigir=("Se você moveu um arquivo daqui para data/entrada/, está certo: diga no pull request, e quem mantém "
                       "o projeto recria este. Quem mantém: python3 scripts/build_ipj_data.py."),
        exemplo=""),
    "fonte-sem-registro": dict(
        titulo="Fonte do mapa sem registro",
        gravidade="erro",
        problema="O mapa de fontes aponta para \"{valor}\", que não está em data/sources.json (ou falta \"kind\" ou \"how\").",
        por_que="O site mostra em cada mensagem o nome, o veículo e a data da fonte; eles vêm de data/sources.json.",
        como_corrigir=("Acrescente no fim da lista \"sources\" de data/sources.json um registro com \"id\" igual ao "
                       "\"source_id\" do mapa, como no exemplo."),
        exemplo=('{"id": "folha-2026-01-01", "kind": "imprensa", "titulo": "Título da matéria", '
                 '"orgao_ou_veiculo": "Folha de S.Paulo", "data": "2026-01-01", "url": "https://…", '
                 '"how": "Reportagem que reproduz as mensagens."}')),
    "json-invalido": dict(
        titulo="Arquivo que não é JSON válido",
        gravidade="erro",
        problema="O arquivo não abre como JSON: {valor}.",
        por_que="O conversor só lê JSON.",
        como_corrigir="Confira vírgulas, aspas e chaves perto do ponto indicado (um validador como jsonlint.com mostra onde).",
        exemplo=""),
    "erro-no-build": dict(
        titulo="O build parou",
        gravidade="erro",
        problema="{valor}",
        por_que="Uma das fontes de data/ tem um problema que o build não consegue resolver sozinho.",
        como_corrigir="Esse erro é dos arquivos do projeto, não do seu: avise quem mantém o projeto (abra uma issue no GitHub) com o texto acima.",
        exemplo=""),
}


@dataclass
class Item:
    codigo: str
    gravidade: str
    problema: str
    por_que: str
    como_corrigir: str
    exemplo: str
    guia: str
    msg_id: object = None
    data_hora: str = None
    trecho: str = None
    sugestao: str = None
    privado: str = None      # shown on the contributor's own screen, never on GitHub


@dataclass
class Report:
    itens: list = field(default_factory=list)
    mantidas: dict = field(default_factory=dict)     # file id → our id
    correcoes: list = field(default_factory=list)    # {id, campos} to apply by hand
    conversa: dict = None                             # header of a new conversation
    novas: int = 0                                    # messages that would come in

    @property
    def erros(self):
        return [i for i in self.itens if i.gravidade == "erro"]

    def add(self, codigo, msg=None, valor="", privado=None):
        spec = CATALOG[codigo]
        fill = lambda s: s.replace("{valor}", str(valor))
        self.itens.append(Item(
            codigo=codigo, gravidade=spec["gravidade"], problema=fill(spec["problema"]),
            por_que=spec["por_que"], como_corrigir=fill(spec["como_corrigir"]),
            exemplo=fill(spec["exemplo"]), guia=f"{GUIDE}#{codigo}",
            msg_id=msg.get("id") if msg else None,
            data_hora=" ".join(x for x in ((msg or {}).get("date"), (msg or {}).get("time")) if x) or None,
            trecho=_snippet((msg or {}).get("content")), privado=privado))


def _snippet(text):
    text = re.sub(r"\s+", " ", text if isinstance(text, str) else "").strip()
    return (text[:50] + "…") if len(text) > 50 else (text or None)


# ── traces of where the material came from ──────────────────────────────────

# How and when the material arrived: "fornecido pelo usuário em 01/01/2026",
# "colado em 01/01", "imagem 2", "fulano-1 a fulano-5", a received-file name.
# Words that only describe the message ("chamada recebida por DV", "enviada
# por Faria", "horário não informado") are not traces.
TRACE = re.compile(
    r"usu[aá]rio|\b(fornecid|colad|anexad)[oa]s?\b|\bimage(m|ns) \d|captura \d|"
    r"\b\d+ª captura\b|\b[a-z]+-\d+ a [a-z]+-\d+\b|WhatsApp[- _]Image|na ordem fornecida",
    re.IGNORECASE)
# A file name the phone gives a received image: the date and time it arrived.
WHATSAPP_FILE = re.compile(r"whatsapp[- _](image|video|audio|ptt)[- _]\d{4}-\d{2}-\d{2}", re.IGNORECASE)
# A reference that says the material was handed over, not published.
HANDED_OVER = re.compile(r"usu[aá]rio|\b(fornecid|colad|anexad)[oa]s?\b|fonte original não identificada",
                         re.IGNORECASE)
# The clause that carries the trace, when the rest of the sentence says something.
SCRUB = [
    (r",?\s*(?:conforme |e )?(?:informad|confirmad|indicad)[oa]s? pel[oa] usu[aá]ri[oa]\b", ""),
    (r"\s*\((?:reportagem |texto |mensagem |print )?(?:colad|fornecid|anexad|recebid)[oa]s? "
     r"(?:pel[oa] usu[aá]ri[oa] )?em [^)]*\)", ""),
    (r",\s*\d+ª captura", ""),
    (r",?\s*na ordem fornecida", ""),
]
# Exclusive material: nothing about the print itself (its header, what was
# marked or blacked out) may say whose phone or hands it went through. The
# clause goes; what the sentence says about the message stays.
PRINT_SCRUB = [
    (r"Captura de tela do WhatsApp(?: Chat)?(?: - [^(.;]*)?\s*\([^)]*\)\s*(?:[;,]\s*|\.\s*|$)", ""),
    (r"\s*\(as demais mensagens do dia, de capturas,[^)]*\)", ""),
    (r"Grafia (?:original )?(?:conforme a|da) captura", "Grafia original"),
    (r";?\s*conteúdo não visível na captura", "; conteúdo não transcrito"),
    (r"Horário não visível na captura(?: \(cortado\))?", "Horário desconhecido"),
    (r"Texto parcialmente truncado na captura; transcrito conforme visível", "Transcrito em parte"),
    (r"ordem conforme a captura", "ordem do original"),
]
# What is left about the print after that drops its sentence.
PRINT_FORM = re.compile(r"captura|rótulo|redat|tarjad|recortad|cortad", re.IGNORECASE)
# A sentence ends at . or ? before a capital letter or a quote, never inside
# "! ! !" or an abbreviation.
SENTENCE_END = re.compile(r"(?<=[.?])\s+(?=[A-ZÀ-Ý'\"(])")


def _clean_text(text, report, msg=None, exclusive=False, field="notes"):
    """The note without what says how the material arrived (and, for an
    exclusive message, without what describes the print)."""
    if not text:
        return None
    text = re.sub(r"\s+", " ", text).strip()
    for pattern, repl in SCRUB + (PRINT_SCRUB if exclusive else []):
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
    kept = []
    for sentence in SENTENCE_END.split(text):
        sentence = sentence.strip()
        sentence = sentence[:1].upper() + sentence[1:]
        if TRACE.search(sentence) or (exclusive and PRINT_FORM.search(sentence)):
            report.add("rastro-de-origem", msg, field, privado=sentence)
        elif sentence and sentence not in kept:
            kept.append(sentence)
    return " ".join(kept) or None


# ── matching ────────────────────────────────────────────────────────────────

def _norm(text):
    text = unicodedata.normalize("NFC", text or "")
    return re.sub(r"\s+", " ", text).strip()


def _side(msg):
    """The sender as the site has it: a call with no side is a notice."""
    if msg.get("sender") is None and msg.get("type") == "call":
        return "system"
    return msg.get("sender")


def _site_content(msg):
    """The text as the site keeps it: a contact card says it is one."""
    content = msg.get("content") or ""
    if msg.get("type") == "contact" and not content.startswith("[cartão de contato]"):
        return f"[cartão de contato] {content}"
    return content


def _bare(text):
    """Without spacing, accents or case: a report prints "Jordao"."""
    return "".join(c for c in unicodedata.normalize("NFD", _norm(text)) if not unicodedata.combining(c)).lower()


def _key(sender, date, content):
    """What makes two transcriptions the same message: sender, day and text."""
    return (_bare(sender), date, _bare(content))


def _time_of(msg):
    """HH:MM:SS from "time", or from the timestamp when only it is given."""
    if msg.get("time"):
        return msg["time"]
    raw = msg.get("timestamp")
    if raw and len(raw) >= 19 and raw[10] in "T ":
        return raw[11:19]
    return None


# ── sources ─────────────────────────────────────────────────────────────────

def _source(ref, source_map):
    """(entry, page) for a source_ref, or (None, None) if nothing maps it."""
    ref = (ref or "").strip()
    for entry in source_map:
        if entry["padrao"] and ref.lower().startswith(entry["padrao"].lower()):
            page = None
            if entry.get("pagina"):
                found = re.search(entry["pagina"], ref)
                page = int(found.group(1)) if found else None
            return entry, page
    # Nothing published: empty, or a note that it was handed over. A print of
    # a newspaper is a source: it needs its line in the map.
    if not ref or HANDED_OVER.search(ref):
        return next(e for e in source_map if e["padrao"] == ""), None
    return None, None


# ── the conversion ──────────────────────────────────────────────────────────

def convert(conv, conv_id, existing, source_map, next_id):
    """Lines by destination ("contribuicoes", "inq-5026", …) and the report.

    ``existing``: the conversation as the build has it (its messages), or
    None when it is new. ``next_id``: the first free id in it.
    """
    report = Report()
    if not _shape_ok(conv, report):
        return {}, report
    meta = conv.get("metadata") or {}
    participants = [p for p in meta.get("participants") or [] if isinstance(p, str)]
    peer = meta.get("contact") or next((p for p in participants if p != "DV"), conv_id)
    file_msgs = conv["messages"]
    by_file_id = {m.get("id"): m for m in file_msgs}
    senders = {_bare(s) for s in ["DV", "system", peer, *participants, *(meta.get("members") or [])]}
    senders |= {_bare(m["sender"]) for m in existing or []}

    # Ours, by what they say, in order: two "Ok" of a day keep their ids in order.
    pool = defaultdict(list)
    for m in existing or []:
        pool[_key(m["sender"], m["date"], m["content"])].append(m)
    taken = set()
    texts = {_norm(_site_content(m)) for m in file_msgs} | {_norm(m["content"]) for m in existing or []}

    out = defaultdict(list)
    last_on_day = {}           # date → id of the previous message of the file that day
    nid = next_id
    for msg in file_msgs:
        sender = _side(msg)
        date = msg.get("date")
        if not date and msg.get("timestamp"):
            date = str(msg["timestamp"])[:10]
        try:
            precision = date_precision(date)
        except ValueError:
            report.add("data-invalida", msg, date)
            continue
        if precision == "none":
            report.add("data-invalida", msg, date)
            continue

        # Already here: keep its id. The same words at another known time are
        # another message ("Ok" at 9h and "Ok" at 15h).
        time = _time_of(msg)
        candidates = [m for m in pool.get(_key(sender, date, _site_content(msg)), []) if m["id"] not in taken]
        same_time = [m for m in candidates if time and m.get("time") == time]
        if time and candidates and not same_time and all(m.get("time") for m in candidates):
            candidates = []
        if candidates:
            ours = (same_time or candidates)[0]
            taken.add(ours["id"])
            report.mantidas[msg.get("id")] = ours["id"]
            last_on_day[date] = ours["id"]
            extra = _what_it_adds(msg, ours, time)
            if extra:
                report.add("completa-existente", msg, f"{ours['id']} ({extra})")
            continue
        if msg.get("corrige") is not None:
            target = next((m for m in existing or [] if m["id"] == msg["corrige"]), None)
            if target is None:
                report.add("corrige-inexistente", msg, msg["corrige"])
            else:
                report.correcoes.append({"id": msg["corrige"], "mensagem": msg})
                report.add("correcao", msg, msg["corrige"])
                if target["date"] == date:
                    last_on_day[date] = msg["corrige"]
            continue
        lookalike = _lookalike(msg, sender, existing or [], taken)
        if lookalike:
            report.add("parece-correcao", msg, lookalike["id"])
            continue
        if sender is not None and _bare(sender) not in senders:
            report.add("remetente-desconhecido", msg, sender)
            continue

        line = _line(msg, sender, date, precision, conv_id, peer, meta, source_map, report, by_file_id, texts)
        if line is None:
            continue
        dest = line.pop("_destino")
        line["id"] = nid
        nid += 1
        if existing is not None:
            line["after"] = last_on_day.get(date, _earlier_on_day(line, date, existing))
        out[dest].append(_ordered(line))
        last_on_day[date] = line["id"]

    if existing is None:
        _new_conversation(conv, conv_id, peer, meta, out, report)
    report.novas = sum(len(rows) for rows in out.values())
    return dict(out), report


def _shape_ok(conv, report):
    """A dict with a list of messages, each a dict whose texts are texts."""
    if not isinstance(conv, dict):
        report.add("formato-invalido", None, "o arquivo é uma lista; ele precisa ser um objeto com \"metadata\" e \"messages\"")
        return False
    if conv.get("metadata") is not None and not isinstance(conv["metadata"], dict):
        report.add("formato-invalido", None, "\"metadata\" precisa ser um objeto { … }")
        return False
    messages = conv.get("messages")
    if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
        report.add("formato-invalido", None, "\"messages\" precisa ser uma lista de mensagens [ { … }, { … } ]")
        return False
    ok = True
    for m in messages:
        for key in ("sender", "content", "date", "time", "timestamp", "source_ref", "source", "notes", "note",
                    "quoted", "quoted_sender", "attachment", "type"):
            if m.get(key) is not None and not isinstance(m[key], str):
                report.add("formato-invalido", m, f"\"{key}\" precisa ser um texto entre aspas")
                ok = False
        if m.get("timestamp") and not m.get("timestamp_unknown"):
            try:
                to_local(m["timestamp"])
            except (ValueError, TypeError):
                report.add("data-invalida", m, m["timestamp"])
                ok = False
    return ok


def _what_it_adds(msg, ours, time):
    """What the file says about a message we have that we do not show."""
    extra = []
    if time and not ours.get("time"):
        extra.append(f"horário {time}")
    if (msg.get("forwarded") or msg.get("is_forwarded")) and not ours.get("forwarded"):
        extra.append("encaminhada")
    return ", ".join(extra)


def _lookalike(msg, sender, existing, taken):
    """A message of ours with the same sender and time and almost the same text."""
    text = _norm(_site_content(msg))
    time = _time_of(msg)
    for m in existing:
        if (m["id"] in taken or _bare(m["sender"]) != _bare(sender) or m["date"] != msg.get("date")
                or (m.get("time") and time and m["time"] != time)):
            continue
        if difflib.SequenceMatcher(None, _norm(m["content"]), text).ratio() >= 0.85:
            return m
    return None


def _earlier_on_day(line, date, existing):
    """The first new message of a day in a partial file: after the last one of
    ours that day that is not later than it (None: first of the day)."""
    time = (line.get("ts") or "")[11:]
    day = [m for m in existing if m["date"] == date]
    before = [m for m in day if time and m.get("time") and m["time"] <= time]
    return before[-1]["id"] if before else None


def _line(msg, sender, date, precision, conv_id, peer, meta, source_map, report, by_file_id, texts):
    mtype = msg.get("type") or "text"
    notes = []
    if sender is None:
        report.add("sem-remetente", msg)
        return None
    if mtype == "call" and msg.get("sender") is None:
        report.add("chamada-sem-lado", msg)
        mtype = "system"
    if mtype == "audio_view_once":
        report.add("visualizacao-unica", msg)
        mtype = "audio"
        notes.append("Áudio de visualização única.")
    if mtype not in TYPES:
        report.add("tipo-desconhecido", msg, mtype)
        return None
    attachment = msg.get("attachment")
    if attachment and WHATSAPP_FILE.search(attachment):
        report.add("arquivo-com-data", msg, attachment)
        return None

    ref = msg.get("source_ref") if msg.get("source_ref") is not None else msg.get("source")
    entry, page = _source(ref, source_map)
    if entry is None:
        report.add("fonte-desconhecida", msg, ref)
        near = difflib.get_close_matches(ref, [e["padrao"] for e in source_map if e["padrao"]], n=2, cutoff=0.75)
        if near:
            report.itens[-1].sugestao = "Parecida com fonte que já está no mapa: " + " / ".join(f'"{n}"' for n in near)
        return None
    if ref and TRACE.search(ref):
        report.add("rastro-de-origem", msg, "source_ref", privado=ref)
    exclusive = (entry["source_id"], entry["verification"]) == EXCLUSIVE

    ts = None
    raw = msg.get("timestamp")
    time = _time_of(msg)
    if precision == "day" and raw and time and not msg.get("timestamp_unknown"):
        if raw[-6:-5] in "+-" and raw[-3] == ":" or raw.endswith("Z"):
            report.add("fuso", msg, raw)
        ts = to_local(raw).replace("T", " ")
        if ts[:10] != date:
            report.add("data-invalida", msg, f"{date} (o horário diz {ts[:10]})")
            return None
    elif raw and precision != "day":
        report.add("data-parcial", msg, date)

    content = _site_content({**msg, "type": mtype})

    line = {"conv": conv_id, "peer": peer, "phone": meta.get("phone"), "ts": ts,
            "sender": sender, "type": mtype, "content": content}
    if ts is None:
        line["date"] = date
    if page is not None or msg.get("source_page") is not None or entry["destino"] != "contribuicoes":
        line["page"] = page if page is not None else msg.get("source_page")
        line["fig"] = msg.get("source_figure")
    line["source_id"], line["verification"] = entry["source_id"], entry["verification"]
    if msg.get("forwarded") or msg.get("is_forwarded"):
        line["forwarded"] = True
    quoted, quoted_sender = msg.get("quoted"), msg.get("quoted_sender")
    if msg.get("reply_to_id") is not None and msg["reply_to_id"] in by_file_id:
        target = by_file_id[msg["reply_to_id"]]
        quoted, quoted_sender = target.get("content"), _side(target)
    if quoted:
        line["quoted"] = quoted
        if quoted_sender:
            line["quoted_sender"] = quoted_sender
        elif _norm(quoted).rstrip(".…") not in {t.rstrip(".…") for t in texts} and not any(
                t.startswith(_norm(quoted).rstrip(".…")) for t in texts if t):
            report.add("citacao-sem-autor", msg, quoted)
            return None
    for key in ("duration", "attachment"):
        if msg.get(key):
            line[key] = msg[key]
    if msg.get("reaction"):
        line["reactions"] = [{"emoji": msg["reaction"], "by": None}]
    # notes and source_context often say the same thing: one note, each sentence once.
    written = " ".join(t for t in (msg.get("notes"), msg.get("note"), msg.get("source_context")) if t)
    cleaned = _clean_text(written, report, msg, exclusive=exclusive, field="notes")
    if cleaned:
        notes.append(cleaned)
    if notes:
        line["note"] = " ".join(notes)
    line["_destino"] = entry["destino"]
    return line


FIELD_ORDER = ("id", "conv", "peer", "phone", "ts", "sender", "type", "content", "date", "page", "fig",
               "source_id", "verification", "after", "forwarded", "quoted", "quoted_sender",
               "duration", "attachment", "reactions", "note")


def _ordered(line):
    return {k: line[k] for k in FIELD_ORDER if k in line}


def _new_conversation(conv, conv_id, peer, meta, out, report):
    dests = [d for d, rows in out.items() if rows]
    if len(dests) > 1:
        report.add("conversa-em-dois-lugares", None, ", ".join(d for d in dests if d != "contribuicoes"))
        return
    rows = [r for d in dests for r in out[d]]
    if not rows:
        return
    source_id, verification = Counter((r["source_id"], r["verification"]) for r in rows).most_common(1)[0][0]
    report.conversa = {
        "name": peer,
        # A file name ("jarbas") is not how the contact was saved.
        "saved_as": None if meta.get("saved_as") == conv_id else meta.get("saved_as"),
        "phone": meta.get("phone"),
        "source_id": source_id,
        "verification": verification,
        "destino": dests[0],
    }
    note = _clean_text(meta.get("note"), report, exclusive=(source_id, verification) == EXCLUSIVE,
                       field="metadata.note")
    if note:
        report.conversa["note"] = note


# ── command line ────────────────────────────────────────────────────────────

def slug(name):
    """The conversation id a name gives: "Fábio Faria" → "fabio-faria"."""
    bare = "".join(c for c in unicodedata.normalize("NFD", name) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", bare.lower()).strip("-")


def load_map():
    with open(MAP_PATH, encoding="utf-8") as f:
        return json.load(f)["fontes"]


def load_existing(conv_id):
    path = ROOT / "data" / "conversations" / f"{conv_id}.json"
    if conv_id == "martha-graeff":
        path = ROOT / "data" / "messages.json"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)["messages"]


def convert_file(path):
    """(lines by destination, report) for one file of data/entrada/."""
    path = Path(path)
    with open(path, encoding="utf-8") as f:
        conv = json.load(f)
    conv_id = path.stem
    if conv_id != slug(conv_id):
        report = Report()
        report.add("nome-de-arquivo", None, path.name)
        report.itens[-1].sugestao = f"Sugestão: {slug(conv_id)}.json"
        return {}, report
    existing = load_existing(conv_id)
    next_id = max((m["id"] for m in existing), default=0) + 1 if existing else 1
    return convert(conv, conv_id, existing, load_map(), next_id)


def write(path, lines, report):
    """Append the lines to their destinations and register a new conversation."""
    conv_id = Path(path).stem
    for dest, rows in lines.items():
        target = ROOT / "data" / dest / "mensagens.jsonl"
        with open(target, "a", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    if report.conversa and report.conversa["destino"] == "contribuicoes":
        head = ROOT / "data" / "contribuicoes" / "conversas.json"
        convs = json.loads(head.read_text(encoding="utf-8"))
        convs[conv_id] = {k: v for k, v in report.conversa.items() if k != "destino"}
        head.write_text(json.dumps(convs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv):
    from conferir import print_report  # the same words as the CI
    if not argv or argv[0].startswith("-"):
        print(__doc__.split("\n\n")[-2])
        return 2
    path, do_write = argv[0], "--write" in argv
    lines, report = convert_file(path)
    print_report({path: report}, sys.stdout)
    if report.erros:
        return 1
    if do_write:
        write(path, lines, report)
        n = sum(len(r) for r in lines.values())
        print(f"\n{n} mensagens gravadas. Agora: python3 scripts/build_ipj_data.py && npm run split-data")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
