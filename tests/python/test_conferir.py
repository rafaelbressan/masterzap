"""scripts/conferir.py: what a contributor reads when something is wrong."""

import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from conferir import _esc_prop, check_generated, check_entrada, check_map, print_report  # noqa: E402
from importar_entrada import CATALOG, convert, load_map  # noqa: E402

ENTRADA_FORMAT = {"metadata": {"participants": ["DV", "Jarbas"]},
                  "messages": [{"id": 1, "timestamp": "2025-05-24T10:49:21-03:00", "date": "2025-05-24",
                                "time": "10:49:21", "sender": "Jarbas", "content": "Bom dia", "type": "text",
                                "source_ref": ""}]}


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class Generated(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.built = {"berg": {"metadata": {"x": 1}, "messages": [], "index": {"dates": []}}}
        write(self.dir / "berg.json", self.built["berg"])

    def tearDown(self):
        self.tmp.cleanup()

    def test_tudo_certo_nao_diz_nada(self):
        self.assertEqual(check_generated(self.dir, self.built), {})

    def test_arquivo_no_lugar_errado(self):
        write(self.dir / "jarbas.json", ENTRADA_FORMAT)
        reports = check_generated(self.dir, self.built)
        items = [i for r in reports.values() for i in r.itens]
        self.assertEqual([i.codigo for i in items], ["lugar-errado"])
        self.assertIn("data/entrada/jarbas.json", items[0].como_corrigir)

    def test_conversa_gerada_editada_a_mao(self):
        write(self.dir / "berg.json", {**self.built["berg"], "messages": [{"id": 1}]})
        items = [i for r in check_generated(self.dir, self.built).values() for i in r.itens]
        self.assertEqual([i.codigo for i in items], ["editada-a-mao"])


    def test_conversa_que_falta_explica(self):
        built = {**self.built, "jarbas": {"metadata": {}, "messages": [], "index": {"dates": []}}}
        items = [i for r in check_generated(self.dir, built).values() for i in r.itens]
        self.assertEqual([i.codigo for i in items], ["conversa-nao-gerada"])


class Map(unittest.TestCase):
    def test_fonte_do_mapa_sem_registro(self):
        with tempfile.TemporaryDirectory() as tmp:
            mapa, fontes = Path(tmp) / "m.json", Path(tmp) / "s.json"
            write(mapa, {"fontes": [{"padrao": "Folha", "source_id": "folha", "verification": "imprensa",
                                     "destino": "contribuicoes"}]})
            write(fontes, {"sources": [{"id": "folha", "titulo": "x"}]})
            items = [i for r in check_map(mapa, fontes).values() for i in r.itens]
            self.assertEqual([i.codigo for i in items], ["fonte-sem-registro"])
            write(fontes, {"sources": [{"id": "folha", "kind": "imprensa", "how": "x"}]})
            self.assertEqual(check_map(mapa, fontes), {})

    def test_o_mapa_do_projeto_esta_completo(self):
        self.assertEqual(check_map(), {})


class Privacy(unittest.TestCase):
    def test_trecho_so_aparece_fora_do_github(self):
        conv = {"metadata": {"participants": ["DV", "Fulano"]},
                "messages": [{"id": 1, "date": "2024-01-01", "sender": "DV", "type": "text", "content": "oi",
                              "source_ref": "", "notes": "Texto colado em 01/01/2026."}]}
        _, report = convert(conv, "fulano", None, load_map(), 1)
        local, ci = io.StringIO(), io.StringIO()
        print_report({"x": report}, local)
        print_report({"x": report}, ci, github=True)
        self.assertIn("colado em 01/01/2026", local.getvalue())
        self.assertNotIn("colado em 01/01/2026", ci.getvalue())

    def test_propriedade_do_github_escapa(self):
        self.assertEqual(_esc_prop("a,b:c"), "a%2Cb%3Ac")


class Report(unittest.TestCase):
    FIXTURE = ROOT / "tests" / "fixtures" / "entrada-com-erros.json"

    def report_text(self, github=False):
        conv = json.loads(self.FIXTURE.read_text(encoding="utf-8"))
        _, report = convert(conv, "fulano-de-tal", None, load_map(), 1)
        out = io.StringIO()
        print_report({"data/entrada/fulano-de-tal.json": report}, out)
        return report, out.getvalue()

    def test_cada_erro_aparece_com_o_conserto_e_nada_e_cortado(self):
        report, text = self.report_text()
        self.assertTrue(report.erros)
        for item in report.erros:
            self.assertIn(item.como_corrigir, text)
            self.assertIn(f"Mensagem {item.msg_id}", text)
        self.assertNotIn("e mais", text)
        self.assertIn("para você ajustar", text)

    def test_o_que_o_conversor_arrumou_vem_agrupado(self):
        report, text = self.report_text()
        fusos = [i for i in report.itens if i.codigo == "fuso"]
        self.assertGreater(len(fusos), 1)
        self.assertEqual(text.count(CATALOG["fuso"]["titulo"]), 1)
        self.assertRegex(text, rf"{len(fusos)}× {re.escape(CATALOG['fuso']['titulo'])}")

    def test_fonte_desconhecida_sugere_a_parecida(self):
        conv = json.loads(self.FIXTURE.read_text(encoding="utf-8"))
        _, report = convert(conv, "fulano-de-tal", None, load_map(), 1)
        unknown = [i for i in report.itens if i.codigo == "fonte-desconhecida"]
        self.assertTrue(unknown)
        self.assertIn("UOL — coluna Fábio Serapião", unknown[0].sugestao)


class Guide(unittest.TestCase):
    GUIDE = (ROOT / "data" / "entrada" / "LEIA-ME.md").read_text(encoding="utf-8")

    def test_todo_codigo_tem_secao_no_guia(self):
        for code, spec in CATALOG.items():
            self.assertIn(f'<a name="{code}"></a>', self.GUIDE, code)
            for key in ("titulo", "problema", "por_que", "como_corrigir", "gravidade"):
                self.assertTrue(spec.get(key), (code, key))

    def test_o_exemplo_do_guia_entra_sem_erro(self):
        conv = json.loads((ROOT / "data" / "entrada" / "_exemplo.json").read_text(encoding="utf-8"))
        lines, report = convert(conv, "exemplo", None, load_map(), 1)
        self.assertEqual([i.codigo for i in report.erros], [])
        self.assertTrue(lines)


class Entrada(unittest.TestCase):
    def test_o_exemplo_fica_fora_da_conferencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(Path(tmp) / "_exemplo.json", ENTRADA_FORMAT)
            self.assertEqual(check_entrada(Path(tmp)), {})

    def test_json_quebrado_explica(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "x.json").write_text('{"messages": [', encoding="utf-8")
            items = [i for r in check_entrada(Path(tmp)).values() for i in r.itens]
            self.assertEqual([i.codigo for i in items], ["json-invalido"])


if __name__ == "__main__":
    unittest.main()
