#!/usr/bin/env python3
"""
requisitos.documento.gerador — monta o documento padrão de Levantamento de Requisitos a partir do requisitos.json conferido.

Sem IA: o documento é uma transformação fixa do JSON. Tudo o que está nele veio da resposta da IA que já passou
pelo resolvedor e pelo validador, então o documento não pode inventar regra, valor ou citação.

  Seção 1  Contexto e Objetivo              <- contexto, objetivo
  Seção 2  Escopo e "Não inclui"            <- escopo
  Seção 3  Regras de negócio (RN)           <- requisitos RF (RF-01 -> RN01)
  Seção 4  RNF, dados e dependências        <- requisitos RNF; em demanda de dados, os 4 eixos sempre aparecem
                                               (eixo que a reunião não tratou = "Não verificado" + pendência)
  Seção 5  Critérios de aceite (CA)         <- criterios_aceite
  Seção 6  Pendências, riscos e recomendações
  Anexo A  Pontos de atenção (calculado: não Definida, divergência, termo a verificar, lacuna, sem critério)
  Anexo B  Cobertura do roteiro
  Anexo C  Notas de rastreabilidade (resumo da conferência e falas-chave sem citação)
  Anexo D  Falas citadas: o texto de cada [T-XXX] usado no documento
  Anexo E  Revisão independente (só quando a etapa opcional de revisão rodou): apontamentos para o analista

Uso:  python -m requisitos.documento.gerador requisitos.json [--saida levantamento-requisitos.md]
                                 [--validacao validacao.md] [--revisao falas-sem-citacao.md] [--transcricao saida/transcricao.md]
Sem dependências externas.
"""

import argparse
import json
import re
from datetime import date
from pathlib import Path

EIXOS = ["Origem e camadas", "Campos e chaves", "Qualidade e retenção", "Governança e homologação"]
SITUACAO = {"Definida": "Definido", "Provisória": "Pendente de validação", "Divergente": "Pendente de validação",
            "Em aberto": "Pendente de validação"}


def cel(t):
    """Texto seguro para uma célula de tabela Markdown."""
    t = "" if t is None else str(t)
    return re.sub(r"\s+", " ", t.replace("|", "/")).strip() or "—"


RE_TAG = re.compile(r"<(/?[A-Za-z_][\w\-]*)>")


def seguro(md):
    """`<indicador>`, `<PHONE_NUMBER>`... entre crases: sem isso, quem renderiza o Markdown (Azure DevOps, Obsidian,
    o chat da IA) lê como tag HTML e some com o texto ("bucket/<indicador>/<ano>/" vira "bucket///")."""
    partes = re.split(r"(`[^`\n]+`)", md)
    return "".join(x if x.startswith("`") else RE_TAG.sub(r"`<\1>`", x) for x in partes)


def chave(item_id):
    """RF-01, RF01, rn1 -> RF1; serve para achar o item de um apontamento da revisão."""
    m = re.fullmatch(r"([A-Za-z]+)[-\s]*0*(\d+)", str(item_id or "").strip())
    return f"{m.group(1).upper()}{int(m.group(2))}" if m else str(item_id or "").strip().upper()


def evid(item):
    evs = item.get("evidencias") or []
    out = []
    for e in evs:
        if isinstance(e, dict) and e.get("id"):
            out.append(f"[{e['id']}] [{e['horario']}]" if e.get("horario") else f"[{e['id']}]")
    return ", ".join(dict.fromkeys(out)) or "—"


def rn(rid):
    """RF-01 -> RN01; RNF-02 continua RNF-02."""
    m = re.fullmatch(r"RF-(\d+)", rid or "")
    return f"RN{int(m.group(1)):02d}" if m else (rid or "—")


def tabela(cab, linhas, vazio):
    if not linhas:
        return [vazio, ""]
    return ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)] + \
           ["| " + " | ".join(cel(c) for c in l) + " |" for l in linhas] + [""]


def falas(transcricao):
    """{T-XXX: (horário, quem, texto)} da transcrição enviada à IA."""
    out = {}
    for m in re.finditer(r"^\[(T-\d{3,4})\](?: \[([^\]]*)\])? ([^:\n]+): (.*)$", transcricao or "", re.M):
        out[m.group(1)] = (m.group(2) or "", m.group(3), m.group(4))
    return out


def montar(d, validacao=None, revisao=None, transcricao=None):
    reqs = d.get("requisitos", [])
    rfs = [r for r in reqs if r.get("tipo") == "RF" or str(r.get("id", "")).startswith("RF-")]
    rnfs = [r for r in reqs if r not in rfs]
    cas = d.get("criterios_aceite", [])
    pend = list(d.get("pendencias", []))
    escopo = d.get("escopo", [])
    cob = d.get("cobertura_roteiro", [])
    dados = bool(d.get("demanda_de_dados"))

    # eixos de dados que a reunião não tratou viram pendência (gerada aqui, com a origem dita na descrição)
    eixos_vazios = [e for e in EIXOS if dados and not any(r.get("categoria") == e for r in rnfs)]
    for e in eixos_vazios:
        pend.append({"tipo": "Pendência", "responsavel": "Engenharia de Dados",
                     "descricao": f"Eixo '{e}' não foi tratado na reunião: levantar na investigação técnica.",
                     "impacto": "Necessário para a Spike e as OS.", "evidencias": [], "_script": True})

    aps = d.get("apontamentos_revisao")
    apontados = {chave(x.get("item")) for x in aps or [] if x.get("item")}

    def marca(*ids):
        """Item com apontamento da revisão ainda não resolvido: o corpo não muda, mas fica avisado."""
        return " ⚠ ver Anexo E" if any(chave(i) in apontados for i in ids if i) else ""

    o = []
    o += ["# Levantamento de Requisitos", "",
          f"**Demanda / Título:** {d.get('demanda') or d.get('reuniao') or '—'}  ",
          f"**Reunião:** {d.get('reuniao') or '—'}  ",
          f"**Gerado em:** {date.today().strftime('%d/%m/%Y')}  ",
          "**Como foi gerado:** a IA extraiu os itens da transcrição com trechos literais das falas; "
          "scripts conferiram cada trecho e montaram este documento. Toda referência `[T-XXX]` aponta para uma fala "
          "real da reunião. Revise começando pelo Anexo A"
          + (" e pelo Anexo E (revisão independente)." if d.get("apontamentos_revisao") is not None else "."), ""]
    if aps:
        o += [f"**⚠ Atenção:** a revisão independente fez {len(aps)} apontamento(s) que **ainda não foram aplicados** "
              "neste documento. Os itens marcados ⚠ podem estar errados ou incompletos: decida cada apontamento do "
              "Anexo E antes de usar o item (por exemplo, para escrever a User Story).", ""]

    # 1. Contexto e objetivo
    o += ["## 1. Contexto e Objetivo", "", "**Contexto:**", ""]
    o += [f"- **{c.get('topico', '—')}:** {c.get('descricao', '')} {evid(c)}" for c in d.get("contexto", [])] or \
         ["- Nenhum contexto registrado."]
    obj = d.get("objetivo") or {}
    o += ["", "**Objetivo:**", "",
          f"- **Levantamento / investigação:** {obj.get('levantamento') or 'Não informado na reunião.'}",
          f"- **Entrega:** {obj.get('entrega') or 'Não informado na reunião.'}", ""]

    # 2. Escopo
    def itens(*classes, nota=""):
        sel = [e for e in escopo if e.get("classificacao") in classes]
        if not sel:
            return ["  - Nenhum item citado."]
        return [f"  - {e.get('assunto', '—')}: {e.get('tratamento', '')}"
                + (f" ({nota})" if nota and e.get("classificacao") == "Já encaminhado/esclarecido" else "")
                + f" {evid(e)}" for e in sel]
    o += ["## 2. Escopo e \"Não inclui\"", "", "- **Escopo previsto:**"]
    o += itens("Escopo previsto", "Já encaminhado/esclarecido", nota="já encaminhado/esclarecido na reunião")
    o += ["- **Não inclui / Fora do escopo:**"] + itens("Fora do escopo")
    o += ["- **Adiado para Fase 2 / Futuro:**"] + itens("Fase 2")
    o += ["- **Fora do roteiro (registrado como contexto):**"] + itens("Fora do roteiro") + [""]

    # 3. Regras de negócio
    o += ["## 3. Regras de Negócio, Parâmetros e Fórmulas (RN)", ""]
    linhas = []
    for r in rfs:
        obs = "; ".join(x for x in (r.get("excecoes_negacoes"), r.get("valores_prazos"),
                                    ("Evolução: " + r["evolucao"]) if r.get("evolucao") else "") if x)
        linhas.append([f"{rn(r.get('id'))} ({r.get('id')}){marca(r.get('id'), rn(r.get('id')))}", f"{r.get('topico', '')}: {r.get('descricao', '')}",
                       obs, r.get("status"), evid(r)])
    o += tabela(["ID (Origem)", "Regra / Condição / Parâmetro", "Exceções / Negações / Valores / Evolução", "Status",
                 "Evidências"], linhas, "Nenhuma regra de negócio registrada.")

    # 4. RNF, dados e dependências
    o += ["## 4. Requisitos Não Funcionais, Dados, Integrações e Dependências", ""]
    linhas = []
    usados = set()
    if dados:
        for e in EIXOS:
            daquele = [r for r in rnfs if r.get("categoria") == e]
            for r in daquele:
                usados.add(id(r))
                linhas.append([f"{r.get('id')}{marca(r.get('id'))} / {e}", r.get("descricao"), SITUACAO.get(r.get("status"), "—"),
                               "; ".join(x for x in (r.get("excecoes_negacoes"), r.get("valores_prazos")) if x),
                               evid(r)])
            if not daquele:
                linhas.append([f"— / {e}", "A levantar na investigação técnica", "Não verificado",
                               "Responsável: Engenharia de Dados", "—"])
    for r in rnfs:
        if id(r) not in usados:
            linhas.append([f"{r.get('id')}{marca(r.get('id'))} / {r.get('categoria') or '—'}", r.get("descricao"),
                           SITUACAO.get(r.get("status"), "—"),
                           "; ".join(x for x in (r.get("excecoes_negacoes"), r.get("valores_prazos")) if x), evid(r)])
    o += tabela(["ID / Eixo", "Especificação / Parâmetro", "Situação", "Limitações / Dependências", "Evidências"],
                linhas, "Nenhum requisito não funcional registrado.")

    # 5. Critérios de aceite
    o += ["## 5. Critérios de Aceite (CA)", ""]
    linhas = []
    for k, c in enumerate(cas, 1):
        fase = c.get("fase") or "A definir"
        texto = (f"[{fase}] {c.get('cenario', '')}. **Dado** {c.get('dado', '')}; **Quando** {c.get('quando', '')}; "
                 f"**Então** {c.get('entao', '')}")
        linhas.append([f"CA{k:02d}{marca(f'CA{k}')}", rn(c.get("requisito")), texto, c.get("ressalva") or "Nenhuma", evid(c)])
    o += tabela(["ID", "Vínculo", "Critério de Aceite (Dado / Quando / Então)", "Ressalva", "Evidências"],
                linhas, "Nenhum critério de aceite registrado.")

    # 6. Pendências
    o += ["## 6. Pendências, Riscos e Recomendações", ""]
    linhas = []
    for p in pend:
        desc = p.get("descricao", "")
        if p.get("requisito"):
            desc += f" (afeta {rn(p['requisito'])})"
        if p.get("impacto"):
            desc += f" Impacto: {p['impacto']}"
        linhas.append([p.get("tipo"), p.get("responsavel") or "A definir", desc,
                       "Gerada pelo script (eixo não tratado)" if p.get("_script") else evid(p)])
    o += tabela(["Tipo", "Responsável (papel)", "Descrição, Impacto e Recomendação", "Evidências"], linhas,
                "Nenhuma pendência registrada.")

    # Anexo A
    o += ["---", "", "## Anexo A — Pontos de atenção para revisão do analista", ""]
    por_req = {}
    for p in d.get("pendencias", []):
        for rid in ([p["requisito"]] if p.get("requisito") else []) + list(p.get("requisitos") or []):
            por_req.setdefault(rid, []).append(p.get("descricao", ""))
    com_ca = {c.get("requisito") for c in cas}
    linhas, listados = [], set()
    for r in reqs:
        rid = r.get("id")
        if r.get("status") != "Definida":
            linhas.append([rn(rid), r.get("status"), " / ".join(por_req.get(rid, [])) or r.get("descricao"), evid(r)])
            listados.add(rid)
        if cas and rid in [x.get("id") for x in rfs] and rid not in com_ca:
            linhas.append([rn(rid), "Sem critério de aceite", "Definir como o requisito será verificado.", evid(r)])
    for p in d.get("pendencias", []):
        if p.get("tipo") in ("Termo a verificar", "Lacuna de fala") or \
                (p.get("tipo") == "Divergência" and p.get("requisito") not in listados):
            linhas.append([rn(p.get("requisito")) if p.get("requisito") else "Pendência", p.get("tipo"),
                           p.get("descricao"), evid(p)])
    o += tabela(["Item", "Motivo de atenção", "O que precisa ser decidido / confirmado", "Evidências"], linhas,
                "Nenhum ponto de atenção.")

    # Anexo B
    o += ["## Anexo B — Cobertura do roteiro e perguntas de follow-up", ""]
    o += tabela(["Pergunta", "Cobertura", "O que faltou", "Pergunta de follow-up sugerida", "Evidências"],
                [[c.get("pergunta"), c.get("cobertura"), c.get("o_que_faltou"), c.get("pergunta_follow_up"), evid(c)]
                 for c in cob], "Sem roteiro anexado: cobertura não avaliada.")

    # Anexo C
    o += ["## Anexo C — Notas de rastreabilidade", ""]
    if validacao:
        m = re.search(r"Resultado: \*\*(\d+) erro\(s\)\*\*, (\d+) aviso\(s\)", validacao)
        if m:
            o.append(f"- Conferência automática: {m.group(1)} erro(s), {m.group(2)} aviso(s). Detalhes em `validacao.md`.")
    n_ev = sum(len(x.get("evidencias") or []) for k in ("contexto", "requisitos", "criterios_aceite", "pendencias",
                                                          "escopo", "cobertura_roteiro") for x in d.get(k, []))
    o.append(f"- {n_ev} evidências ligadas a falas da reunião.")
    if revisao:
        m = re.search(r"(\d+) fala\(s\) com número", revisao)
        if m:
            o.append(f"- {m.group(1)} fala(s) com número, prazo, negação ou decisão não foram citadas por nenhum item. "
                     "**Não é contagem de erros nem de requisitos perdidos:** é a lista para o analista conferir "
                     "(`falas-sem-citacao.md`); a maioria é conversa ou repete o que já está num item.")
        m = re.search(r"(\d+) fala\(s\) com palavras que não aparecem", revisao)
        if m and m.group(1) != "0":
            o.append(f"- {m.group(1)} fala(s) com assunto novo (palavras que não aparecem em nenhum item, tirando as "
                     "stopwords) não foram citadas: é onde costuma estar o assunto que ficou inteiro de fora; "
                     "confira na mesma lista (também não é contagem de erros).")

    # Anexo E (só quando a revisão independente rodou): apontamentos, sem mudar os itens
    anexo_e = []
    if aps is not None:
        anexo_e = ["", "## Anexo E — Revisão independente", "",
                   "Uma segunda leitura da reunião, feita pela IA numa conversa separada, comparou este documento com a "
                   "transcrição. Ela não alterou nenhum item: cada apontamento abaixo é para o analista decidir.", ""]
        anexo_e += tabela(["Tipo", "Item", "Apontamento", "Sugestão", "Evidências"],
                          [[x.get("tipo"), x.get("item") or "—", x.get("descricao"), x.get("sugestao") or "—", evid(x)]
                           for x in aps], "A revisão não encontrou problemas.")

    # Anexo D: o texto de cada fala citada, para conferir sem abrir a transcrição
    ditas = falas(transcricao)
    if ditas:
        citados = sorted({e["id"] for k in ("contexto", "requisitos", "criterios_aceite", "pendencias", "escopo",
                                            "cobertura_roteiro", "apontamentos_revisao") for x in d.get(k) or []
                          for e in (x.get("evidencias") or []) if isinstance(e, dict) and e.get("id") in ditas},
                         key=lambda b: int(b.split("-")[1]))
        o += ["", "## Anexo D — Falas citadas", "",
              f"{len(citados)} fala(s) da reunião sustentam este documento. Texto como foi transcrito (anonimizado).", ""]
        o += tabela(["Fala", "Horário", "Quem (papel)", "Texto"],
                    [[b, ditas[b][0], ditas[b][1], ditas[b][2]] for b in citados], "Nenhuma fala citada.")
    o += anexo_e
    return seguro("\n".join(o).rstrip() + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("json")
    ap.add_argument("--saida", default="levantamento-requisitos.md")
    ap.add_argument("--validacao")
    ap.add_argument("--revisao")
    ap.add_argument("--transcricao", help="saida/transcricao.md: gera o Anexo D com o texto das falas citadas")
    a = ap.parse_args()
    d = json.loads(Path(a.json).read_text(encoding="utf-8"))
    ler = lambda c: Path(c).read_text(encoding="utf-8") if c and Path(c).exists() else None
    Path(a.saida).write_text(montar(d, ler(a.validacao), ler(a.revisao), ler(a.transcricao)), encoding="utf-8")
    print(f"OK: documento gravado em {a.saida}")


if __name__ == "__main__":
    main()
