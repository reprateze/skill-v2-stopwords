"""
requisitos.preparacao.stopwords — filtro por stopwords (teste da sugestão da gestora): tira, antes da IA, a fala
que não tem nenhuma palavra de conteúdo.

Stopword é palavra que sozinha não diz nada sobre o sistema ("de", "que", "né", "então", "tá", "bom dia").
Para cada fala: tira as stopwords (requisitos/texto/stopwords-pt.txt) e os nomes dos participantes; se não sobrar
nenhuma palavra, a fala é conversa vazia ("Tá ótimo.", "Oi, bom dia, Tatiane falando.") e sai da transcrição
enviada à IA. Sai a fala INTEIRA, nunca um pedaço: assim a citação literal e o resolvedor continuam iguais.

Proteções (a fala fica mesmo sem palavra de conteúdo):
  - número, negação ou <MARCADOR> (os mesmos padrões do ruido.py, de requisitos/texto);
  - pergunta ("E quem vê o quê?"): a resposta seguinte depende dela;
  - confirmação ou decisão ("Fechado.", "Combinado.", "Isso.", "Pode."): pode fechar o que a fala anterior propôs;
  - resposta a pergunta: "Tudo bem." logo depois de "Posso gravar?" é consentimento, não conversa vazia
    (achado no teste de 14/12/2026: o Gemini citou essa fala no escopo). Pergunta que já saiu como ruído
    ("tão me ouvindo?") não protege a resposta.

Uso sozinho, para ver o que sairia de uma transcrição já preparada:
  python -m requisitos.preparacao.stopwords saida/falas.json [--stopwords outra-lista.txt]
"""

import argparse
import json
import re
from pathlib import Path

from ..texto.palavras import LISTA_CORTE, NEGACAO, RE_MARCADOR, carregar, nomes_participantes, palavras, \
    palavras_conteudo

# Confirmação ou decisão: a fala fica mesmo sem conteúdo. Nenhuma destas palavras pode estar em stopwords-pt.txt
# (testes/test_stopwords.py confere), para a lista que corta não parecer dizer o contrário da proteção.
CONFIRMACAO = {"sim", "isso", "ok", "okay", "fechado", "fechada", "combinado", "combinada", "certo", "certa", "exato",
               "exata", "exatamente", "pode", "concordo", "correto", "decidido", "decidida", "confirmado",
               "confirmo", "positivo", "aprovado", "aprovo", "sempre", "fechou"}
PREFIXO = "só stopwords"  # todo motivo deste filtro começa assim (o limpeza.md e a contagem usam)


def protegida(texto: str, anterior: str = ""):
    """Motivo para a fala nunca sair pelo filtro de stopwords, ou None. anterior: a fala de antes, se ela ficou."""
    if re.search(r"\d", texto):
        return "número"
    if NEGACAO.search(texto):
        return "negação"
    if RE_MARCADOR.search(texto):
        return "marcador"
    if "?" in texto:
        return "pergunta"
    if any(w in CONFIRMACAO for w in palavras(texto)):
        return "confirmação ou decisão"
    if "?" in anterior:
        return "resposta a pergunta"
    return None


def motivo_stopwords(texto: str, stopwords, nomes=frozenset(), min_conteudo=1, anterior: str = ""):
    """Devolve o motivo se a fala tiver menos de min_conteudo palavras de conteúdo (e não estiver protegida);
    senão None (fica). Padrão 1: só sai a fala sem nenhuma palavra de conteúdo."""
    if not palavras(texto) or protegida(texto, anterior):
        return None
    n = len(palavras_conteudo(texto, stopwords, nomes))
    if n >= min_conteudo:
        return None
    return f"{PREFIXO} (nenhuma palavra de conteúdo)" if n == 0 else \
        f"{PREFIXO} ({n} palavra(s) de conteúdo, mínimo {min_conteudo})"


def anterior_valida(falas, i):
    """Texto da fala anterior, se ela não saiu como ruído (pergunta de logística não protege a resposta)."""
    return falas[i - 1]["texto"] if i and not falas[i - 1].get("ruido") else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("falas", help="falas.json gerado pela preparação")
    ap.add_argument("--stopwords", help=f"lista de stopwords (padrão: {LISTA_CORTE.name})")
    ap.add_argument("--min-conteudo", type=int, default=1,
                    help="palavras de conteúdo que a fala precisa ter para ficar (padrão: 1)")
    a = ap.parse_args()
    falas = json.loads(Path(a.falas).read_text(encoding="utf-8"))["falas"]
    sw = carregar(*filter(None, [a.stopwords]))
    nomes = nomes_participantes(b["falante"] for b in falas)
    sairiam = [b for i, b in enumerate(falas) if not b.get("ruido") and motivo_stopwords(
        b["texto"], sw, nomes, a.min_conteudo, anterior_valida(falas, i))]
    print(f"{len(sairiam)} fala(s) sairiam pelo filtro de stopwords ({len(sw)} stopwords na lista):")
    for b in sairiam:
        print(f"  {b['id']} | {b['texto']}")


if __name__ == "__main__":
    main()
