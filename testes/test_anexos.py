"""
testes/test_anexos.py — roteiro e glossário da pasta passam pela anonimização antes de ir para a IA.

Rode da raiz do projeto:  python -m unittest discover -s testes -v

Origem (18/12/2026): o fluxo copiava roteiro.* e glossario.* para enviar/ do jeito que estavam, sem anonimizar.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from requisitos.preparacao.anonimizacao import (anexos_anonimizados, aviso_sem_rotulo, ler_sigilosos,  # noqa: E402
                                                 montar_regras, termos_glossario)

RAIZ = Path(__file__).resolve().parents[1]
REGRAS = montar_regras({"Ana Souza": "Analista de Dados"}, [("Hospital Vida", "<SIGILOSO_01>")])[0]
TABELA = "| Termo certo | Como pode aparecer na transcrição | O que é |\n|---|---|---|\n"


class Glossario(unittest.TestCase):
    def pasta(self, **arquivos):
        t = Path(tempfile.mkdtemp())
        (t / "saida").mkdir()
        for nome, texto in arquivos.items():
            (t / nome.replace("_", ".")).write_text(texto, encoding="utf-8")
        return t

    def test_termo_preenchido_vai_anonimizado(self):
        t = self.pasta(glossario_md=TABELA + "| Apelis | apeliz | sistema do Hospital Vida |\n| [SEPS] | seps | ? |\n")
        msgs = anexos_anonimizados(t, REGRAS)
        g = (t / "saida" / "glossario.md").read_text(encoding="utf-8")
        self.assertIn("| Apelis | apeliz | sistema do <SIGILOSO_01> |", g)
        self.assertNotIn("Hospital Vida", g)
        self.assertNotIn("SEPS", g)                       # a confirmar: não vai
        self.assertTrue(any("1 termo(s)" in m for m in msgs))

    def test_glossario_sem_termo_nao_vai(self):
        t = self.pasta(glossario_md=TABELA + "| [SEPS] | seps | ? |\n")
        msgs = anexos_anonimizados(t, REGRAS)
        self.assertFalse((t / "saida" / "glossario.md").exists())
        self.assertTrue(any("sem nenhum termo" in m for m in msgs))

    def test_sem_glossario_nada_muda(self):
        t = self.pasta()
        anexos_anonimizados(t, REGRAS)
        self.assertFalse((t / "saida" / "glossario.md").exists())

    def test_roteiro_anonimizado_e_docx_nao_vai(self):
        t = self.pasta(roteiro_md="P1. Como a Ana Souza calcula hoje?", roteiro_docx="binário")
        msgs = anexos_anonimizados(t, REGRAS)
        r = (t / "saida" / "roteiro.md").read_text(encoding="utf-8")
        self.assertNotIn("Ana Souza", r)
        self.assertTrue(any("roteiro.docx não vai" in m for m in msgs))

    def test_glossario_do_projeto_tem_termos_e_a_confirmar_fica_fora(self):
        termos = termos_glossario((RAIZ / "glossario.md").read_text(encoding="utf-8"))
        self.assertTrue(any(t.startswith("| Apelis |") for t in termos))
        self.assertTrue(any(t.startswith("| Sepse |") for t in termos))
        self.assertFalse(any(t.startswith("| [") for t in termos))


class SigilosoSemRotulo(unittest.TestCase):
    def test_avisa_termo_sem_rotulo_e_cala_com_rotulo(self):
        with tempfile.TemporaryDirectory() as t:
            arq = Path(t) / "sigilosos.txt"
            arq.write_text("Hospital Vida => EMPRESA_CLIENTE\nSistema X\n", encoding="utf-8")
            avisos = aviso_sem_rotulo(ler_sigilosos(arq))
            self.assertEqual(len(avisos), 1)
            self.assertIn("Sistema X -> <SIGILOSO_01>", avisos[0])
            self.assertNotIn("Hospital Vida", avisos[0])
            arq.write_text("Hospital Vida => EMPRESA_CLIENTE\n", encoding="utf-8")
            self.assertEqual(aviso_sem_rotulo(ler_sigilosos(arq)), [])


if __name__ == "__main__":
    unittest.main()
