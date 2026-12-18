#!/usr/bin/env python3
"""
requisitos.preparacao.anonimizacao — tira nomes de pessoas, empresas e dados pessoais da transcrição ANTES de qualquer envio ao Gemini.

Roda no computador, depois da Etapa 0 (requisitos.preparacao.transcricao) e antes de qualquer envio à IA. Usa dois arquivos que o analista
preenche na pasta da análise:
  participantes.md   papel/área de cada pessoa (ex.: "Diretor Comercial (Vale Verde)")
  sigilosos.txt      termos sigilosos, um por linha: "Vale Verde => EMPRESA_CLIENTE" (ou só "Vale Verde")

O que ele troca, em todas as falas, no nome da reunião e no participantes.md:
  - falante: o nome vira o papel (ex.: "Roberto Albuquerque:" -> "Diretor Comercial (<EMPRESA_CLIENTE>):");
  - nome de participante citado na fala (nome completo ou primeiro nome) -> papel, sem a empresa (ex.: "Diretor Comercial");
  - termo sigiloso -> marcador <EMPRESA_CLIENTE> (o validador confere que a IA nunca apaga um marcador);
  - e-mail -> <EMAIL>, telefone -> <PHONE_NUMBER>, CPF/CNPJ -> [REDACTED].

Os originais e a tabela de correspondência ficam em privado/ (nunca anexe essa pasta no Gemini).
Rodar de novo recomeça dos originais: dá para corrigir o sigilosos.txt e repetir.

Uso:  python -m requisitos.preparacao.anonimizacao PASTA_DA_ANALISE              anonimiza (saida/ passa a ser a versão anonimizada)
      python -m requisitos.preparacao.anonimizacao PASTA --sugerir               só grava o sigilosos.txt com sugestões (a Etapa 0 já faz)
      python -m requisitos.preparacao.anonimizacao PASTA --restaurar ARQ.md      grava ARQ-nomes-reais.md com os termos sigilosos de volta
Sem dependências externas.
"""

import argparse
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

from requisitos.preparacao import transcricao as pb

RE_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
RE_CNPJ = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
RE_CPF = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")
# Telefone, do mais certo para o menos certo. "NNNN-NNNN" sozinho também é faixa de valor ou de anos ("1500-2000",
# "2025-2026"), por isso só vira telefone com DDD, no formato de celular (9 + 8 dígitos) ou com palavra de contato
# logo antes. Limite: fixo de 8 dígitos dito sem DDD e sem palavra de contato passa (o analista confere).
RE_FONE_DDD = re.compile(r"(?<![\w.\-])(?:\+?55\s?)?\(?[1-9]\d\)?\s?9?\d{4}[-\s]\d{4}(?![\d\-])")
RE_FONE_CELULAR = re.compile(r"(?<![\w.\-])9\d{4}[-\s]\d{4}(?![\d\-])")
RE_FONE_8 = re.compile(r"(?<![\w.\-])\d{4}[-\s]\d{4}(?![\d\-])")
RE_CONTEXTO_FONE = re.compile(r"\b(telefone|fone|tel|celular|cel|whats\w*|zap|ramal|liga\w*|contato)\b[^\d<]{0,25}$",
                              re.I)
RE_MARCADOR = re.compile(r"<[A-Z][A-Z0-9_]*>")

CABECALHO_SIGILOSOS = """# Termos sigilosos: um por linha. Antes de qualquer envio ao Gemini, cada um vira um marcador.
#   Vale Verde => EMPRESA_CLIENTE       (vira <EMPRESA_CLIENTE>)
#   Pouso Alegre                        (sem "=>": vira <SIGILOSO_01>... e a IA não sabe o que é; prefira um rótulo)
# Nomes dos participantes NÃO precisam entrar aqui: viram o papel preenchido no participantes.md.
# E-mail, telefone, CPF e CNPJ são trocados sozinhos.
# Cuidado: nome de sistema que a análise precisa (ex.: Protheus, SAP) normalmente NÃO é sigiloso.
#
# Sugestões achadas na transcrição (nomes próprios). Tire o "# " das que forem sigilosas:
"""

# Palavras que começam com maiúscula no meio da frase mas não são nomes próprios (ou são genéricas)
COMUNS = set("""
A O As Os E É Eu Ele Ela Eles Elas Você Vocês A gente Isso Isto Aquilo Esse Essa Este Esta Aí Lá Aqui Não Sim Mas
Então Tá Ok Oi Olá Bom Boa Pronto Perfeito Beleza Certo Claro Exatamente Verdade Bem Só Já Depois Antes Agora Hoje
Segunda Terça Quarta Quinta Sexta Sábado Domingo Janeiro Fevereiro Março Abril Maio Junho Julho Agosto Setembro
Outubro Novembro Dezembro Carnaval Natal Brasil Pelo Pela Na No Nas Nos Onde Quando Como
Anotado Anotei Sério Valeu Simples Deus Phone Obrigado Obrigada Tchau Gente Pessoal Senhor Senhora Wi-Fi WhatsApp Excel PDF API APIs MVP Android iPhone Google Play
Store Microsoft Fase TI RCA RCAs CLT CD CDs LGPD ERP SMS TXT FTP REST JSON EAN NCM ST TES MDM UX Cloud
""".split())


# ------------------------------------------------------------------ leitura dos arquivos do analista

def ler_participantes(arq: Path):
    papeis = {}
    for l in arq.read_text(encoding="utf-8").splitlines():
        cel = [c.strip() for c in l.strip().strip("|").split("|")]
        if len(cel) >= 3 and cel[1].isdigit():
            papeis[cel[0]] = cel[2]
    return papeis


def ler_sigilosos(arq: Path):
    termos, n = [], 0
    if not arq.exists():
        return termos
    for l in arq.read_text(encoding="utf-8").splitlines():
        l = l.strip()
        if not l or l.startswith("#"):
            continue
        if "=>" in l:
            termo, sub = (x.strip() for x in l.split("=>", 1))
        else:
            termo, sub = re.sub(r"\s*\(\d+x\)$", "", l).strip(), ""
        if not termo:
            continue
        if not sub:
            n += 1
            sub = f"SIGILOSO_{n:02d}"
        sub = sub.strip("<>").strip()
        sub = f"<{re.sub(r'[^A-Za-z0-9_]', '_', sub).upper()}>" if re.fullmatch(r"[\w ]+", sub) else sub
        termos.append((termo, sub))
    return termos


# ------------------------------------------------------------------ troca

def padrao(termo):
    """Casa o termo como palavra inteira, sem diferenciar maiúscula/minúscula."""
    return re.compile(r"(?<!\w)" + re.escape(termo).replace(r"\ ", r"\s+") + r"(?!\w)", re.I)


def trocar(texto, regras, contagem):
    # protege marcadores já existentes (de origem ou de uma troca anterior)
    for nome, rx, sub in regras:
        texto, n = rx.subn(sub, texto)
        if n:
            contagem[nome] += n
    for rotulo, rx, sub in (("e-mail", RE_EMAIL, "<EMAIL>"), ("CNPJ", RE_CNPJ, "[REDACTED]"),
                            ("CPF", RE_CPF, "[REDACTED]"), ("telefone", RE_FONE_DDD, "<PHONE_NUMBER>"),
                            ("telefone", RE_FONE_CELULAR, "<PHONE_NUMBER>")):
        texto, n = rx.subn(sub, texto)
        if n:
            contagem[rotulo] += n
    texto, n = trocar_fone_8(texto)
    if n:
        contagem["telefone"] += n
    return texto


def trocar_fone_8(texto):
    """'NNNN-NNNN' sem DDD vira <PHONE_NUMBER> só com palavra de contato logo antes ("meu telefone é 3456-7890")."""
    n = 0

    def troca(m):
        nonlocal n
        if RE_CONTEXTO_FONE.search(texto[max(0, m.start() - 40):m.start()]):
            n += 1
            return "<PHONE_NUMBER>"
        return m.group(0)
    return RE_FONE_8.sub(troca, texto), n


def montar_regras(papeis, termos):
    """Regras na ordem certa: termos mais longos antes (\"Vale Verde Distribuidora\" antes de \"Vale Verde\")."""
    regras_termos = sorted(((t, padrao(t), s) for t, s in termos), key=lambda r: -len(r[0]))

    def anon(s):
        for _, rx, sub in regras_termos:
            s = rx.sub(sub, s)
        return s

    rotulos, usados = {}, Counter()
    for nome, papel in papeis.items():
        base = anon(papel).replace(":", " -").strip() or "Participante"
        usados[base] += 1
        rotulos[nome] = base if usados[base] == 1 else f"{base} {usados[base]}"
    curto = {n: re.sub(r"\s*\([^)]*\)", "", r).strip() or r for n, r in rotulos.items()}

    regras_nomes = []
    primeiros = Counter(n.split()[0] for n in papeis if n.split())
    for nome in papeis:
        if pb.eh_compartilhado(nome):
            continue  # microfone de sala ("Sala de Reunião 3"): não é nome de pessoa, não se troca no texto
        partes = nome.split()
        regras_nomes.append((nome, padrao(nome), curto[nome]))
        if len(partes) > 1 and primeiros[partes[0]] == 1 and len(partes[0]) >= 3:
            regras_nomes.append((partes[0], padrao(partes[0]), curto[nome]))
    regras_nomes.sort(key=lambda r: -len(r[0]))
    return regras_nomes + regras_termos, rotulos, anon


# ------------------------------------------------------------------ sugestões para o sigilosos.txt

def sugerir(blocos, papeis, titulo):
    nomes_part = {p for n in papeis for p in n.split()}
    cont = Counter()
    seq = r"[A-ZÀ-Ý][\wÀ-ÿ'-]+"
    for texto in [titulo] + [b["texto"] for b in blocos]:
        for m in re.finditer(rf"{seq}(?:\s+(?:de|do|da|dos|das)?\s*{seq})*", texto):
            ini = m.start()
            antes = texto[:ini].rstrip()
            if texto is not titulo and (not antes or antes[-1] in ".!?:\"“(…-"):
                continue  # começo de frase: maiúscula não indica nome próprio
            palavras = [p for p in m.group(0).split() if p not in ("de", "do", "da", "dos", "das")]
            if all(p in COMUNS or p in nomes_part for p in palavras):
                continue
            cont[m.group(0)] += 1
    return [t for t, _ in cont.most_common(40)], cont


def gravar_sugestoes(pasta: Path):
    dados = json.loads((pasta / "saida" / "falas.json").read_text(encoding="utf-8"))
    papeis = ler_participantes(pasta / "participantes.md")
    lista, cont = sugerir(dados["falas"], papeis, dados["reuniao"])
    arq = pasta / "sigilosos.txt"
    arq.write_text(CABECALHO_SIGILOSOS + "".join(f"# {t} ({cont[t]}x)\n" for t in lista), encoding="utf-8")
    return arq, len(lista)


# ------------------------------------------------------------------ principal

# ------------------------------------------------------------------ roteiro e glossário (também vão para a IA)

ANEXOS_TEXTO = (".md", ".txt")
CABECALHO_GLOSSARIO = "| Termo certo | Como pode aparecer na transcrição | O que é |"


def termos_glossario(texto):
    """Linhas de termo do glossário: linhas de tabela com o termo preenchido (sem cabeçalho, |---| nem '[...]')."""
    out = []
    for linha in texto.splitlines():
        if not linha.strip().startswith("|"):
            continue
        cel = [c.strip() for c in linha.strip().strip("|").split("|")]
        if not cel[0] or cel[0].startswith("[") or re.fullmatch(r"[-: ]+", cel[0]) or cel[0].lower() == "termo certo":
            continue
        out.append("| " + " | ".join((cel + ["", ""])[:3]) + " |")
    return out


def anexos_anonimizados(pasta: Path, regras):
    """O roteiro e o glossário também vão para o Gemini: passam pela mesma troca da transcrição e ficam em saida/
    (é de lá que o fluxo anexa). Só .md e .txt: .docx e .pdf não dá para anonimizar aqui, então não vão.
    O glossário do projeto (glossario.md na raiz) não entra aqui: ele vai nos arquivos da habilidade no Gemini.
    Este é o da pasta (termos de um cliente/reunião); sem nenhum termo preenchido, não vai.
    Devolve as linhas para mostrar no terminal."""
    saida, msgs = pasta / "saida", []
    for nome in ("roteiro", "glossario"):
        destino = saida / f"{nome}.md"
        if destino.exists():
            destino.unlink()
        achados = sorted(pasta.glob(f"{nome}.*"))
        for x in achados:
            if x.suffix.lower() not in ANEXOS_TEXTO:
                msgs.append(f"AVISO: {x.name} não vai para o Gemini (só .md ou .txt passam pela anonimização). "
                            f"Salve o conteúdo como {nome}.md na pasta e rode o anonimizar de novo.")
        textos = [x.read_text(encoding="utf-8", errors="replace") for x in achados if x.suffix.lower() in ANEXOS_TEXTO]
        if nome == "roteiro":
            if textos:
                destino.write_text(trocar("\n\n".join(textos), regras, Counter()), encoding="utf-8")
                msgs.append("Roteiro: anonimizado e anexado nas etapas (cobertura do roteiro no Anexo B).")
            else:
                msgs.append("Roteiro: nenhum roteiro.md na pasta; a cobertura do roteiro fica vazia.")
            continue
        termos = list(dict.fromkeys(t for x in textos for t in termos_glossario(x)))
        if not termos:
            if textos:
                msgs.append("Glossário da pasta sem nenhum termo preenchido: não vai anexo.")
            continue
        corpo = ["# Glossário", "",
                 "Termo certo de cada palavra que a transcrição costuma errar. Use o termo certo nos textos que você "
                 "escreve; o trecho citado continua como está na fala.", "",
                 CABECALHO_GLOSSARIO, "|---|---|---|"] + [trocar(t, regras, Counter()) for t in termos]
        destino.write_text("\n".join(corpo) + "\n", encoding="utf-8")
        msgs.append(f"Glossário da pasta: {len(termos)} termo(s) anonimizado(s) e anexado(s) nas etapas.")
    return msgs


def aviso_sem_rotulo(termos):
    """Termo do sigilosos.txt sem "=>" vira <SIGILOSO_NN>: a IA não sabe se é pessoa, sistema ou empresa
    (validação de 18/12/2026: <SIGILOSO_01> a <SIGILOSO_09> sem papel, um deles era o sistema de exames)."""
    sem = [(t, s) for t, s in termos if re.fullmatch(r"<SIGILOSO_\d+>", s)]
    if not sem:
        return []
    return [f"AVISO: {len(sem)} termo(s) do sigilosos.txt sem rótulo; a IA não sabe se é pessoa, sistema ou empresa: "
            + ", ".join(f"{t} -> {s}" for t, s in sem)
            + ". Dê um rótulo que diga o que é (ex.: 'Fulana => MEDICA_RESPONSAVEL', 'Sistema X => SISTEMA_DE_EXAMES') "
              "e rode o anonimizar de novo."]


def anonimizar(pasta: Path):
    saida, priv = pasta / "saida", pasta / "privado"
    priv.mkdir(exist_ok=True)
    orig_json, orig_part = priv / "falas-original.json", priv / "participantes-original.md"
    if not orig_json.exists():  # primeira vez: guarda os originais
        shutil.copy(saida / "falas.json", orig_json)
        shutil.copy(pasta / "participantes.md", orig_part)
    # rodando de novo, os papéis vêm de privado/participantes-original.md (o participantes.md já está anonimizado)

    dados = json.loads(orig_json.read_text(encoding="utf-8"))
    papeis = ler_participantes(orig_part)
    faltando = [n for n, p in papeis.items() if not p or p.lower() in ("a confirmar", "a definir")]
    if faltando:
        sys.exit("Preencha o papel/área no participantes.md antes de anonimizar: " + ", ".join(faltando))
    falantes = {b["falante"] for b in dados["falas"]}
    sem_papel = sorted(falantes - set(papeis))
    if sem_papel:
        sys.exit("Falante sem linha no participantes.md: " + ", ".join(sem_papel))

    termos = ler_sigilosos(pasta / "sigilosos.txt")
    regras, rotulos, anon = montar_regras(papeis, termos)
    contagem = Counter()
    blocos = []
    for b in dados["falas"]:
        nb = dict(b)
        nb["falante"] = rotulos[b["falante"]]
        nb["texto"] = trocar(b["texto"], regras, contagem)
        nb["inicio_seg"] = pb.para_segundos(b["inicio"]) if b["inicio"] else None
        blocos.append(nb)
    nome = trocar(dados["reuniao"], regras, Counter())
    avisos = [trocar(a, regras, Counter()) for a in dados.get("avisos", [])]
    avisos.append("Transcrição anonimizada no computador: falantes pelo papel, termos sigilosos "
                  "como <MARCADOR>, e-mail/telefone/CPF/CNPJ trocados.")

    mantidos, removidos = pb.gravar(saida, nome, blocos, avisos, filtro=dados.get("filtro_stopwords"))

    linhas = ["# Participantes (anonimizado: o nome virou o papel)", f"Reunião: {nome}", "",
              "| Nome (como na transcrição) | Nº de falas | Papel / Área (preencher) |", "|---|---|---|"]
    for n_orig, rot in rotulos.items():
        qtd = sum(1 for b in blocos if b["falante"] == rot)
        linhas.append(f"| {rot} | {qtd} | {rot} |")
    (pasta / "participantes.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    shutil.copy(pasta / "participantes.md", saida / "participantes.md")

    mapa = {"falantes": rotulos, "termos": {t: s for t, s in termos}, "trocas": dict(contagem)}
    (priv / "mapa.json").write_text(json.dumps(mapa, ensure_ascii=False, indent=2), encoding="utf-8")

    # sobrou algum nome? (primeiro nome de participante ou termo sigiloso)
    texto_final = "\n".join(b["texto"] for b in blocos) + "\n" + nome
    sobras = sorted({p for n in papeis if not pb.eh_compartilhado(n)
                     for p in n.split() if len(p) >= 3 and padrao(p).search(texto_final)}
                    | {t for t, _ in termos if padrao(t).search(texto_final)})
    return nome, mantidos, removidos, contagem, sobras, anexos_anonimizados(pasta, regras) + aviso_sem_rotulo(termos)


def restaurar(pasta: Path, arq: Path):
    mapa = json.loads((pasta / "privado" / "mapa.json").read_text(encoding="utf-8"))
    texto = arq.read_text(encoding="utf-8")
    volta = {}  # marcador -> termo real; vários termos no mesmo marcador (Nexo Sistemas, Nexo): vale o mais longo
    for termo, sub in mapa["termos"].items():
        if len(termo) > len(volta.get(sub, "")):
            volta[sub] = termo
    for sub, termo in sorted(volta.items(), key=lambda x: -len(x[0])):
        texto = texto.replace(f"`{sub}`", termo).replace(sub, termo)  # o gerador põe <MARCADOR> entre crases
    destino = arq.with_name(arq.stem + "-nomes-reais" + arq.suffix)
    destino.write_text(texto, encoding="utf-8")
    return destino


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta")
    ap.add_argument("--sugerir", action="store_true", help="só grava o sigilosos.txt com sugestões")
    ap.add_argument("--restaurar", metavar="ARQ", help="devolve os termos sigilosos num arquivo final")
    a = ap.parse_args()
    pasta = Path(a.pasta).resolve()
    if a.sugerir:
        arq, n = gravar_sugestoes(pasta)
        print(f"OK: {arq.name} com {n} sugestão(ões) de termos sigilosos.")
        return
    if a.restaurar:
        print(f"OK: {restaurar(pasta, Path(a.restaurar).resolve())}")
        return
    nome, mantidos, removidos, contagem, sobras, anexos = anonimizar(pasta)
    trocas = ", ".join(f"{k} ({v}x)" for k, v in contagem.most_common()) or "nenhuma"
    print(f"OK: transcrição anonimizada ({mantidos} falas vão para a IA, {removidos} de ruído ficaram de fora). Reunião: {nome}")
    print(f"Trocas no texto: {trocas}")
    if sobras:
        print(f"AVISO: ainda aparece(m) na transcrição: {', '.join(sobras)}. Confira (pode ser palavra comum, "
              "ex.: sobrenome 'Rocha'); se for nome, inclua no sigilosos.txt e rode de novo.")
    for m in anexos:
        print(m)


if __name__ == "__main__":
    main()
