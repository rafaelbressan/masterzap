#!/usr/bin/env python3
"""Check what a contributor sent, and say in plain Portuguese what to fix.

    npm run conferir                    # no terminal
    python3 scripts/conferir.py --github  # no GitHub Actions: anotações + resumo

Two checks:

* every file in data/entrada/ goes through the converter
  (scripts/importar_entrada.py) without writing anything: what it fixes by
  itself is listed once per kind, what needs a person is listed one by one,
  with how to fix it;
* data/conversations/ is exactly what scripts/build_ipj_data.py makes: a file
  put there by hand, or edited, is named with where it should go instead.

Exit 1 when something needs fixing. The words come from CATALOG in
importar_entrada.py, and each code has its section in data/entrada/LEIA-ME.md.
"""

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from importar_entrada import CATALOG, GUIDE, Report, convert, load_existing, load_map, slug  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ENTRADA = ROOT / "data" / "entrada"
CONVERSATIONS = ROOT / "data" / "conversations"


# ── checks ──────────────────────────────────────────────────────────────────

def _looks_like_entrada(data):
    """A conversation in the contributor's format, not the build's."""
    msgs = data.get("messages") or []
    return "index" not in data or any("source_ref" in m or "timestamp" in m and "notes" in m for m in msgs)


def check_generated(conv_dir=CONVERSATIONS, built=None):
    """{path: Report} for the files of data/conversations/ the build did not make."""
    if built is None:
        import build_ipj_data
        try:
            built = build_ipj_data.build_all()
        except SystemExit as err:
            report = Report()
            report.add("erro-no-build", None, str(err))
            return {"data/": report}
    reports = {}
    for path in sorted(Path(conv_dir).glob("*.json")):
        rel = f"data/conversations/{path.name}"
        report = Report()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as err:
            report.add("json-invalido", None, _json_error(err))
            reports[rel] = report
            continue
        conv_id = path.stem
        if conv_id not in built:
            report.add("lugar-errado", None, f"data/entrada/{path.name}")
        elif data != json.loads(json.dumps(built[conv_id])):
            report.add("lugar-errado" if _looks_like_entrada(data) else "editada-a-mao", None,
                       f"data/entrada/{path.name}" if _looks_like_entrada(data) else rel)
        if report.itens:
            reports[rel] = report
    present = {p.stem for p in Path(conv_dir).glob("*.json")}
    for conv_id in sorted(set(built) - present - {"martha-graeff"}):
        rel = f"data/conversations/{conv_id}.json"
        report = Report()
        report.add("conversa-nao-gerada", None, rel)
        reports[rel] = report
    return reports


def check_map(map_path=None, sources_path=ROOT / "data" / "sources.json"):
    """{path: Report} when a line of the source map points to no source."""
    source_map = load_map() if map_path is None else json.loads(Path(map_path).read_text(encoding="utf-8"))["fontes"]
    sources = {s.get("id"): s for s in json.loads(Path(sources_path).read_text(encoding="utf-8"))["sources"]}
    report = Report()
    for entry in source_map:
        found = sources.get(entry.get("source_id"))
        if not found or not found.get("kind") or not found.get("how"):
            report.add("fonte-sem-registro", None, entry.get("source_id"))
    return {"data/contribuicoes/fontes-mapa.json": report} if report.itens else {}


def check_entrada(entrada_dir=ENTRADA):
    """{path: Report} for the files of data/entrada/ (not the _example ones)."""
    reports = {}
    source_map = None
    for path in sorted(Path(entrada_dir).glob("*.json")):
        if path.name.startswith("_") or path.name == "esquema.json":
            continue
        rel = f"data/entrada/{path.name}"
        try:
            conv = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as err:
            report = Report()
            report.add("json-invalido", None, _json_error(err))
            reports[rel] = report
            continue
        if path.stem != slug(path.stem):
            report = Report()
            report.add("nome-de-arquivo", None, path.name)
            report.itens[-1].sugestao = f"Sugestão: {slug(path.stem)}.json"
            reports[rel] = report
            continue
        source_map = source_map or load_map()
        existing = load_existing(path.stem)
        next_id = max((m["id"] for m in existing), default=0) + 1 if existing else 1
        _, report = convert(conv, path.stem, existing, source_map, next_id)
        reports[rel] = report
    return reports


def _json_error(err):
    return f"linha {err.lineno}, coluna {err.colno}: {err.msg}"


# ── words ───────────────────────────────────────────────────────────────────

def _when(item):
    if not item.data_hora:
        return ""
    date, _, time = item.data_hora.partition(" ")
    parts = date.split("-")
    shown = "/".join(reversed(parts))
    return f"{shown} {time[:5]}".strip()


def _where(item):
    bits = [f"Mensagem {item.msg_id}" if item.msg_id is not None else None, _when(item) or None,
            f'"{item.trecho}"' if item.trecho else None]
    return " · ".join(b for b in bits if b)


def print_report(reports, out, github=False):
    """Plain text for a person: errors one by one, the rest grouped. On
    GitHub (a public log) the text a trace was found in is never repeated."""
    total_errors = 0
    for path, report in reports.items():
        errors = report.erros
        warnings = [i for i in report.itens if i.gravidade == "aviso"]
        fixed = [i for i in report.itens if i.gravidade == "arrumado"]
        total_errors += len(errors)
        if not errors and not fixed and not warnings:
            print(f"✓ {path}: tudo certo.{_what_comes_in(report)}", file=out)
            continue
        print(f"\n{path}", file=out)
        print(f"  {_count(len(errors), 'coisa', 'coisas')} para você ajustar · "
              f"{_count(len(warnings), 'aviso', 'avisos')} · "
              f"{_count(len(fixed), 'arrumada', 'arrumadas')} sozinha{'s' if len(fixed) != 1 else ''}", file=out)
        for item in errors:
            print(f"\n  ✗ {_where(item) or CATALOG[item.codigo]['titulo']}", file=out)
            print(f"    O problema: {item.problema}", file=out)
            print(f"    Por que importa: {item.por_que}", file=out)
            print(f"    Como corrigir: {item.como_corrigir}", file=out)
            if item.sugestao:
                print(f"    {item.sugestao}", file=out)
            if item.exemplo:
                print(f"    Exemplo: {item.exemplo}", file=out)
            print(f"    Guia: {item.guia}", file=out)
        for heading, group in (("⚠ Atenção (o conversor arrumou, mas leia):", warnings),
                               ("✓ Arrumado sozinho (não precisa fazer nada agora):", fixed)):
            if not group:
                continue
            print(f"\n  {heading}", file=out)
            by_code = defaultdict(list)
            for item in group:
                by_code[item.codigo].append(item)
            for code, items in by_code.items():
                spec = CATALOG[code]
                ids = list(dict.fromkeys(str(i.msg_id) for i in items if i.msg_id is not None))
                shown = ", ".join(ids[:5]) + ("…" if len(ids) > 5 else "")
                where = f" ({'mensagem' if len(ids) == 1 else 'mensagens'} {shown})" if ids else ""
                print(f"    · {len(items)}× {spec['titulo']}{where}. {spec['como_corrigir']}", file=out)
                if not github:
                    for item in items:
                        if item.privado:
                            where_one = f"mensagem {item.msg_id}, " if item.msg_id is not None else ""
                            print(f"      – {where_one}{item.problema.split('\"')[1]}: «{item.privado}»", file=out)
                print(f"      Guia: {GUIDE}#{code}", file=out)
        if not errors:
            print(f"\n  ✓ Pode enviar.{_what_comes_in(report)}", file=out)
    if total_errors:
        print(f"\n{_count(total_errors, 'coisa precisa', 'coisas precisam')} de ajuste. "
              f"O guia completo está em {GUIDE}.", file=out)
    return total_errors


def _what_comes_in(report):
    if not report.novas and not report.mantidas:
        return ""
    return (f" {_count(report.novas, 'mensagem nova', 'mensagens novas')}, "
            f"{_count(len(report.mantidas), 'já estava', 'já estavam')} no site.")


def _count(n, one, many):
    return f"{n} {one if n == 1 else many}"


def github_output(reports):
    """Annotations on the files, and a summary page for the run."""
    base = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', '')}/blob/main/"
    lines = ["## Conferência dos dados enviados", ""]
    for path, report in reports.items():
        text = _file_text(path)
        for item in report.erros:
            line = _line_of(text, item.msg_id)
            title = f"{CATALOG[item.codigo]['titulo']}" + (f" (mensagem {item.msg_id})" if item.msg_id is not None else "")
            body = f"{item.problema} Como corrigir: {item.como_corrigir}"
            print(f"::error file={_esc_prop(path)},line={line},title={_esc_prop(title)}::{_esc_data(body)}")
        if not report.itens:
            continue
        lines.append(f"### `{path}`")
        lines.append("")
        for item in report.erros:
            lines += [f"**✗ {_where(item) or CATALOG[item.codigo]['titulo']}**", "",
                      f"- **O problema:** {item.problema}",
                      f"- **Por que importa:** {item.por_que}",
                      f"- **Como corrigir:** {item.como_corrigir}"]
            if item.sugestao:
                lines.append(f"- {item.sugestao}")
            if item.exemplo:
                lines.append(f"- **Exemplo:** `{item.exemplo}`")
            lines += [f"- [Guia]({base}{item.guia})", ""]
        fixed = defaultdict(int)
        for item in report.itens:
            if item.gravidade != "erro":
                fixed[item.codigo] += 1
        if fixed:
            lines.append("Arrumado sozinho: " + "; ".join(f"{n}× {CATALOG[c]['titulo'].lower()}" for c, n in fixed.items()) + ".")
            lines.append("")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def _esc_data(text):
    """GitHub workflow commands: the message part."""
    return str(text).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _esc_prop(text):
    """GitHub workflow commands: a property (file=, title=)."""
    return _esc_data(text).replace(":", "%3A").replace(",", "%2C")


def _file_text(path):
    try:
        return (ROOT / path).read_text(encoding="utf-8")
    except (OSError, IsADirectoryError):
        return ""


def _line_of(text, msg_id):
    """The line where a message starts in the file, by its id (1 if unknown)."""
    if msg_id is None:
        return 1
    import re
    found = re.search(rf'"id"\s*:\s*"?{re.escape(str(msg_id))}"?\s*[,}}]', text)
    return text[:found.start()].count("\n") + 1 if found else 1


def gate_generated():
    """For the build (split_data.py): stop, explained, on a hand-made file."""
    reports = check_generated()
    if reports:
        print_report(reports, sys.stdout)
        sys.exit(1)


def main(argv):
    reports = {**check_generated(), **check_map(), **check_entrada()}
    github = "--github" in argv
    if github:
        github_output(reports)
    errors = print_report(reports, sys.stdout, github=github) if reports else 0
    if not reports:
        print("✓ Nada a conferir: data/conversations/ é o que o build gera, e data/entrada/ está vazia.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
