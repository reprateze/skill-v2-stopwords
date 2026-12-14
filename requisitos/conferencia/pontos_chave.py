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

Negação por stopwords (versão de teste com stopwords): além da lista fixa ("não pode", "não vai"...), conta como negação
o "não" seguido, em até 3 palavras, de uma palavra de conteúdo (fora das duas listas de stopwords e dos nomes): "não
estava na proposta", "não gosta de gastar plano". "Não sei se isso...", "Não, tá bom, pode seguir." continuam de fora:
depois do "não" só vem stopword. Usa também a lista de assunto porque a que corta não tem "isso", "pode", "certo"
(confirmação nunca corta fala), e depois de um "não" elas não dizem nada.
Medido em 14/12/2026: falas do gabarito fora do recorte 23 -> 18 (Força de Vendas) e 4 -> 3 (Ruptura).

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

from requisitos.texto.palavras import LISTA_ASSUNTO, LISTA_CORTE, carregar, nomes_participantes, palavras, \
    palavras_conteudo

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
NAO = {"não", "nao"}
JANELA_NEGACAO = 3   # palavras olhadas depois do "não"


def radical(w):
    return w[:6]  # radical simples: "prateleira" e "prateleiras" contam como a mesma palavra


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
    return {radical(w) for w in palavras_conteudo(" ".join(textos), stopwords, minimo_letras=3, sem_numeros=True)}


def assuntos_novos(transcricao: Path, dados: dict, stopwords=None):
    """Falas não citadas com mais palavras de conteúdo fora do vocabulário da extração, das mais novas para as menos.
    Devolve [(n_novas, id, hora, falante, fala, [palavras novas])]."""
    stopwords = carregar(LISTA_CORTE, LISTA_ASSUNTO) if stopwords is None else stopwords
    citados = set(RE_ID.findall(json.dumps(dados, ensure_ascii=False)))
    conhecido = vocabulario(dados, stopwords)
    falas = list(RE_BLOCO.finditer(transcricao.read_text(encoding="utf-8")))
    nomes = nomes_participantes(m.group(3) for m in falas)
    cand = []
    for m in falas:
        bid, hora, falante, fala = m.groups()
        if bid in citados or len(fala) < MIN_CARACTERES:
            continue
        novas = [w for w in palavras_conteudo(fala, stopwords, nomes, minimo_letras=3, sem_numeros=True)
                 if radical(w) not in conhecido]
        if novas:
            cand.append((len(novas), bid, hora or "", falante, fala, list(dict.fromkeys(novas))))
    total_nao_citadas = sum(1 for m in falas if m.group(1) not in citados and len(m.group(4)) >= MIN_CARACTERES)
    cand.sort(key=lambda c: (-c[0], int(c[1].split("-")[1])))
    return cand[:max(MIN_NOVAS, total_nao_citadas * FRACAO_NOVAS // 100)]


def negacao_conteudo(fala, stopwords, nomes=frozenset()):
    """'não' seguido, em até JANELA_NEGACAO palavras, de uma palavra que não é stopword nem nome de participante.
    stopwords: as duas listas (carregar(LISTA_CORTE, LISTA_ASSUNTO))."""
    ws = palavras(fala)
    return any(w in NAO and any(x not in stopwords and x not in nomes and x not in NAO
                                for x in ws[i + 1:i + 1 + JANELA_NEGACAO])
               for i, w in enumerate(ws))


def sinais(fala, stopwords=None, nomes=frozenset()):
    """Sinais da fala. Com stopwords (versão de teste), a negação também vale pela regra de negacao_conteudo."""
    return [nome for nome, rx in SINAIS.items() if rx.search(fala)
            or (nome == "negação" and stopwords is not None and negacao_conteudo(fala, stopwords, nomes))]


def nao_citadas(transcricao: Path, dados: dict, com_stopwords=True):
    """com_stopwords=False: só os sinais fixos, igual ao skill-v2."""
    citados = set(RE_ID.findall(json.dumps(dados, ensure_ascii=False)))
    texto = transcricao.read_text(encoding="utf-8")
    sw = carregar(LISTA_CORTE, LISTA_ASSUNTO) if com_stopwords else None
    nomes = nomes_participantes(m.group(3) for m in RE_BLOCO.finditer(texto))
    pontos = []
    for m in RE_BLOCO.finditer(texto):
        bid, hora, falante, fala = m.groups()
        if bid in citados or len(fala) < MIN_CARACTERES:
            continue
        s = sinais(fala, sw, nomes)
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
    sinal = {p[1]: p[5] for p in nao_citadas(transcricao, dados, com_novo)}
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
                    help="sem stopwords aqui: não procura assunto novo e a negação volta à lista fixa (igual ao skill-v2; "
                         "o fluxo usa quando a etapa 0 rodou --sem-stopwords)")
    a = ap.parse_args()
    dados = json.loads(Path(a.json).read_text(encoding="utf-8"))
    if a.recorte:
        cont, n, total, pct = recorte(Path(a.transcricao), dados, Path(a.recorte), not a.sem_assunto_novo)
        print(f"OK: recorte-chave com {n} de {total} falas ({pct}% do texto): {cont['citada']} citada(s), "
              f"{cont['não citada']} não citada(s) com sinal. Gravado em {a.recorte}")
        return
    sem_novo = a.sem_assunto_novo
    pontos = nao_citadas(Path(a.transcricao), dados, not sem_novo)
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
