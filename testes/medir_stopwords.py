#!/usr/bin/env python3
"""
testes/medir_stopwords.py — mede o filtro de stopwords contra os gabaritos das reuniões de teste.

Para cada reunião de testes/ e cada --min-conteudo pedido: roda a preparação SEM o filtro (igual ao skill-v2), vê
quais falas o filtro tiraria a mais e se alguma delas é citada no GABARITO.md (regra, pendência, "manter"...).
Fala citada só no item de remoção do gabarito (ex.: "Remover a logística de abertura") não conta como perda.
Gera a tabela "Medição contra os gabaritos" do README.

Uso (na raiz do projeto):  python testes/medir_stopwords.py [--min-conteudo 1 2 3] [--detalhe]
Sem dependências externas.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from requisitos.preparacao.stopwords import anterior_valida, motivo_stopwords  # noqa: E402
from requisitos.texto.palavras import carregar, nomes_participantes  # noqa: E402

REUNIOES = ["reuniao-ruptura", "forca-de-vendas"]


def itens_gabarito(caminho: Path):
    """{fala: {item: texto da linha}} das tabelas do gabarito, expandindo 'T-020 a T-025'."""
    itens = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        if not linha.startswith("| ") or linha.startswith("| #"):
            continue
        item = linha.split("|")[1].strip()
        for a, b in re.findall(r"T-(\d{3,4})(?:\s*a\s*T-(\d{3,4}))?", linha):
            for n in range(int(a), int(b or a) + 1):
                itens.setdefault(f"T-{n:03d}", {})[item] = linha
    return itens


def perda(itens):
    """Itens que pedem para a fala ficar (tudo, menos as linhas que mandam remover)."""
    return sorted(i for i, linha in itens.items() if not re.search(r"\|\s*Remover\b", linha))


def preparar(reuniao: str, pasta: Path):
    subprocess.run([sys.executable, "-m", "requisitos.preparacao.transcricao", str(RAIZ / "testes" / reuniao /
                    f"{reuniao}.txt"), "--saida", str(pasta), "--sem-stopwords"], cwd=RAIZ, check=True,
                   capture_output=True)
    return json.loads((pasta / "falas.json").read_text(encoding="utf-8"))["falas"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min-conteudo", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--detalhe", action="store_true", help="lista cada fala que sairia")
    a = ap.parse_args()
    sw = carregar()
    with tempfile.TemporaryDirectory() as tmp:
        base = {r: preparar(r, Path(tmp) / r) for r in REUNIOES}
    print("| --min-conteudo | " + " | ".join(REUNIOES) + " | itens do gabarito perdidos |")
    print("|---|" + "---|" * len(REUNIOES) + "---|")
    for m in a.min_conteudo:
        colunas, perdidos, detalhe = [], [], []
        for r, falas in base.items():
            mantidas = [b for b in falas if not b["ruido"]]
            nomes = nomes_participantes(b["falante"] for b in falas)
            sai = [b for i, b in enumerate(falas) if not b["ruido"]
                   and motivo_stopwords(b["texto"], sw, nomes, m, anterior_valida(falas, i))]
            gab = itens_gabarito(RAIZ / "testes" / r / "GABARITO.md")
            total = sum(len(b["texto"]) for b in mantidas) or 1
            colunas.append(f"{len(sai)} de {len(mantidas)} falas, "
                           f"{100 * sum(len(b['texto']) for b in sai) / total:.1f}% do texto")
            for b in sai:
                p = perda(gab.get(b["id"], {}))
                perdidos += [f"{r}:{i}" for i in p]
                detalhe.append(f"  {r} {b['id']} | {b['texto']}" + (f"   <<< perde {', '.join(p)}" if p else ""))
        print(f"| {m} | " + " | ".join(colunas) + f" | {', '.join(dict.fromkeys(perdidos)) or 'nenhum'} |")
        if a.detalhe:
            print("\n".join(detalhe))


if __name__ == "__main__":
    main()
