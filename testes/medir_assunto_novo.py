#!/usr/bin/env python3
"""
testes/medir_assunto_novo.py — mede o "assunto novo" (pontos_chave.py) contra os gabaritos.

Pergunta: o item que a extração da etapa 1 esqueceu por inteiro aparece no topo da lista de assunto novo? E quanto o
recorte-chave da etapa 2 cresce com as stopwords (assunto novo e negação por stopwords), e quantas falas do gabarito
ele passa a ter?

Extrações usadas (respostas reais do Gemini):
  Ruptura          demo/gravadas/etapa-1.txt (roda a preparação, a anonimização da demo e a etapa 1)
  Força de Vendas  testes/forca-de-vendas/extracao-gemini-a1.json (rodada A1, mesma numeração de falas)

Uso (na raiz do projeto):  python testes/medir_assunto_novo.py
Sem dependências externas.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "testes"))
import requisitos.conferencia.pontos_chave as pc  # noqa: E402
from medir_stopwords import itens_gabarito  # noqa: E402

RE_ID = re.compile(r"^\[(T-\d{3,4})\]", re.M)


def fluxo(args, pasta):
    subprocess.run([sys.executable, "-m", "requisitos"] + args + ["--pasta", str(pasta)], cwd=RAIZ, check=True,
                   capture_output=True)


def ruptura(tmp: Path):
    p = tmp / "ruptura"
    fluxo(["0", str(RAIZ / "testes/reuniao-ruptura/reuniao-ruptura.txt"), "--nome", "Ruptura"], p)
    shutil.copy(RAIZ / "demo/participantes.md", p / "participantes.md")
    shutil.copy(RAIZ / "demo/sigilosos.txt", p / "sigilosos.txt")
    fluxo(["anonimizar"], p)
    fluxo(["1", str(RAIZ / "demo/gravadas/etapa-1.txt")], p)
    return p / "saida/transcricao.md", json.loads((p / "etapa-1.json").read_text(encoding="utf-8")), \
        RAIZ / "testes/reuniao-ruptura/GABARITO.md"


def forca_de_vendas(tmp: Path):
    p = tmp / "fdv"
    fluxo(["0", str(RAIZ / "testes/forca-de-vendas/forca-de-vendas.txt"), "--nome", "FdV"], p)
    ext = json.loads((RAIZ / "testes/forca-de-vendas/extracao-gemini-a1.json").read_text(encoding="utf-8"))
    return p / "saida/transcricao.md", ext, RAIZ / "testes/forca-de-vendas/GABARITO.md"


def ids_recorte(transcricao, dados, arquivo, com_novo=True):
    pc.recorte(transcricao, dados, arquivo, com_novo)
    texto = arquivo.read_text(encoding="utf-8")
    return set(RE_ID.findall(texto))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for nome, preparar in (("Ruptura", ruptura), ("Força de Vendas", forca_de_vendas)):
            transcricao, dados, gab = preparar(tmp)
            falas = {m.group(1): m.group(0) for m in pc.RE_BLOCO.finditer(transcricao.read_text(encoding="utf-8"))}
            total = sum(map(len, falas.values()))
            conteudo = {}
            for fala, itens in itens_gabarito(gab).items():
                for item, linha in itens.items():
                    if not item.startswith("A") and fala in falas:
                        conteudo.setdefault(item, set()).add(fala)
            citados = set(pc.RE_ID.findall(json.dumps(dados, ensure_ascii=False)))
            esquecidos = {i: f for i, f in conteudo.items() if not f & citados}
            gfalas = set().union(*conteudo.values())
            novos = pc.assuntos_novos(transcricao, dados)
            pos = {n[1]: i + 1 for i, n in enumerate(novos)}
            print(f"\n== {nome}: {len(novos)} fala(s) com assunto novo selecionadas")
            for i, b, _, _, _, palavras in novos[:5]:
                print(f"   {b}: {', '.join(palavras[:5])}")
            for item, ff in sorted(esquecidos.items()):
                print(f"   item esquecido pela extração {item}: " + ", ".join(
                    f"{x} na posição {pos[x]}" if x in pos else f"{x} fora da lista" for x in sorted(ff)))
            for rot, com in (("recorte sem stopwords (skill-v2)", False),
                             ("recorte com stopwords (assunto novo e negação)", True)):
                ids = ids_recorte(transcricao, dados, tmp / f"recorte-{com}.md", com)
                pct = 100 * sum(len(falas[x]) for x in ids if x in falas) / total
                print(f"   {rot}: {len(ids)} falas, {pct:.0f}% do texto; falas do gabarito fora: {len(gfalas - ids)}")


if __name__ == "__main__":
    main()
