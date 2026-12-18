"""
testes/test_documento.py — o documento gerado não perde texto ao ser renderizado e avisa o que a revisão apontou.

Rode da raiz do projeto:  python -m unittest discover -s testes -v

Origem (18/12/2026, validação dos testes com a skill de User Story):
  - "bucket/<indicador>/<ano>/" virou "bucket///": quem renderiza Markdown lê <indicador> como tag HTML e some com ele;
  - o Anexo E só apontava e o corpo seguia igual: a etapa seguinte usou itens com apontamento sem saber.
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from requisitos.documento.gerador import montar, seguro  # noqa: E402
from requisitos.preparacao.anonimizacao import restaurar  # noqa: E402

TAG_SOLTA = re.compile(r"(?<!`)<[A-Za-z_][\w\-]*>(?!`)")
DADOS = {"reuniao": "Teste", "requisitos": [
    {"id": "RF-01", "tipo": "RF", "topico": "Dias", "descricao": "tratamento - liberação", "status": "Definida",
     "evidencias": [{"id": "T-001"}]},
    {"id": "RNF-01", "tipo": "RNF", "categoria": "Origem e camadas", "status": "Definida",
     "descricao": "Gravar em gs://bucket/<indicador>/<ano>/arquivo.csv", "evidencias": [{"id": "T-002"}]}],
    "criterios_aceite": [{"requisito": "RF-01", "cenario": "x", "dado": "a", "quando": "b", "entao": "c",
                          "evidencias": [{"id": "T-001"}]}]}
FALAS = "[T-001] [00:01] Ana: fala\n[T-002] [00:02] <PESSOA_1>: liga no <PHONE_NUMBER>\n"


class SemTagSolta(unittest.TestCase):
    def test_caminho_com_placeholder_fica_entre_crases(self):
        md = montar(DADOS, transcricao=FALAS)
        self.assertIn("gs://bucket/`<indicador>`/`<ano>`/arquivo.csv", md)
        self.assertEqual(TAG_SOLTA.findall(md), [])

    def test_o_que_ja_esta_em_crase_nao_muda(self):
        self.assertEqual(seguro("use `<x>` e <y>"), "use `<x>` e `<y>`")
        self.assertEqual(seguro("meta < 3% e a > b"), "meta < 3% e a > b")

    def test_nomes_reais_saem_sem_crase(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "privado").mkdir()
            (t / "privado" / "mapa.json").write_text(json.dumps({"termos": {"Ana Souza": "<PESSOA_1>"}}))
            arq = t / "doc.md"
            arq.write_text(seguro("Quem: <PESSOA_1>."), encoding="utf-8")
            self.assertEqual(restaurar(t, arq).read_text(encoding="utf-8"), "Quem: Ana Souza.")


class AvisoDaRevisao(unittest.TestCase):
    def test_item_apontado_fica_marcado_no_corpo(self):
        d = dict(DADOS, apontamentos_revisao=[{"tipo": "Valor", "item": "RNF-01", "descricao": "d", "evidencias": []},
                                              {"tipo": "Valor", "item": "CA-01", "descricao": "d", "evidencias": []}])
        md = montar(d, transcricao=FALAS)
        self.assertIn("ainda não foram aplicados", md)
        self.assertIn("RNF-01 ⚠ ver Anexo E", md)
        self.assertIn("CA01 ⚠ ver Anexo E", md)
        self.assertNotIn("RN01 (RF-01) ⚠", md)

    def test_sem_apontamento_nao_tem_aviso(self):
        md = montar(dict(DADOS, apontamentos_revisao=[]), transcricao=FALAS)
        self.assertNotIn("⚠", md)


if __name__ == "__main__":
    unittest.main()
