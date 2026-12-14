"""
requisitos.texto.palavras — palavras de uma fala: o que é palavra, marcador, negação e conteúdo.

Fica fora de preparacao/ e conferencia/ porque as duas fases usam (o filtro de stopwords e o ruído na preparação,
o assunto novo na conferência) e precisam enxergar as palavras do mesmo jeito.

Listas (uma ou mais palavras por linha, '#' é comentário):
  stopwords-pt.txt          palavras que sozinhas não dizem nada; decidem se uma fala é vazia (CORTA fala)
  stopwords-assunto-pt.txt  verbos e palavras genéricas; só deixam de contar como assunto novo (NUNCA corta)
"""

import re
from pathlib import Path

PASTA = Path(__file__).resolve().parent
LISTA_CORTE = PASTA / "stopwords-pt.txt"
LISTA_ASSUNTO = PASTA / "stopwords-assunto-pt.txt"

RE_PALAVRA = re.compile(r"[\wÀ-ÿ]+")
RE_MARCADOR = re.compile(r"<([A-Z][A-Z0-9_]*)>")  # termo trocado na anonimização, ex.: <EMPRESA_CLIENTE>
NEGACAO = re.compile(r"\b(não|nao|nunca|nenhum|nenhuma|jamais|nada|nem|ninguém)\b", re.I)


def carregar(*caminhos):
    """Junta as listas pedidas (padrão: só a que corta) num conjunto em minúsculas."""
    palavras = set()
    for caminho in caminhos or (LISTA_CORTE,):
        for linha in Path(caminho).read_text(encoding="utf-8").splitlines():
            palavras.update(w.lower() for w in linha.split("#")[0].split())
    return frozenset(palavras)


def palavras(texto: str):
    return RE_PALAVRA.findall(texto.lower())


def nomes_participantes(falantes):
    """Palavras dos nomes de quem fala ("Fernanda Lima" -> fernanda, lima): não contam como conteúdo."""
    return frozenset(w for f in falantes for w in palavras(f or ""))


def palavras_conteudo(texto: str, stopwords, nomes=frozenset(), minimo_letras=1, sem_numeros=False):
    """Palavras que sobram depois de tirar stopwords e nomes.
    O filtro de stopwords usa o padrão (qualquer tamanho: "BI" e "TI" são conteúdo; número já protege a fala).
    O assunto novo usa minimo_letras=3 e sem_numeros=True: sigla curta e número solto não indicam assunto."""
    return [w for w in palavras(texto) if w not in stopwords and w not in nomes
            and len(w) >= minimo_letras and not (sem_numeros and w.isdigit())]
