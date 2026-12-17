#!/usr/bin/env python3
"""Split messages.json into per-date chunks for lazy loading."""

import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from message_schema import (
    date_sort_key, provenance_of, validate_messages, validate_provenance, validate_sources,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CONVERSATIONS_DIR = DATA_DIR / "conversations"
OUTPUT_DIR = ROOT / "public" / "data"


def slugify(name: str) -> str:
    """Convert a name to a URL-friendly slug."""
    s = name.lower().strip()
    s = re.sub(r"[àáâãäå]", "a", s)
    s = re.sub(r"[èéêë]", "e", s)
    s = re.sub(r"[ìíîï]", "i", s)
    s = re.sub(r"[òóôõö]", "o", s)
    s = re.sub(r"[ùúûü]", "u", s)
    s = re.sub(r"[ç]", "c", s)
    s = re.sub(r"[ñ]", "n", s)
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = s.strip("-")
    return s


def load_source_data():
    """Load messages.json and index.json."""
    messages_path = DATA_DIR / "messages.json"
    index_path = DATA_DIR / "index.json"

    if not messages_path.exists():
        print(f"Error: {messages_path} not found")
        sys.exit(1)
    if not index_path.exists():
        print(f"Error: {index_path} not found")
        sys.exit(1)

    print("Loading messages.json...")
    with open(messages_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    print("Loading index.json...")
    with open(index_path, "r", encoding="utf-8") as f:
        index = json.load(f)

    return data, index


def load_extra_conversations():
    """Load the conversations built from the IPJ report (data/conversations/).

    Each file already carries its own index, built by scripts/build_ipj_data.py.
    Returns a list of (conv_id, data, index) tuples; empty when the directory
    does not exist, so the Martha-only build keeps working unchanged.
    """
    if not CONVERSATIONS_DIR.is_dir():
        return []

    loaded = []
    for path in sorted(CONVERSATIONS_DIR.glob("*.json")):
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        loaded.append((path.stem, payload, payload["index"]))
        print(f"Loading conversations/{path.name}...")
    return loaded


# Whose phone the messages came from: their messages are the outgoing ones.
# Every source so far is one of Daniel Vorcaro's phones; a conversation file
# may name another owner (metadata.owner). Mirrors src/lib/participants.js.
DEFAULT_OWNER = "DV"


def owner_of(metadata):
    return metadata.get("owner") or DEFAULT_OWNER


def get_conversation_id(metadata):
    """Derive conversation ID from participants (excluding the owner)."""
    participants = metadata["participants"]
    owner = owner_of(metadata)
    other = [p for p in participants if p != owner]
    if other:
        return slugify(other[0])
    return slugify("-".join(participants))


def group_messages_by_date(messages):
    """Group messages by their date field."""
    by_date = defaultdict(list)
    for msg in messages:
        by_date[msg["date"]].append(msg)
    return by_date


# Martha's 65k messages need the 80-char cap to keep the index at ~5 MB, and her
# messages are short enough that it costs nothing. The IPJ conversations are the
# opposite: a few hundred messages, but each note runs several hundred characters,
# so truncating would make most of their text unsearchable. Index those in full —
# 615 messages of full text is a rounding error next to Martha's index.
FULL_TEXT_INDEX_MAX_MESSAGES = 5000


def build_search_index(messages, max_content_len=80):
    """Build lightweight search index, truncating content only when it pays off."""
    if len(messages) <= FULL_TEXT_INDEX_MAX_MESSAGES:
        max_content_len = None
    entries = []
    for msg in messages:
        if msg["type"] == "system":
            continue
        content = msg.get("content", "") or ""
        if not content.strip():
            continue
        entries.append({
            "id": msg["id"],
            "date": msg["date"],
            "sender": msg["sender"],
            "content": content if max_content_len is None else content[:max_content_len],
        })
    return entries


def write_json(path, data):
    """Write JSON to file, creating directories as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))


def load_sources():
    """data/sources.json, by id — every document a message can cite."""
    with open(DATA_DIR / "sources.json", "r", encoding="utf-8") as f:
        sources = json.load(f)["sources"]
    return sources, {src["id"]: src for src in sources}


def document_of(src):
    """A source that is a file in the repository, in the shape the site reads.

    The path is the repository's; the site does not serve the PDF. Say where it is.
    """
    if not src.get("file"):
        return None
    return {
        "file": src["file"],
        "url": src.get("url"),
        "download": src.get("download"),
        "sha256": src.get("sha256"),
        "pages": src.get("pages"),
    }


# "Chamada de voz — duração 02:49", "Ligação de vídeo perdida",
# "Chamada de voz - duração: 4:34", "Chamada de voz 04:34" — the police report
# and the prints transcribed from screenshots write the same thing several ways.
CALL_RE_PT = re.compile(
    r"^(?:chamada|liga[çc][ãa]o) de (voz|v[ií]deo)"
    r"(?:\s*[—–-]\s*dura[çc][ãa]o:?\s*(\d{1,2}:\d{2})|\s+(\d{1,2}:\d{2}))?"
    # No end anchor: a wording this does not know ("recusada") is still a call.
    r"( perdida)?",
    re.I,
)
CALL_RE_EN = re.compile(r"^(Missed )?(Voice|Video) call(?:, (\d+) (min|sec)|, (No answer)|, (Ended)|, (Tap to call back))?", re.I)


def describe_call(msg, owner=DEFAULT_OWNER):
    """One call as the calls screen needs it: direction, kind, how it ended, how long.

    The Martha export writes calls in English ("Voice call, 3 min", "Missed
    video call, Tap to call back", "Voice call, No answer"); the police report
    in Portuguese ("Chamada de voz — duração 02:49", "Chamada de voz perdida").
    Both become the same record. Returns None for a line that is not a call.
    """
    text = (msg.get("content") or "").strip()
    # "[Chamada de voz perdida]": some transcriptions keep the brackets.
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1].strip()
    kind, status, duration = None, None, None
    m = CALL_RE_PT.match(text)
    if m:
        kind = "video" if m.group(1).lower().startswith("v") and "d" in m.group(1).lower() else "voice"
        duration = m.group(2) or m.group(3)
        status = "missed" if m.group(4) else ("completed" if duration else "ended")
    else:
        m = CALL_RE_EN.match(text)
        if not m:
            return None
        kind = m.group(2).lower()
        if m.group(1) or m.group(7):
            status = "missed"
        elif m.group(5):
            status = "no_answer"
        elif m.group(3):
            status = "completed"
            duration = f"{m.group(3)} {'min' if m.group(4).lower().startswith('min') else 's'}"
        else:
            status = "ended"
    return {
        "kind": kind,
        "status": status,
        "duration": duration,
        "outgoing": msg.get("sender") == owner,
    }


def load_aliases():
    """data/aliases.json: {conversation id: [other names]} — the search's thesaurus."""
    path = DATA_DIR / "aliases.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


ALIASES = load_aliases()


def normalise_date_range(date_range):
    """Always {"start": ..., "end": ...}.

    data/messages.json uses that shape; the IPJ builder once emitted a pair.
    Consumers should not have to know which source a conversation came from.
    """
    if isinstance(date_range, dict):
        return {"start": date_range["start"], "end": date_range["end"]}
    start, end = date_range
    return {"start": start, "end": end}


def split_conversation(conv_id, data, index):
    """Write index, search index and per-date chunks for one conversation.

    Returns the entry describing it for conversations.json.
    """
    metadata = data["metadata"]
    messages = data["messages"]
    source = SOURCES[metadata["source_id"]]
    conv_dir = OUTPUT_DIR / conv_id

    by_date = group_messages_by_date(messages)
    # Undated messages first, a month before its days (message_schema.sort_key).
    dates = sorted(by_date.keys(), key=date_sort_key)

    write_json(conv_dir / "index.json", index)

    search_index = build_search_index(messages)
    write_json(conv_dir / "search-index.json", search_index)
    size_mb = os.path.getsize(conv_dir / "search-index.json") / (1024 * 1024)

    for date in dates:
        write_json(conv_dir / f"{date}.json", {"messages": by_date[date]})

    for msg in messages:
        if msg["type"] != "call":
            continue
        call = describe_call(msg, owner_of(metadata))
        if call:
            CALLS.append({
                "conversation_id": conv_id,
                "message_id": msg["id"],
                "date": msg["date"],
                "timestamp": msg["timestamp"],
                **call,
            })

    print(f"{conv_id}: {len(messages)} messages, {len(dates)} dates, "
          f"search index {size_mb:.1f} MB")

    type_counts = Counter(msg["type"] for msg in messages)

    # The chat list orders by the last message's time; one without a time
    # (a partial date, an unreadable clock) cannot say where it goes.
    last_msg = next((m for m in reversed(messages) if m.get("timestamp")),
                    messages[-1] if messages else None)
    owner = owner_of(metadata)
    other = [p for p in metadata["participants"] if p != owner]
    entry = {
        "id": conv_id,
        "participants": metadata["participants"],
        # Whose phone it is (their messages are the outgoing ones), and the
        # other side by name, so nobody has to know "the one that is not DV".
        # A conversation file may name either outright (metadata.owner,
        # metadata.contact).
        "owner": owner,
        "contact": metadata.get("contact") or (other[0] if other else metadata["participants"][0]),
        "date_range": normalise_date_range(metadata["date_range"]),
        "total_messages": metadata["total_messages"],
        # Drives the "Mídias, links e documentos" count in the contact drawer.
        "media_counts": {
            "images": type_counts["image"],
            "videos": type_counts["video"],
            "documents": type_counts["document"],
        },
        # The last known date, with or without a time: what date_range ends on.
        "last_date": next((m["date"] for m in reversed(messages) if m["date"] != "sem-data"), "sem-data"),
        "last_message": {
            "content": (last_msg.get("content") or "")[:80],
            "timestamp": last_msg["timestamp"],
            "sender": last_msg["sender"],
            # The list says what a message with no text is ("Figurinha").
            "type": last_msg["type"],
        } if last_msg else None,
    }
    # Other names the chat is found by in the list's search: the thesaurus
    # (data/aliases.json), how the contact was saved in the phone, and every
    # name the data gives them (the participant, the sender of their
    # messages: "Ana Matos" for the chat listed as "Ana Matos Mkt").
    # A group is found by its own name, not by its members'.
    names = ALIASES.get(conv_id, []) + [metadata.get("saved_as") or ""] + ([] if metadata.get("is_group") else other
        + sorted({m["sender"] for m in messages
                  if m.get("sender") and m["sender"] != owner and m.get("type") != "system"}))
    shown = entry.get("contact") or (other[0] if other else "")
    aliases = [n for n in dict.fromkeys(names) if n and n != shown]
    if aliases:
        entry["aliases"] = aliases
    # A group: who is in it besides the owner, who created it, its settings.
    for key in ("is_group", "members", "group"):
        if metadata.get(key):
            entry[key] = metadata[key]
    for key in ("phone", "saved_as", "note"):
        if metadata.get(key):
            entry[key] = metadata[key]
    # Provenance: the conversation's default source and seal. A message that
    # came from somewhere else carries its own source_id/verification.
    entry["source"] = source["titulo"]
    entry["source_id"] = source["id"]
    entry["verification"] = metadata["verification"]
    provenance = [provenance_of(m, metadata) for m in messages]
    seals = Counter(seal for _, seal in provenance)
    if len(seals) > 1 or (seals and metadata["verification"] not in seals):
        entry["verification_counts"] = dict(seals)
    # The seal the header shows: another seal than the source's when more than
    # half the messages carry it (the fork added more to a report chat). The
    # source, its document and the per-message seals stay as they are.
    top, count = seals.most_common(1)[0] if seals else (None, 0)
    if top and top != metadata["verification"] and count * 2 > len(messages):
        entry["majority_verification"] = top
        # How many come from the conversation's own source: the notice names
        # it for the source's seal only when they all do.
        entry["source_messages"] = sum(1 for src, _ in provenance if src == source["id"])
    document = document_of(source)
    if document:
        entry["source_document"] = document
    return entry


SOURCES = {}
CALLS = []


def check(problems):
    """Fail the build on any schema problem, printing every one."""
    if not problems:
        return
    print("\nOs dados não passaram na validação. Quem manda conversas: veja data/entrada/LEIA-ME.md.\n")
    for problem in problems:
        print(f"Error: {problem}")
    sys.exit(1)


def main():
    global SOURCES
    # A file put in data/conversations/ by hand, or edited there, is named
    # with where it should go, before any schema error about it.
    from conferir import gate_generated
    gate_generated()
    source_list, SOURCES = load_sources()
    check(validate_sources(source_list, ROOT))

    data, index = load_source_data()
    sources = [(get_conversation_id(data["metadata"]), data, index)]
    sources.extend(load_extra_conversations())
    print()

    for conv_id, payload, _ in sources:
        check(validate_messages(payload["messages"], conv_id)
              + validate_provenance(payload["metadata"], payload["messages"], SOURCES, conv_id))
    # A thesaurus entry for a chat that is not here would never be found.
    known = {conv_id for conv_id, _, _ in sources}
    check([f"data/aliases.json: conversa desconhecida {cid!r}" for cid in ALIASES if cid not in known])

    # Two sources sharing an id would overwrite each other's chunks in
    # public/data/<id>/ and produce a duplicate entry in conversations.json.
    seen = set()
    for conv_id, _, _ in sources:
        if conv_id in seen:
            print(f"Error: duplicate conversation id '{conv_id}'")
            sys.exit(1)
        seen.add(conv_id)

    entries = [split_conversation(*source) for source in sources]

    # Most recent conversation first, the way WhatsApp orders the chat list.
    entries.sort(key=lambda e: (e["last_message"]["timestamp"] or "") if e["last_message"] else "",
                 reverse=True)
    # The sources the conversations cite, for the seal and the contact drawer.
    public_sources = {
        sid: {k: src.get(k) for k in ("kind", "titulo", "orgao_ou_veiculo", "data", "url", "archive_url")}
        for sid, src in SOURCES.items()
    }
    write_json(OUTPUT_DIR / "conversations.json", {"conversations": entries, "sources": public_sources})

    # Every call, newest first — the calls screen reads this one file.
    CALLS.sort(key=lambda c: (c["timestamp"] or c["date"]), reverse=True)
    write_json(OUTPUT_DIR / "calls.json", {"calls": CALLS})
    print(f"calls.json: {len(CALLS)} calls")

    total = sum(e["total_messages"] for e in entries)
    print(f"\nDone! {len(entries)} conversations, {total} messages in {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
