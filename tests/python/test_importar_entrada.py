"""The converter from data/entrada/ (the contributor's format) to our lines."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from importar_entrada import convert  # noqa: E402

MAP = [
    {"padrao": "IPJ-A nº 3298613/2026", "source_id": "ipj", "verification": "verificado", "destino": "contribuicoes"},
    {"padrao": "UOL", "source_id": "uol", "verification": "imprensa", "destino": "contribuicoes"},
    {"padrao": "PF, petição Jaques Wagner", "source_id": "inq", "verification": "verificado",
     "destino": "inq-5026", "pagina": r"p\. (\d+)"},
    {"padrao": "", "source_id": "masterwhats-exclusivo", "verification": "exclusivo", "destino": "contribuicoes"},
]


def m(i, content, sender="DV", ts="2024-03-12T10:00:00-03:00", **extra):
    date = extra.pop("date", None) or (ts[:10] if ts else None)
    time = ts[11:19] if ts else None
    return {"id": i, "timestamp": ts, "date": date, "time": time, "sender": sender,
            "content": content, "type": extra.pop("type", "text"), **extra}


def conv(*messages, **meta):
    return {"metadata": {"participants": ["DV", "Fulano"], "phone": None, "saved_as": None, **meta},
            "messages": list(messages)}


def existing(i, content, sender="DV", date="2024-03-12", time="10:00:00", **extra):
    return {"id": i, "date": date, "time": time, "timestamp": f"{date}T{time}" if time else None,
            "sender": sender, "content": content, "type": extra.pop("type", "text"), **extra}


def lines(out, dest="contribuicoes"):
    return out[0].get(dest, [])


def codes(report, gravity=None):
    return [i.codigo for i in report.itens if gravity is None or i.gravidade == gravity]


class Normalising(unittest.TestCase):
    def test_timestamp_com_fuso_vira_hora_local(self):
        out = convert(conv(m(1, "oi", ts="2024-02-09T12:43:14-03:00")), "fulano", [], MAP, 1)
        self.assertEqual(lines(out)[0]["ts"], "2024-02-09 12:43:14")
        self.assertIn("fuso", codes(out[1], "arrumado"))

    def test_data_so_mes(self):
        out = convert(conv(m(1, "oi", ts=None, date="2023-11")), "fulano", [], MAP, 1)
        line = lines(out)[0]
        self.assertEqual((line["date"], line["ts"]), ("2023-11", None))

    def test_chamada_sem_lado_vira_aviso(self):
        out = convert(conv(m(1, "Chamada — duração 06:31", sender=None, type="call")), "fulano", [], MAP, 1)
        line = lines(out)[0]
        self.assertEqual((line["type"], line["sender"]), ("system", "system"))

    def test_sem_remetente_que_nao_e_chamada_e_erro(self):
        out = convert(conv(m(1, "oi", sender=None)), "fulano", [], MAP, 1)
        self.assertIn("sem-remetente", codes(out[1], "erro"))

    def test_audio_view_once_vira_audio_com_nota(self):
        out = convert(conv(m(1, "[áudio]", type="audio_view_once")), "fulano", [], MAP, 1)
        line = lines(out)[0]
        self.assertEqual(line["type"], "audio")
        self.assertIn("Áudio de visualização única", line["note"])

    def test_campos_do_arquivo(self):
        out = convert(conv(m(1, "oi", is_forwarded=True, notes="Hora aproximada.",
                             source_context="Mensagem encaminhada por Moraes.", reaction="👍")),
                      "fulano", [], MAP, 1)
        line = lines(out)[0]
        self.assertTrue(line["forwarded"])
        self.assertEqual(line["note"], "Hora aproximada. Mensagem encaminhada por Moraes.")
        self.assertEqual(line["reactions"], [{"emoji": "👍", "by": None}])

    def test_resposta_ganha_autor_pelo_reply_to_id(self):
        out = convert(conv(m(1, "Qual processo?", sender="Fulano"),
                           m(2, "Esse aí", ts="2024-03-12T10:05:00-03:00", reply_to_id=1)), "fulano", [], MAP, 1)
        line = lines(out)[1]
        self.assertEqual((line["quoted"], line["quoted_sender"]), ("Qual processo?", "Fulano"))

    def test_resposta_a_mensagem_que_nao_esta_em_lugar_nenhum_pede_autor(self):
        out = convert(conv(m(1, "Esse aí", quoted="algo que não está aqui")), "fulano", [], MAP, 1)
        self.assertIn("citacao-sem-autor", codes(out[1], "erro"))
        out = convert(conv(m(1, "Esse aí", quoted="algo que não está aqui", quoted_sender="Fulano")), "fulano", [], MAP, 1)
        self.assertEqual(codes(out[1], "erro"), [])


class Ids(unittest.TestCase):
    def test_existente_guarda_id(self):
        old = [existing(7, "Bom dia"), existing(8, "Tudo bem?", time="10:01:00")]
        out = convert(conv(m(1, "Bom dia"), m(2, "Tudo bem?", ts="2024-03-12T10:01:00-03:00")),
                      "fulano", old, MAP, 9)
        self.assertEqual(lines(out), [])
        self.assertEqual(out[1].mantidas, {1: 7, 2: 8})

    def test_nova_recebe_max_mais_1_com_after(self):
        old = [existing(7, "Bom dia"), existing(8, "Tudo bem?", time="10:05:00")]
        out = convert(conv(m(1, "Bom dia"), m(2, "Novidade", ts="2024-03-12T10:02:00-03:00"),
                           m(3, "Outra", ts="2024-03-12T10:03:00-03:00"),
                           m(4, "Tudo bem?", ts="2024-03-12T10:05:00-03:00")), "fulano", old, MAP, 9)
        self.assertEqual([(l["id"], l["after"]) for l in lines(out)], [(9, 7), (10, 9)])

    def test_primeira_do_dia_num_arquivo_parcial_vai_depois_da_ultima_mais_cedo(self):
        old = [existing(7, "Bom dia"), existing(8, "Tchau", time="18:00:00")]
        out = convert(conv(m(1, "Nova", ts="2024-03-12T12:00:00-03:00")), "fulano", old, MAP, 9)
        self.assertEqual(lines(out)[0]["after"], 7)

    def test_linhas_identicas_mantem_ordem_dos_ids(self):
        old = [existing(3, "Ok"), existing(4, "Ok")]
        out = convert(conv(m(1, "Ok"), m(2, "Ok")), "fulano", old, MAP, 5)
        self.assertEqual(out[1].mantidas, {1: 3, 2: 4})

    def test_diferenca_so_de_espaco_casa(self):
        out = convert(conv(m(1, "Six  Senses,   Campos ")), "fulano", [existing(28, "Six Senses, Campos")], MAP, 29)
        self.assertEqual(out[1].mantidas, {1: 28})

    def test_diferenca_so_de_acento_casa(self):
        # The report prints "Campos Do Jordao"; a transcription with the tilde is the same message.
        out = convert(conv(m(1, "Campos Do Jordão SP")), "fulano", [existing(28, "Campos Do Jordao SP")], MAP, 29)
        self.assertEqual(out[1].mantidas, {1: 28})

    def test_chamada_sem_lado_casa_com_o_aviso_que_ja_existe(self):
        old = [existing(187, "Chamada — duração 06:31", sender="system", type="system")]
        out = convert(conv(m(1, "Chamada — duração 06:31", sender=None, type="call")), "fulano", old, MAP, 188)
        self.assertEqual(out[1].mantidas, {1: 187})

    def test_reenviar_o_mesmo_arquivo_nao_duplica(self):
        # A contact card is stored with its prefix; sending the file again finds it.
        sent = conv(m(1, "Jaques Wagner", sender="Fulano", type="contact"), m(2, "Boa sorte", sender="Fulano"))
        first, _ = convert(sent, "fulano", [], MAP, 1)
        stored = [{**existing(l["id"], l["content"], sender=l["sender"], type=l["type"])} for l in lines((first, None))]
        again = convert(sent, "fulano", stored, MAP, 3)
        self.assertEqual(lines(again), [])
        self.assertEqual(again[1].mantidas, {1: 1, 2: 2})

    def test_ids_do_arquivo_ignorados(self):
        a = convert(conv(m(1, "a"), m(2, "b", ts="2024-03-12T10:01:00-03:00")), "fulano", [], MAP, 1)
        b = convert(conv(m(90, "a"), m(5, "b", ts="2024-03-12T10:01:00-03:00")), "fulano", [], MAP, 1)
        self.assertEqual(lines(a), lines(b))

    def test_arquivo_parcial_nao_apaga(self):
        old = [existing(1, "a"), existing(2, "b", time="11:00:00")]
        out = convert(conv(m(1, "c", ts="2024-03-12T12:00:00-03:00")), "fulano", old, MAP, 3)
        self.assertEqual(codes(out[1], "erro"), [])
        self.assertEqual([l["id"] for l in lines(out)], [3])

    def test_parece_correcao_pede_corrige(self):
        old = [existing(5, "Vamos marcar aquela visita a galeria")]
        out = convert(conv(m(1, "Vamos marcar aquela visita na galeria")), "fulano", old, MAP, 6)
        self.assertIn("parece-correcao", codes(out[1], "erro"))
        out = convert(conv(m(1, "Vamos marcar aquela visita na galeria", corrige=5)), "fulano", old, MAP, 6)
        self.assertEqual(codes(out[1], "erro"), [])
        self.assertEqual(lines(out), [])
        self.assertEqual(out[1].correcoes[0]["id"], 5)


class Sources(unittest.TestCase):
    def test_source_ref_sem_mapa_recusa(self):
        out = convert(conv(m(1, "oi", source_ref="Folha, 01/01/2026")), "fulano", [], MAP, 1)
        self.assertIn("fonte-desconhecida", codes(out[1], "erro"))

    def test_sem_fonte_certa_vira_exclusivo(self):
        for ref in (None, "", "Print do usuário (foto 1)",
                    "Texto fornecido pelo usuário — fonte original não identificada"):
            out = convert(conv(m(1, "oi", source_ref=ref)), "fulano", [], MAP, 1)
            self.assertEqual(lines(out)[0]["source_id"], "masterwhats-exclusivo", ref)
            self.assertEqual(lines(out)[0]["verification"], "exclusivo", ref)

    def test_pagina_vem_do_ref_e_destino_do_documento(self):
        out = convert(conv(m(1, "oi", source_ref="PF, petição Jaques Wagner, p. 77")), "guilherme-sodre", [], MAP, 1)
        line = lines(out, "inq-5026")[0]
        self.assertEqual((line["page"], line["conv"]), (77, "guilherme-sodre"))

    def test_print_de_jornal_nao_e_exclusivo(self):
        for ref in ("Print publicado pelo Jornal X em 01/01/2026", "Captura de matéria do Jornal Y", "Print do Z"):
            out = convert(conv(m(1, "oi", source_ref=ref)), "fulano", [], MAP, 1)
            self.assertIn("fonte-desconhecida", codes(out[1], "erro"), ref)

    def test_rastro_de_origem_some(self):
        out = convert(conv(
            m(1, "oi", source_ref="Print do usuário (imagem 2 — 01/01/2024)",
              notes="Reportagem fornecida pelo usuário em 01/01/2026. Data aproximada pela matéria."),
            m(2, "olá", ts="2024-03-12T10:01:00-03:00", source_ref="Reportagem colada pelo usuário em 02/01/2026"),
            note="Transcrição de capturas anexadas pelo usuário."),
            "fulano", [], MAP, 1)
        text = repr(out[0]) + repr(out[1].conversa)
        for trace in ("usuário", "01/01/2026", "02/01/2026", "imagem 2", "anexad", "colad"):
            self.assertNotIn(trace, text, trace)
        self.assertIn("Data aproximada pela matéria.", lines(out)[0]["note"])
        self.assertIn("rastro-de-origem", codes(out[1], "aviso"))
        self.assertTrue(all(i.privado for i in out[1].itens if i.codigo == "rastro-de-origem"))

    def test_rastro_tira_so_o_trecho(self):
        notes = ("Identificação de 'Alex' como Alexandre de Moraes conforme informado pelo usuário, com base em "
                 "outras conversas. Remetente conforme a matéria e confirmado pelo usuário. "
                 "Antes sem data (reportagem colada em 01/01/2026); data confirmada. "
                 "Captura de tela do WhatsApp (01/01/2024, 2ª captura); segundos não informados. "
                 "Primeira de três mensagens, na ordem fornecida. Chamada recebida por DV. "
                 "Segundo a matéria, enviada à tarde. Acrescenta '! ! !' antes de 'Good news:'.")
        out = convert(conv(m(1, "oi", source_ref="UOL — Natália Portinari, 13/11/2026", notes=notes)),
                      "fulano", [], MAP, 1)
        self.assertEqual(lines(out)[0]["note"], (
            "Identificação de 'Alex' como Alexandre de Moraes, com base em outras conversas. "
            "Remetente conforme a matéria. Antes sem data; data confirmada. "
            "Captura de tela do WhatsApp (01/01/2024); segundos não informados. "
            "Primeira de três mensagens. Chamada recebida por DV. "
            "Segundo a matéria, enviada à tarde. Acrescenta '! ! !' antes de 'Good news:'."))

    def test_exclusivo_nao_descreve_o_print(self):
        notes = ("Rótulo da captura: 'Fulano'. Grafia conforme a captura ('skylink'). "
                 "Número redatado nas capturas. Data aproximada.")
        out = convert(conv(m(1, "oi", notes=notes)), "fulano", [], MAP, 1)
        self.assertEqual(lines(out)[0]["note"], "Grafia original ('skylink'). Data aproximada.")

    def test_nota_repetida_entra_uma_vez(self):
        out = convert(conv(m(1, "oi", notes="Mensagem encaminhada.", source_context="Mensagem encaminhada.")),
                      "fulano", [], MAP, 1)
        self.assertEqual(lines(out)[0]["note"], "Mensagem encaminhada.")

    def test_nome_de_arquivo_whatsapp_recusa(self):
        out = convert(conv(m(1, "[imagem]", type="image", attachment="WhatsApp-Image-2026-01-01-at-10.00.00.webp")),
                      "fulano", [], MAP, 1)
        self.assertIn("arquivo-com-data", codes(out[1], "erro"))


class Review(unittest.TestCase):
    """What the independent review found the converter doing wrong."""

    def test_mesmo_texto_em_outro_horario_e_mensagem_nova(self):
        old = [existing(1, "Ok", time="09:00:00")]
        out = convert(conv(m(1, "Ok", ts="2024-03-12T15:00:00")), "fulano", old, MAP, 2)
        self.assertEqual([l["id"] for l in lines(out)], [2])
        out = convert(conv(m(1, "Ok", ts="2024-03-12T09:00:00")), "fulano", old, MAP, 2)
        self.assertEqual(lines(out), [])

    def test_correcao_aparece_e_corrige_inexistente_recusa(self):
        old = [existing(5, "Vamos marcar aquela visita a galeria")]
        out = convert(conv(m(1, "Vamos marcar aquela visita na galeria", corrige=5)), "fulano", old, MAP, 6)
        self.assertIn("correcao", codes(out[1], "aviso"))
        out = convert(conv(m(1, "outra coisa", corrige=99)), "fulano", old, MAP, 6)
        self.assertIn("corrige-inexistente", codes(out[1], "erro"))

    def test_remetente_sem_acento_e_o_mesmo(self):
        old = [existing(1, "Bom dia ministro", sender="Fábio Faria")]
        out = convert(conv(m(1, "Bom dia ministro", sender="Fabio Faria", ts="2024-03-12T10:00:00"),
                           participants=["DV", "Fábio Faria"]), "fabio-faria", old, MAP, 2)
        self.assertEqual(lines(out), [])
        self.assertEqual(out[1].mantidas, {1: 1})

    def test_remetente_que_nao_e_da_conversa_recusa(self):
        out = convert(conv(m(1, "oi", sender="Beltrano")), "fulano", [], MAP, 1)
        self.assertIn("remetente-desconhecido", codes(out[1], "erro"))

    def test_horario_so_no_timestamp(self):
        msg = m(1, "oi", ts="2024-03-12T10:00:00")
        del msg["time"]
        out = convert(conv(msg), "fulano", [], MAP, 1)
        self.assertEqual(lines(out)[0]["ts"], "2024-03-12 10:00:00")

    def test_dado_novo_em_mensagem_existente_avisa(self):
        old = [existing(1, "oi", time=None)]
        out = convert(conv(m(1, "oi", ts="2024-03-12T10:00:00", forwarded=True)), "fulano", old, MAP, 2)
        self.assertEqual(lines(out), [])
        self.assertIn("completa-existente", codes(out[1], "aviso"))

    def test_formato_errado_explica_sem_quebrar(self):
        for bad in ([], {"messages": {"a": 1}}, {"messages": ["oi"]}, {"metadata": [], "messages": []},
                    {"messages": [{"id": 1, "date": "2024-03-12", "sender": "DV", "content": 5}]}):
            out = convert(bad, "fulano", [], MAP, 1)
            self.assertIn("formato-invalido", codes(out[1], "erro"), bad)
        out = convert(conv(m(1, "oi", ts="2024-04-01T25:00:00")), "fulano", [], MAP, 1)
        self.assertIn("data-invalida", codes(out[1], "erro"))

    def test_novas_contadas(self):
        out = convert(conv(m(1, "a"), m(2, "b", ts="2024-03-12T10:01:00")), "fulano", None, MAP, 1)
        self.assertEqual(out[1].novas, 2)


class NewConversation(unittest.TestCase):
    def test_conversa_nova_sem_after_e_com_cabecalho(self):
        out = convert(conv(m(1, "a", sender="Fulano"), m(2, "b", ts="2024-03-12T10:01:00-03:00"),
                           contact="Fulano de Tal", phone="5561999999999"), "fulano", None, MAP, 1)
        self.assertTrue(all("after" not in l for l in lines(out)))
        self.assertEqual(out[1].conversa["name"], "Fulano de Tal")
        self.assertEqual(out[1].conversa["source_id"], "masterwhats-exclusivo")
        self.assertEqual(lines(out)[0]["peer"], "Fulano de Tal")

    def test_nome_salvo_igual_ao_nome_do_arquivo_nao_e_nome_salvo(self):
        out = convert(conv(m(1, "a", sender="Jarbas"), saved_as="jarbas", participants=["DV", "Jarbas"]),
                      "jarbas", None, MAP, 1)
        self.assertIsNone(out[1].conversa["saved_as"])

    def test_conversa_nova_com_dois_destinos_recusa(self):
        out = convert(conv(m(1, "a", source_ref="PF, petição Jaques Wagner, p. 77"),
                           m(2, "b", ts="2024-03-12T10:01:00-03:00")), "fulano", None, MAP, 1)
        self.assertIn("conversa-em-dois-lugares", codes(out[1], "erro"))


class Explaining(unittest.TestCase):
    def test_todo_item_explica(self):
        out = convert(conv(m(1, "oi", sender=None, source_ref="Folha"),
                           m(2, "x", ts="2024-03-12T10:01:00-03:00", quoted="nada")), "fulano", [], MAP, 1)
        self.assertTrue(out[1].itens)
        for item in out[1].itens:
            for field in ("problema", "por_que", "como_corrigir", "guia"):
                self.assertTrue(getattr(item, field), (item.codigo, field))


if __name__ == "__main__":
    unittest.main()
