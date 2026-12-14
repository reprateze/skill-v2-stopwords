#!/usr/bin/env python3
"""
requisitos.conferencia.pontos_chave — rede de segurança para o analista: falas importantes que nenhum item citou.

A IA lê a reunião uma vez. Para não depender só dela, este script procura, sem IA, as falas com número,
prazo/data, negação forte ou decisão que NENHUM item do requisitos.json usou como evidência, e grava a lista
em falas-sem-citacao.md, das mais fortes (mais sinais, negação e número primeiro) para as mais fracas. O analista passa
os olhos nela antes de aprovar o documento. Não volta para a IA: é revisão humana, sem conversa extra.

Assunto novo (versão de teste com stopwords): tirando as stopwords, a fala tem palavras de conteúdo que não aparecem
em nenhum lugar da extração. É o jeito de achar o que a extração esqueceu por inteiro, que nem sempre tem número ou
negação (ex.: "no Sul a gente tem muito problema de produto vencido na prateleira"). Entram as mais novas
(no mínimo 5, ou 10% das falas não citadas), no recorte e numa seção própria do falas-sem-citacao.md.

Com --recorte, monta também o recorte-chave (usado no fluxo de etapas separadas): só as falas que a extração
citou e as falas importantes que ela não citou, no mesmo formato da transcrição. A etapa de consolidação recebe
o recorte no lugar da reunião inteira.

Uso:  python -m requisitos.conferencia.pontos_chave --transcricao saida/transcricao.md --json requisitos.json [--saida falas-sem-citacao.md]
      python -m requisitos.conferencia.pontos_chave --transcricao saida/transcricao.md --json etapa-1.json --recorte recorte-chave.md
Sem dependências externas.
"""

import argparse
import json
import re
from pathlib import Path

from requisitos.preparacao.stopwords import LISTA_ASSUNTO, RE_PALAVRA, carregar

RE_BLOCO = re.compile(r"^\[(T-\d{3,4})\](?: \[([^\]]*)\])? ([^:\n]+): (.*)$", re.M)
RE_ID = re.compile(r"\bT-\d{3,4}\b")

NUM = (r"dois|duas|três|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|treze|quatorze|catorze|quinze|dezesseis|"
       r"dezessete|dezoito|dezenove|vinte|trinta|quarenta|cinquenta|sessenta|setenta|oitenta|noventa|cem|cento|"
       r"duzent\w+|trezent\w+|quatrocent\w+|quinhent\w+|mil|milhão|milhões|metade|dobro")
SINAIS = {
    "número": re.compile(rf"\d|\b({NUM})\b|por cento|%", re.I),
    "prazo/data": re.compile(
        r"\baté (o |a )?(dia|segunda|terça|quarta|quinta|sexta|sábado|domingo|amanhã|fim|final)|"
        r"\b(segunda|terça|quarta|quinta|sexta)(-feira)?\b|\bsemana\b|\bmês\b|\bhoras?\b|\bminutos?\b|"
        r"\b(janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b|\bprazo",
        re.I),
    "negação": re.compile(r"\b(nunca|jamais|proibid\w*|nenhum\w*|nem)\b|"
                          r"\bnão (pode|vai|deve|tem|precisa|entra|quero|aceita|bloqueia|mostra)\b", re.I),
    "decisão": re.compile(r"\b(fechado|combinado|decidid\w*|registr\w+|pendência|fase dois|fase 2|mvp|"
                          r"fica (como|pra|para|registrado|assim|definido)|entra no|sai do|obrigatóri\w*|sempre)\b",
                          re.I),
}
MIN_CARACTERES = 20  # "Fechado." sozinho não diz o quê: o assunto está na fala vizinha
LIMITE = 40          # a lista mostra as mais fortes; o total aparece no topo
PESO = {"negação": 3, "número": 3, "prazo/data": 2, "decisão": 2}
NOVO = "assunto novo"
MIN_NOVAS = 5        # assuntos novos: pelo menos 5 falas...
FRACAO_NOVAS = 10    # ...ou 10% das falas não citadas, o que for maior
CHAVES_SEM_TEXTO = {"id", "horario", "evidencias"}


def radical(w):
    return w[:6]  # radical simples: "prateleira" e "prateleiras" contam como a mesma palavra


def palavras_conteudo(texto, stopwords):
    """Palavras que dizem algo: sem stopwords, com 3 letras ou mais, sem números soltos."""
    return [w for w in RE_PALAVRA.findall(texto.lower()) if w not in stopwords and len(w) >= 3 and not w.isdigit()]


def vocabulario(dados, stopwords):
    """Radicais de tudo o que a extração escreveu (sem IDs e horários)."""
    textos = []

    def andar(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k not in CHAVES_SEM_TEXTO:
                    andar(v)
        elif isinstance(o, list):
            for v in o:
                andar(v)
        elif isinstance(o, str):
            textos.append(o)
    andar(dados)
    return {radical(w) for w in palavras_conteudo(" ".join(textos), stopwords)}


def assuntos_novos(transcricao: Path, dados: dict, stopwords=None):
    """Falas não citadas com mais palavras de conteúdo fora do vocabulário da extração, das mais novas para as menos.
    Devolve [(n_novas, id, hora, falante, fala, [palavras novas])]."""
    stopwords = (carregar() | carregar(LISTA_ASSUNTO)) if stopwords is None else stopwords
    citados = set(RE_ID.findall(json.dumps(dados, ensure_ascii=False)))
    conhecido = vocabulario(dados, stopwords)
    falas = list(RE_BLOCO.finditer(transcricao.read_text(encoding="utf-8")))
    nomes = {w for m in falas for w in RE_PALAVRA.findall(m.group(3).lower())}  # todos os participantes
    cand = []
    for m in falas:
        bid, hora, falante, fala = m.groups()
        if bid in citados or len(fala) < MIN_CARACTERES:
            continue
        novas = [w for w in palavras_conteudo(fala, stopwords) if radical(w) not in conhecido and w not in nomes]
        if novas:
            cand.append((len(novas), bid, hora or "", falante, fala, list(dict.fromkeys(novas))))
    total_nao_citadas = sum(1 for m in falas if m.group(1) not in citados and len(m.group(4)) >= MIN_CARACTERES)
    cand.sort(key=lambda c: (-c[0], int(c[1].split("-")[1])))
    return cand[:max(MIN_NOVAS, total_nao_citadas * FRACAO_NOVAS // 100)]


def sinais(fala):
    return [nome for nome, rx in SINAIS.items() if rx.search(fala)]


def nao_citadas(transcricao: Path, dados: dict):
    citados = set(RE_ID.findall(json.dumps(dados, ensure_ascii=False)))
    pontos = []
    for m in RE_BLOCO.finditer(transcricao.read_text(encoding="utf-8")):
        bid, hora, falante, fala = m.groups()
        if bid in citados or len(fala) < MIN_CARACTERES:
            continue
        s = sinais(fala)
        if s:
            pontos.append((sum(PESO[x] for x in s), bid, hora or "", falante, fala, s))
    pontos.sort(key=lambda p: (-p[0], int(p[1].split("-")[1])))
    return pontos


def recorte(transcricao: Path, dados: dict, saida: Path, com_novo=True):
    """Falas citadas pela extração + falas com sinal que ela não citou, na ordem da reunião.
    (Testado com a fala anterior e a seguinte de cada uma como contexto: o recorte virou 97% da reunião de teste.)"""
    texto = transcricao.read_text(encoding="utf-8")
    falas = list(RE_BLOCO.finditer(texto))
    citados = set(RE_ID.findall(json.dumps(dados, ensure_ascii=False)))
    sinal = {p[1]: p[5] for p in nao_citadas(transcricao, dados)}
    for p in assuntos_novos(transcricao, dados) if com_novo else []:
        sinal.setdefault(p[1], []).append(NOVO)
    linhas, cont, chars = [], {"citada": 0, "não citada": 0}, 0
    for i, m in enumerate(falas):
        bid = m.group(1)
        if bid in citados:
            linhas.append(m.group(0))
            cont["citada"] += 1
        elif bid in sinal:
            linhas.append(m.group(0) + f"  <!-- não citada: {', '.join(sinal[bid])} -->")
            cont["não citada"] += 1
        else:
            continue
        chars += len(m.group(0))
    total_chars = sum(len(m.group(0)) for m in falas) or 1
    n = sum(cont.values())
    reuniao = dados.get("reuniao") or dados.get("demanda") or ""
    cab = ["# Recorte-chave da reunião" + (f": {reuniao}" if reuniao else ""), "",
           f"Falas: {n} de {len(falas)} ({100 * n // max(len(falas), 1)}% das falas, {100 * chars // total_chars}% do texto): "
           f"{cont['citada']} citadas pela extração; {cont['não citada']} com número, prazo, negação"
           + (", decisão ou assunto novo" if com_novo else " ou decisão")
           + " que a extração não citou (marcadas 'não citada').",
           "Não é a reunião inteira: as outras falas foram lidas na etapa de extração.", ""]
    saida.write_text("\n".join(cab) + "\n" + "\n\n".join(linhas) + "\n", encoding="utf-8")
    return cont, n, len(falas), 100 * chars // total_chars


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--transcricao", default="saida/transcricao.md")
    ap.add_argument("--json", default="requisitos.json")
    ap.add_argument("--saida", default="falas-sem-citacao.md")
    ap.add_argument("--recorte", help="grava o recorte-chave neste arquivo (e não a revisão)")
    ap.add_argument("--sem-assunto-novo", action="store_true",
                    help="não procura assunto novo (igual ao skill-v2; o fluxo usa quando a etapa 0 rodou --sem-stopwords)")
    a = ap.parse_args()
    dados = json.loads(Path(a.json).read_text(encoding="utf-8"))
    if a.recorte:
        cont, n, total, pct = recorte(Path(a.transcricao), dados, Path(a.recorte), not a.sem_assunto_novo)
        print(f"OK: recorte-chave com {n} de {total} falas ({pct}% do texto): {cont['citada']} citada(s), "
              f"{cont['não citada']} não citada(s) com sinal. Gravado em {a.recorte}")
        return
    pontos = nao_citadas(Path(a.transcricao), dados)
    sem_novo = a.sem_assunto_novo
    novos = [] if sem_novo else assuntos_novos(Path(a.transcricao), dados)
    termos = [p for p in dados.get("pendencias", []) if p.get("tipo") == "Termo a verificar"]
    o = ["# Falas sem citação e termos a verificar", "",
         "## Termos que podem ser erro de transcrição", ""]
    o += [f"- {p.get('descricao', '')}" for p in termos] or ["- Nenhum termo marcado pela IA."]
    o += ["", "## Falas importantes que nenhum item citou", "",
          f"{len(pontos)} fala(s) com número, prazo, negação ou decisão não aparecem em nenhum item. "
          "Confira se alguma traz regra, valor ou pendência que ficou de fora"
          + (f" (abaixo, as {LIMITE} mais fortes)." if len(pontos) > LIMITE else "."), ""]
    if pontos:
        o += ["| Fala | Horário | Quem | Sinais | Texto |", "|---|---|---|---|---|"]
        o += [f"| {b} | {h} | {q} | {', '.join(s)} | {f.replace('|', '/')} |" for _, b, h, q, f, s in pontos[:LIMITE]]
    o += [] if sem_novo else ["", "## Falas com assunto novo", "",
          f"{len(novos)} fala(s) com palavras que não aparecem em nenhum item (tirando as stopwords), das mais novas "
          "para as menos. É onde costuma estar o assunto que ficou inteiro de fora (sem número nem negação). "
          "Pode ser também conversa fora do tema: confira.", ""]
    if novos:
        o += ["| Fala | Horário | Quem | Palavras novas | Texto |", "|---|---|---|---|---|"]
        o += [f"| {b} | {h} | {q} | {', '.join(n[:6])} | {f.replace('|', '/')} |" for _, b, h, q, f, n in novos]
    Path(a.saida).write_text("\n".join(o) + "\n", encoding="utf-8")
    print(f"OK: {len(pontos)} fala(s)-chave sem citação, {len(novos)} com assunto novo, {len(termos)} termo(s) a "
          f"verificar. Gravado em {a.saida}")


if __name__ == "__main__":
    main()
