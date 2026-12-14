"""
requisitos.preparacao.leitura — lê a transcrição bruta: Google Meet (texto ou DOCX), Teams (VTT ou DOCX)
e texto simples. Devolve eventos (início, fim, falante, fala); não junta, não numera, não limpa.
"""

import html
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

# RE_MARCADOR: preserva marcadores do Presidio (<PERSON>, <EMAIL> ...) ao remover tags de estilo; é o mesmo
# padrão que o ruído e o filtro de stopwords usam
from ..texto.palavras import RE_MARCADOR


SEM_NOME = "Participante não identificado"

# ---------------------------------------------------------------- utilidades


def para_segundos(t: str) -> float:
    """Aceita HH:MM:SS(.mmm), H:MM:SS, MM:SS(.mmm), M:SS e vírgula decimal."""
    t = t.strip().replace(",", ".")
    partes = t.split(":")
    try:
        nums = [float(p) for p in partes]
    except ValueError:
        raise ValueError(f"horário inválido: {t!r}")
    if len(nums) == 3:
        h, m, s = nums
    elif len(nums) == 2:
        h, (m, s) = 0, nums
    else:
        raise ValueError(f"horário inválido: {t!r}")
    return h * 3600 + m * 60 + s


def para_hhmmss(seg) -> str:
    if seg is None:
        return ""
    seg = int(seg)  # descarta milissegundos
    return f"{seg // 3600:02d}:{seg % 3600 // 60:02d}:{seg % 60:02d}"


def limpar_espacos(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- leitores

RE_CUE = re.compile(
    r"^\s*(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{1,3}|\d{1,2}:\d{2}:\d{2})\s*-->\s*"
    r"(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{1,3}|\d{1,2}:\d{2}:\d{2})"
)
RE_VOZ = re.compile(r"<v(?:\.[^\s>]+)?\s+((?:<[A-Z][A-Z0-9_]*>|[^<>])+)>(.*?)(?:</v>|$)", re.S)
RE_TAG = re.compile(r"</?[a-zA-Z][^>]*>")


def remover_tags_preservando_marcadores(s: str) -> str:
    s = RE_MARCADOR.sub(lambda m: f"\x00{m.group(1)}\x01", s)
    s = RE_TAG.sub("", s)
    s = s.replace("\x00", "<").replace("\x01", ">")
    return html.unescape(s)


def ler_vtt(texto: str):
    """Lê WEBVTT (Teams). Retorna lista de (inicio_seg, fim_seg, falante, fala)."""
    eventos = []
    linhas = texto.splitlines()
    i = 0
    while i < len(linhas):
        m = RE_CUE.match(linhas[i])
        if not m:
            i += 1
            continue
        ini, fim = para_segundos(m.group(1)), para_segundos(m.group(2))
        i += 1
        corpo = []
        while i < len(linhas) and linhas[i].strip() != "" and not RE_CUE.match(linhas[i]):
            corpo.append(linhas[i])
            i += 1
        bruto = "\n".join(corpo)
        vozes = RE_VOZ.findall(bruto)
        if vozes:
            for nome, fala in vozes:
                fala = limpar_espacos(remover_tags_preservando_marcadores(fala))
                if fala:
                    eventos.append((ini, fim, limpar_espacos(nome), fala))
        else:
            fala = limpar_espacos(remover_tags_preservando_marcadores(bruto))
            nome, fala = separar_nome_dois_pontos(fala)
            if fala:
                eventos.append((ini, fim, nome or SEM_NOME, fala))
    return eventos


# Nome do falante: começa com letra, marcador (<PERSON>, [REDACTED]) ou "+" (participante por telefone: "+55 11 3456-7812")
RE_NOME_DP = re.compile(r"^([A-ZÀ-ÚÇ<\[+][\wÀ-ÿ<>\[\]\.\-'+ ]{0,60}?)\s*(?:\(([^)]{1,40})\))?\s*:\s+(.+)$")


def separar_nome_dois_pontos(linha: str):
    """'Nome: fala' -> (Nome, fala). Evita confundir horário com nome."""
    m = RE_NOME_DP.match(linha)
    if m and not re.match(r"^\d", m.group(1)):
        nome = m.group(1).strip()
        if m.group(2):
            nome = f"{nome} ({m.group(2).strip()})"
        return nome, m.group(3).strip()
    return None, linha


T = r"\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?"
# [00:01:02] Nome: fala  |  00:01:02 Nome: fala  |  00:01:02 - Nome: fala
RE_LINHA_T_NOME = re.compile(rf"^\s*\[?({T})\]?\s*[-–—]?\s*(.+?)\s*:\s+(.+)$")
# Nome (00:01:02): fala  |  Nome [00:01:02]: fala
RE_LINHA_NOME_T = re.compile(rf"^\s*(.+?)\s*[\(\[]({T})[\)\]]\s*:\s*(.+)$")
# Cabeçalho do DOCX do Teams: "Nome Sobrenome   0:03" (fala na(s) linha(s) seguinte(s))
RE_CAB_NOME_T = re.compile(rf"^\s*(.+?)\s{{1,}}({T})\s*$")
RE_CAB_T_NOME = re.compile(rf"^\s*\[?({T})\]?\s+(.+?)\s*$")
# Google Meet: horário sozinho numa linha a cada ~5 min; as falas seguintes vêm como "Nome: fala"
RE_SO_HORARIO = re.compile(rf"^\s*\[?({T})\]?\s*$")
# Linhas de sistema do Meet que não são fala (fim da reunião, rodapé)
RE_SISTEMA = re.compile(
    r"^(a reunião terminou após|meeting ended after|esta transcrição editável foi gerada|"
    r"this editable transcript was computer generated)", re.I)


CONECTORES_NOME = {"de", "da", "do", "das", "dos", "e", "del", "di", "du", "van", "von", "y"}


def parece_nome(s: str) -> bool:
    """O texto antes ou depois do horário parece nome de falante ("Ana Souza", "Sala de Reunião 3", "<PERSON>",
    "+55 11 3456-7812", "Ana (Cliente)")? Fala que termina com horário ("A carga roda às 10:30") não parece: tem palavra
    minúscula ou pontuação de frase. Sem isto, uma fala assim virava cabeçalho de falante: no Meet a reunião inteira
    ficava sem falas e no DOCX do Teams a fala anterior sumia."""
    s = s.strip()
    if not s or len(s) > 60 or ":" in s or s[0].isdigit() or re.search(r"[,;!?]|\.\s|\.$", s):
        return False
    palavras = re.sub(r"\([^)]*\)", " ", s).split()  # o papel entre parênteses pode ter minúsculas
    return 0 < len(palavras) <= 6 and all(
        w[0].isupper() or w[0] in "<[+" or w[0].isdigit() or w.lower() in CONECTORES_NOME for w in palavras)


def ler_linhas(linhas, avisos):
    """Lê texto simples / parágrafos de DOCX. Retorna eventos (ini, fim, falante, fala)."""
    # DOCX antigo do Stream: falas no estilo VTT dentro do documento
    if any(RE_CUE.match(l) for l in linhas[:200]):
        return ler_vtt("\n".join(linhas))

    eventos = []
    atual = None  # [ini, falante, [falas]]
    preambulo = []

    def fechar():
        nonlocal atual
        if atual and atual[2]:
            eventos.append((atual[0], None, atual[1], limpar_espacos(" ".join(atual[2]))))
        atual = None

    def com_horario(x):
        """A linha tem horário no formato de quem fala (e não uma fala que só menciona um horário)?"""
        m = RE_LINHA_T_NOME.match(x)
        if m and parece_nome(m.group(2)):
            return True
        m = RE_LINHA_NOME_T.match(x)
        if m and parece_nome(m.group(1)):
            return True
        m = RE_CAB_NOME_T.match(x)
        return bool(m and parece_nome(m.group(1)))

    tem_horario = any(com_horario(x.strip()) for x in linhas)
    # Formato Google Meet: só marcas de horário soltas, falas sem horário
    marcas_meet = not tem_horario and any(RE_SO_HORARIO.match(x) for x in linhas)
    hora_marca = None  # última marca de horário vista (Meet)
    for bruta in linhas:
        l = bruta.strip()
        if not l:
            continue
        # Eventos de sistema do Teams ("Fulano parou a transcrição") e do Meet (rodapé): não são falas
        if re.search(r"\b(parou|iniciou|interrompeu|retomou) a (transcri|grava)", l, re.I) or RE_SISTEMA.match(l):
            avisos.append(f"Evento de sistema ignorado (não é fala): {l[:100]}")
            continue
        if marcas_meet:
            m = RE_SO_HORARIO.match(l)
            if m:
                hora_marca = para_segundos(m.group(1))
                continue
            if hora_marca is None:
                # No Meet toda fala vem depois da primeira marca (00:00:00). Antes dela é cabeçalho, inclusive
                # "Participantes: Fulano, Beltrano" (no DOCX vem numa linha só e pareceria a fala de "Participantes").
                preambulo.append(l)
                continue
        m = RE_LINHA_T_NOME.match(l)
        if m and parece_nome(m.group(2)):
            fechar()
            eventos.append((para_segundos(m.group(1)), None, m.group(2).strip(), m.group(3).strip()))
            continue
        m = RE_LINHA_NOME_T.match(l)
        if m and parece_nome(m.group(1)):
            fechar()
            eventos.append((para_segundos(m.group(2)), None, m.group(1).strip(), m.group(3).strip()))
            continue
        m = RE_CAB_NOME_T.match(l)
        if m and parece_nome(m.group(1)):
            fechar()
            atual = [para_segundos(m.group(2)), m.group(1).strip(), []]
            continue
        m = RE_CAB_T_NOME.match(l)
        if m and parece_nome(m.group(2)):
            fechar()
            atual = [para_segundos(m.group(1)), m.group(2).strip(), []]
            continue
        if atual is not None:
            atual[2].append(l)
            continue
        nome, fala = separar_nome_dois_pontos(l)
        if nome and tem_horario and not eventos:
            preambulo.append(l)  # ex.: "Duração: 1h 52m", "Participantes: ..." antes da 1ª fala
        elif nome and not tem_horario:
            eventos.append((hora_marca, None, nome, fala))
        elif nome and eventos:
            ini, fim, n, f = eventos[-1]
            eventos[-1] = (ini, fim, n, f + " " + l)  # linha sem horário no meio: continuação
        elif nome:
            eventos.append((None, None, nome, fala))
        elif eventos:
            # continuação da fala anterior (texto quebrado em várias linhas)
            ini, fim, n, f = eventos[-1]
            eventos[-1] = (ini, fim, n, f + " " + l)
        else:
            preambulo.append(l)
    fechar()
    if marcas_meet:
        avisos.append(
            "Formato Google Meet: a origem só marca o horário a cada ~5 min. Cada fala recebe a última marca "
            "antes dele, ou seja, o horário indica 'a partir de' (a fala real pode ser até ~5 min depois)."
        )
    if preambulo:
        avisos.append(
            f"{len(preambulo)} linha(s) antes da primeira fala foram tratadas como cabeçalho "
            f"do arquivo e não entraram nas falas: {' | '.join(preambulo[:5])}"
            + (" ..." if len(preambulo) > 5 else "")
        )
    return eventos


def paragrafos_docx(caminho: Path):
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(caminho) as z:
        xml = z.read("word/document.xml")
    raiz = ET.fromstring(xml)
    pars = []
    for p in raiz.iter(f"{ns}p"):
        partes = []
        for n in p.iter():
            if n.tag == f"{ns}t" and n.text:
                partes.append(n.text)
            elif n.tag in (f"{ns}tab",):
                partes.append("   ")
            elif n.tag in (f"{ns}br", f"{ns}cr"):
                partes.append("\n")
        texto = "".join(partes)
        pars.extend(texto.split("\n"))
    return pars
