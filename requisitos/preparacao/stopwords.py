"""
requisitos.preparacao.stopwords — filtro por stopwords (teste da sugestão da gestora): tira, antes da IA, a fala
que não tem nenhuma palavra de conteúdo.

Stopword é palavra que sozinha não diz nada sobre o sistema ("de", "que", "né", "então", "tá", "bom dia").
Para cada fala: tira as stopwords (lista em stopwords-pt.txt) e os nomes dos participantes; se não sobrar
nenhuma palavra, a fala é conversa vazia ("Tá ótimo.", "Oi, bom dia, Tatiane falando.") e sai da transcrição
enviada à IA. Sai a fala INTEIRA, nunca um pedaço: assim a citação literal e o resolvedor continuam iguais.

Proteções (a fala fica mesmo sem palavra de conteúdo):
  - número, negação ou <MARCADOR> (as mesmas do ruido.py);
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

from .leitura import RE_MARCADOR

LISTA_PADRAO = Path(__file__).with_name("stopwords-pt.txt")
LISTA_ASSUNTO = Path(__file__).with_name("stopwords-assunto-pt.txt")  # só para ordenar assunto novo, nunca corta
RE_PALAVRA = re.compile(r"[\wÀ-ÿ]+")
# Igual à do ruido.py, mais "ninguém" (não dá para importar de lá: o ruido.py importa este módulo).
NEGACAO = re.compile(r"\b(não|nao|nunca|nenhum|nenhuma|jamais|nada|nem|ninguém)\b", re.I)
CONFIRMACAO = {"sim", "isso", "ok", "okay", "fechado", "fechada", "combinado", "combinada", "certo", "certa", "exato",
               "exata", "exatamente", "pode", "concordo", "correto", "decidido", "decidida", "confirmado",
               "confirmo", "positivo", "aprovado", "aprovo", "sempre", "fechou"}
PREFIXO = "só stopwords"  # todo motivo deste filtro começa assim (o limpeza.md e a contagem usam)


def carregar(caminho=None):
    """Lê a lista: uma ou mais palavras por linha, '#' é comentário. Devolve um conjunto em minúsculas."""
    texto = Path(caminho or LISTA_PADRAO).read_text(encoding="utf-8")
    return frozenset(w.lower() for linha in texto.splitlines() for w in linha.split("#")[0].split())


def conteudo(texto: str, stopwords, nomes=frozenset()):
    """Palavras que sobram depois de tirar as stopwords e os nomes dos participantes."""
    return [w for w in RE_PALAVRA.findall(texto.lower()) if w not in stopwords and w not in nomes]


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
    if any(w in CONFIRMACAO for w in RE_PALAVRA.findall(texto.lower())):
        return "confirmação ou decisão"
    if "?" in anterior:
        return "resposta a pergunta"
    return None


def motivo_stopwords(texto: str, stopwords, nomes=frozenset(), min_conteudo=1, anterior: str = ""):
    """Devolve o motivo se a fala tiver menos de min_conteudo palavras de conteúdo (e não estiver protegida);
    senão None (fica). Padrão 1: só sai a fala sem nenhuma palavra de conteúdo."""
    if not RE_PALAVRA.search(texto) or protegida(texto, anterior):
        return None
    n = len(conteudo(texto, stopwords, nomes))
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
    ap.add_argument("--stopwords", help=f"lista de stopwords (padrão: {LISTA_PADRAO.name})")
    ap.add_argument("--min-conteudo", type=int, default=1,
                    help="palavras de conteúdo que a fala precisa ter para ficar (padrão: 1)")
    a = ap.parse_args()
    falas = json.loads(Path(a.falas).read_text(encoding="utf-8"))["falas"]
    sw = carregar(a.stopwords)
    nomes = frozenset(w for b in falas for w in RE_PALAVRA.findall((b["falante"] or "").lower()))
    sairiam = [b for i, b in enumerate(falas) if not b.get("ruido") and motivo_stopwords(
        b["texto"], sw, nomes, a.min_conteudo, anterior_valida(falas, i))]
    print(f"{len(sairiam)} fala(s) sairiam pelo filtro de stopwords ({len(sw)} stopwords na lista):")
    for b in sairiam:
        print(f"  {b['id']} | {b['texto']}")


if __name__ == "__main__":
    main()
