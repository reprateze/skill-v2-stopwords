#!/usr/bin/env python3
"""
testes/test_stopwords.py — testes automáticos do filtro de stopwords e do assunto novo.

Cada caso é uma regra que já foi decidida (a maioria veio de um erro achado nos testes de 14/12/2026). Mexeu numa lista
de stopwords ou numa proteção? Rode antes de commitar:

    python -m unittest discover -s testes -v

Sem dependências externas (unittest é da biblioteca padrão).
"""

import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from requisitos.conferencia import pontos_chave  # noqa: E402
from requisitos.preparacao.ruido import marcar_ruido  # noqa: E402
from requisitos.preparacao.stopwords import CONFIRMACAO, PREFIXO, motivo_stopwords  # noqa: E402
from requisitos.texto.palavras import (LISTA_ASSUNTO, LISTA_CORTE, NEGACAO, carregar,  # noqa: E402
                                       nomes_participantes, palavras_conteudo)

SW = carregar()


def fala(texto, falante="Fernanda Lima"):
    return {"id": "T-000", "falante": falante, "texto": texto}


def filtrar(*textos, stopwords=SW):
    """Roda o ruído + filtro numa conversa (lista de falas em ordem); devolve {texto: motivo ou ''}."""
    blocos = [fala(t) for t in textos]
    marcar_ruido(blocos, stopwords)
    return {b["texto"]: b["ruido"] for b in blocos}


def sai(motivo):
    return motivo.startswith(PREFIXO)


class FalaVaziaSai(unittest.TestCase):
    def test_elogio_solto(self):
        self.assertTrue(sai(filtrar("Tá ótimo.")["Tá ótimo."]))

    def test_cumprimento_com_nome_de_participante(self):
        blocos = [fala("Oi, bom dia, Tatiane falando.", "Tatiane Souza")]
        marcar_ruido(blocos, SW)
        self.assertTrue(sai(blocos[0]["ruido"]))

    def test_resposta_a_pergunta_de_logistica(self):
        # "Tão me ouvindo?" já sai como ruído (logística): não protege a resposta
        r = filtrar("Tão me ouvindo?", "Agora tá bom.")
        self.assertTrue(r["Tão me ouvindo?"])
        self.assertTrue(sai(r["Agora tá bom."]))


class FalaComSentidoFica(unittest.TestCase):
    def casos(self, *textos):
        for t in textos:
            with self.subTest(fala=t):
                self.assertIsNone(motivo_stopwords(t, SW))

    def test_confirmacao_ou_decisao(self):
        self.casos("Fechado.", "Certo.", "Combinado.", "Isso.", "Pode.", "Exatamente.", "Fechou.")

    def test_negacao(self):
        self.casos("Não.", "Nada.", "Nem pensar.", "Ninguém.")

    def test_numero_marcador_e_pergunta(self):
        self.casos("Às 8.", "A <EMPRESA_CLIENTE>.", "E aí?")

    def test_sigla_curta_e_conteudo(self):
        self.casos("Diego, do BI.", "Tá, então é por loja.")

    def test_resposta_a_pergunta(self):
        # 14/12/2026: "Tudo bem." respondia "posso gravar?" e o Gemini citou como consentimento
        r = filtrar("Posso gravar a reunião?", "Tudo bem.")
        self.assertEqual(r["Tudo bem."], "")


class SemStopwordsIgualAoV2(unittest.TestCase):
    def test_desligado_nao_tira_fala_vazia(self):
        self.assertEqual(filtrar("Tá ótimo.", stopwords=None)["Tá ótimo."], "")


class ListasCoerentes(unittest.TestCase):
    def test_lista_que_corta_nao_tem_confirmacao(self):
        self.assertEqual(sorted(SW & CONFIRMACAO), [])

    def test_lista_que_corta_nao_tem_negacao_nem_numero(self):
        self.assertEqual(sorted(w for w in SW if NEGACAO.fullmatch(w) or any(c.isdigit() for c in w)), [])

    def test_carregar_junta_as_listas(self):
        juntas = carregar(LISTA_CORTE, LISTA_ASSUNTO)
        self.assertTrue(SW < juntas and carregar(LISTA_ASSUNTO) < juntas)


class PalavrasDeConteudo(unittest.TestCase):
    def test_filtro_aceita_sigla_e_assunto_novo_nao(self):
        self.assertEqual(palavras_conteudo("o BI", SW), ["bi"])
        self.assertEqual(palavras_conteudo("o BI e 2024", SW, minimo_letras=3, sem_numeros=True), [])

    def test_nomes_participantes(self):
        self.assertEqual(nomes_participantes(["Fernanda Lima", None]), {"fernanda", "lima"})


class AssuntoNovo(unittest.TestCase):
    """A fala sobre assunto que a extração não tem vem antes da fala só com verbos genéricos."""

    TRANSCRICAO = (
        "[T-001] [00:00:00] Gerente: A ruptura conta o estoque disponível por loja.\n\n"
        "[T-002] [00:01:00] Analista: Eu queria entender e começar falando um pouco de como a gente vai montar.\n\n"
        "[T-003] [00:02:00] Gerente: No Sul a gente tem muito produto vencido na prateleira, não dá pra vender.\n")
    EXTRACAO = {"requisitos": [{"descricao": "Ruptura considera o estoque disponível por loja.",
                                "evidencias": [{"id": "T-001"}]}]}

    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())
        self.transcricao = self.pasta / "transcricao.md"
        self.transcricao.write_text(self.TRANSCRICAO, encoding="utf-8")

    def test_assunto_novo_vem_primeiro(self):
        novos = pontos_chave.assuntos_novos(self.transcricao, self.EXTRACAO)
        self.assertEqual(novos[0][1], "T-003")
        self.assertIn("prateleira", novos[0][5])

    def test_recorte_marca_e_desliga(self):
        com = self.pasta / "com.md"
        sem = self.pasta / "sem.md"
        pontos_chave.recorte(self.transcricao, self.EXTRACAO, com, True)
        pontos_chave.recorte(self.transcricao, self.EXTRACAO, sem, False)
        self.assertIn("assunto novo", com.read_text(encoding="utf-8"))
        self.assertNotIn("assunto novo", sem.read_text(encoding="utf-8"))


class NegacaoPorStopwords(unittest.TestCase):
    """14/12/2026: o sinal de negação só via "não pode", "não vai"...; o T-247 da Força de Vendas ("Isso não estava na
    proposta?", item I10 que a extração esqueceu) ficava fora do recorte da etapa 2. Usa as duas listas: a que corta não
    tem "isso", "pode" (confirmação), que depois de um "não" não dizem nada."""

    SW2 = carregar(LISTA_CORTE, LISTA_ASSUNTO)

    def test_nao_seguido_de_conteudo_e_negacao(self):
        for t in ("Isso não estava na proposta?", "Vendedor não gosta de gastar plano.",
                  "Ele conta como estoque, mas não dá pra vender."):
            with self.subTest(fala=t):
                self.assertIn("negação", pontos_chave.sinais(t, self.SW2))

    def test_nao_seguido_so_de_stopword_nao_e(self):
        for t in ("Eu não sei se isso já existe hoje.", "Não, tá bom, pode seguir assim.",
                  "Não, Fernanda, pode ser."):
            with self.subTest(fala=t):
                self.assertNotIn("negação", pontos_chave.sinais(t, self.SW2, nomes_participantes(["Fernanda Lima"])))

    def test_sem_stopwords_e_a_lista_fixa_do_v2(self):
        self.assertNotIn("negação", pontos_chave.sinais("Isso não estava na proposta?"))
        self.assertIn("negação", pontos_chave.sinais("O vendedor não pode ver a margem."))


if __name__ == "__main__":
    unittest.main()
