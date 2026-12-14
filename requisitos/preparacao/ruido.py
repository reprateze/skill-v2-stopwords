"""
requisitos.preparacao.ruido — decide se uma fala inteira é ruído certo (muleta, logística da reunião,
saudação). Regra conservadora: fala com número, negação ou marcador nunca sai.
"""

import re

from .leitura import RE_MARCADOR
from .stopwords import motivo_stopwords


# ---------------------------------------------------------------- ruído mecânico (conservador)
# Só sai fala INTEIRA, e só quando é certamente ruído: muleta/concordância sem resposta, logística de áudio e
# vídeo, ou saudação/despedida pura. Fala com número ou negação nunca sai. Respostas curtas ("sim", "não",
# "isso", "ok", "fechado", "combinado") nunca saem: podem responder uma pergunta. O ID removido não é reusado
# (a numeração fica com um buraco) e cada remoção vai para limpeza.md, com o texto: nada some em silêncio.

MULETAS = {"uhum", "aham", "hum", "hm", "hmm", "hã", "ahn", "ãh", "éh", "ah", "risos", "peraí", "pera"}
SAUDACAO = {"tchau", "valeu", "obrigado", "obrigada", "obrigadão", "até", "mais", "logo", "a", "o", "e",
            "bom", "boa", "dia", "tarde", "noite", "viagem", "abraço", "abraços", "falou", "gente", "pessoal",
            "todos", "vocês", "pra", "para", "semana", "próxima", "ótimo", "ótima", "final", "de"}
GATILHO_SAUDACAO = {"tchau", "valeu", "obrigado", "obrigada", "bom", "boa", "abraço", "falou"}
# Logística só conta quando é sobre a própria reunião, em 1ª/2ª pessoa ("tão me ouvindo?", "caiu minha internet").
# Frases sobre o sistema ("o app abre a câmera", "a internet da loja é ruim") não casam.
LOGISTICA = re.compile(
    r"\b(t[aã]o|est[aã]o|t[aá]|consegue[m]?|d[aá] pra)\s+me\s+(ouvi\w*|escut\w*|ver|vendo)\b|"
    r"\bouvindo sim\b|\bme (ouve|escuta)m?\s*\?|"
    r"\b(vou|deixa eu|posso|t[oô]|estou)\s+(compartilh\w+)\s+(a\s+|minha\s+)?tela\b|"
    r"\b(veem|v[eê]em|v[eê]|enxerga\w*)\s+(a\s+)?minha\s+tela\b|"
    r"\bcortando\b.*\b(seu|teu|meu|o)\s+(áudio|audio|som|voz)\b|"
    r"\b(vou|deixa eu)\s+(lig\w+|deslig\w+|abr\w+|fech\w+)\s+(a\s+|minha\s+)?c[aâ]mera\b|"
    r"\b(meu|seu|teu)\s+microfone\b|\bt[aá]\s+(no\s+mudo|mutad[oa])\b|"
    r"\bcaiu\s+(a\s+|minha\s+)?(conex\w+|internet|chamada)\b|\bminha\s+internet\b|\b(eu\s+travei|travou\s+aqui)\b|"
    r"\b(entrou|saiu|voltou)\s+(na|da)\s+(reuni\w+|chamada)\b", re.I)
NEGACAO = re.compile(r"\b(não|nao|nunca|nenhum|nenhuma|jamais|nada|nem)\b", re.I)


def motivo_ruido(texto: str, nomes=frozenset()):
    """Devolve o motivo se a fala inteira for ruído certo; senão None (fica)."""
    palavras = re.findall(r"[\wÀ-ÿ]+", texto.lower())
    if not palavras:
        return None
    if re.search(r"\d", texto) or NEGACAO.search(texto) or RE_MARCADOR.search(texto):
        return None
    if all(w in MULETAS for w in palavras):
        return "muleta ou concordância sem conteúdo"
    if len(palavras) <= 10 and LOGISTICA.search(texto):
        return "logística da reunião (áudio, vídeo, tela, conexão)"
    if len(palavras) <= 12 and any(w in GATILHO_SAUDACAO for w in palavras) \
            and all(w in SAUDACAO or w in MULETAS or w in nomes for w in palavras):
        return "saudação ou despedida"
    return None


def marcar_ruido(blocos, stopwords=None, min_conteudo=1):
    """stopwords: conjunto de stopwords.carregar() para ligar o filtro de stopwords (versão de teste);
    None deixa só as regras de ruído certo acima (igual ao skill-v2)."""
    nomes = frozenset(w for b in blocos for w in re.findall(r"[\wÀ-ÿ]+", (b["falante"] or "").lower()))
    for i, b in enumerate(blocos):
        if "ruido" not in b:  # na anonimização vale a marcação feita no texto original (Etapa 0)
            b["ruido"] = motivo_ruido(b["texto"], nomes) or ""
            if not b["ruido"] and stopwords is not None:
                anterior = blocos[i - 1]["texto"] if i and not blocos[i - 1]["ruido"] else ""
                b["ruido"] = motivo_stopwords(b["texto"], stopwords, nomes, min_conteudo, anterior) or ""
    return [b for b in blocos if b["ruido"]]
