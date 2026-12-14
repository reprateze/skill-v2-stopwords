"""
requisitos.preparacao.transcricao — Etapa 0 (determinística, sem IA) do fluxo de requisitos.

Converte a transcrição bruta da reunião (Google Meet em TXT ou DOCX, Teams em VTT ou DOCX, ou texto)
em falas numeradas com IDs fixos [T-XXX] e horário de início [HH:MM:SS].
Tira só o ruído certo (ruido.py) e, nesta versão, a fala que só tem stopwords (stopwords.py); --sem-stopwords
desliga o filtro e deixa igual ao skill-v2.
Os IDs gerados aqui são a referência oficial de rastreabilidade: as skills
seguintes NUNCA renumeram, apenas citam.

Saídas (na pasta --saida):
  transcricao.md        -> o que vai para a IA: uma fala por linha, sem o ruído mecânico
  transcricao-base.md   -> todas as falas, inclusive as removidas (referência)
  limpeza.md            -> falas removidas pelo script, com motivo e texto (fica no computador)
  falas.json           -> base para o resolvedor e o validador
  participantes.md      -> tabela para o analista preencher o papel/área de cada pessoa

Uso:
  python -m requisitos.preparacao.transcricao reuniao.txt --saida saida/
  python -m requisitos.preparacao.transcricao reuniao.vtt --saida saida/ --sem-stopwords
  python -m requisitos.preparacao.transcricao reuniao.docx --saida saida/ --max-fala-seg 120

Sem dependências externas (somente biblioteca padrão do Python 3.8+).
"""

import argparse
import json
import sys
from pathlib import Path

from .falas import FALANTES_COMPARTILHADOS, cabecalho, eh_compartilhado, eh_marcador, juntar_em_blocos, linha_bloco
from .leitura import SEM_NOME, ler_linhas, ler_vtt, para_segundos, paragrafos_docx
from .ruido import marcar_ruido
from ..texto.palavras import carregar as carregar_stopwords
from .stopwords import PREFIXO as PREFIXO_STOPWORDS


def gravar(saida: Path, nome_reuniao, blocos, avisos, stopwords=None, min_conteudo=1, filtro=None):
    """Grava falas.json (todos), transcricao-base.md (todos), transcricao.md (sem o ruído: é o que vai para a IA),
    limpeza.md (o que saiu e por quê) e participantes.md. Devolve (n_mantidos, n_removidos).
    stopwords: conjunto que liga o filtro de stopwords. filtro: descrição já gravada num falas.json (a anonimização
    regrava tudo a partir dele, com a marcação pronta, e precisa manter a mesma descrição no limpeza.md)."""
    if filtro is None:
        filtro = f"ligado, mínimo {min_conteudo}" if stopwords is not None else "desligado"
    saida.mkdir(parents=True, exist_ok=True)
    for antigo in (saida / "partes").glob("parte-*.md") if (saida / "partes").exists() else []:
        antigo.unlink()  # análises antigas
    removidos = marcar_ruido(blocos, stopwords, min_conteudo)
    mantidos = [b for b in blocos if not b["ruido"]]

    corpo = "\n\n".join(linha_bloco(b) for b in blocos) + "\n"
    (saida / "transcricao-base.md").write_text(
        cabecalho(nome_reuniao, blocos, "Transcrição base (completa)") + corpo, encoding="utf-8"
    )
    extra = (f"Removidos pelo script: {len(removidos)} fala(s) de ruído (a numeração tem buracos de propósito; "
             f"lista em limpeza.md)\n" if removidos else "")
    (saida / "transcricao.md").write_text(
        cabecalho(nome_reuniao, mantidos, "Transcrição da reunião", extra)
        + "\n\n".join(linha_bloco(b) for b in mantidos) + "\n", encoding="utf-8")

    linhas = ["# Limpeza feita pelo script (Etapa 0)", f"Reunião: {nome_reuniao}", "",
              f"{len(removidos)} de {len(blocos)} falas saíram da transcrição enviada à IA. Regra: só sai a fala "
              "inteira que é certamente ruído; fala com número, negação ou marcador nunca sai, e respostas curtas "
              "(sim, não, isso, ok, fechado) ficam."
              + f" Filtro de stopwords: {filtro}"
              + ("; sai também a fala sem palavra de conteúdo depois de tirar as stopwords e os nomes (motivo "
                 f"'{PREFIXO_STOPWORDS}'); pergunta e confirmação/decisão ficam." if filtro != "desligado" else "."),
              "",
              "| Fala | Horário | Motivo | Texto original |", "|---|---|---|---|"]
    linhas += [f"| {b['id']} | {b['inicio']} | {b['ruido']} | {b['texto'].replace('|', '/')} |" for b in removidos]
    (saida / "limpeza.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")

    dados = {
        "reuniao": nome_reuniao,
        "total_falas": len(blocos),
        "avisos": avisos,
        "filtro_stopwords": filtro,
        "falas": [
            {k: b[k] for k in ("id", "inicio", "fim", "falante", "texto", "ruido")} for b in blocos
        ],
    }
    (saida / "falas.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")

    participantes = list(dict.fromkeys(b["falante"] for b in blocos))
    linhas = [
        "# Participantes: preencher o papel/área de cada pessoa antes do envio",
        f"Reunião: {nome_reuniao}",
        "",
        "| Nome (como na transcrição) | Nº de falas | Papel / Área (preencher) |",
        "|---|---|---|",
    ]
    for p in participantes:
        n = sum(1 for b in blocos if b["falante"] == p)
        linhas.append(f"| {p} | {n} | A confirmar |")
    (saida / "participantes.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return len(mantidos), len(removidos)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entrada", help="arquivo .vtt, .docx, .txt ou .md")
    ap.add_argument("--saida", default="saida", help="pasta de saída (padrão: saida/)")
    ap.add_argument("--nome-reuniao", help="nome da reunião (padrão: nome do arquivo)")
    ap.add_argument("--max-fala-seg", type=int, default=120,
                    help="tempo máximo de uma fala ao juntar falas seguidas da mesma pessoa (padrão: 120)")
    ap.add_argument("--falante-compartilhado", action="append", default=[], metavar="NOME",
                    help="nome de falante usado por várias pessoas (microfone de sala); nunca juntar suas falas. "
                         "Nomes com 'Sala', 'Room' ou 'Reunião' já são tratados assim.")
    ap.add_argument("--sem-stopwords", action="store_true",
                    help="desliga o filtro de stopwords (fica igual ao skill-v2, para comparar)")
    ap.add_argument("--stopwords", help="outra lista de stopwords (padrão: requisitos/texto/stopwords-pt.txt)")
    ap.add_argument("--min-conteudo", type=int, default=1,
                    help="palavras de conteúdo que a fala precisa ter para ficar (padrão: 1; 2 ou mais já "
                         "perdeu regras nos gabaritos)")
    a = ap.parse_args()

    FALANTES_COMPARTILHADOS.update(a.falante_compartilhado)
    entrada = Path(a.entrada)
    if not entrada.exists():
        sys.exit(f"Arquivo não encontrado: {entrada}")
    avisos = []
    ext = entrada.suffix.lower()
    if ext == ".docx":
        eventos = ler_linhas(paragrafos_docx(entrada), avisos)
    else:
        texto = entrada.read_text(encoding="utf-8-sig", errors="replace")
        if ext == ".vtt" or texto.lstrip().startswith("WEBVTT"):
            eventos = ler_vtt(texto)
        else:
            eventos = ler_linhas(texto.splitlines(), avisos)

    if not eventos:
        sys.exit("Nenhuma fala reconhecida. Confira o formato do arquivo.")
    if all(e[0] is None for e in eventos):
        avisos.append("A origem não tem horários: as falas saem sem [HH:MM:SS] (não inventar horários).")
    anon = sorted({e[2] for e in eventos if eh_marcador(e[2])})
    if anon:
        avisos.append(
            f"Nome de falante anonimizado na origem ({', '.join(anon)}): não dá para saber se é a mesma pessoa, "
            "então essas falas não foram juntadas. Prefira pseudônimos consistentes no Presidio "
            "(ex.: PESSOA_01) ou anonimize depois deste script."
        )
    comp = sorted({e[2] for e in eventos if eh_compartilhado(e[2])})
    if comp:
        avisos.append(
            f"Falante compartilhado (microfone de sala): {', '.join(comp)}. Várias pessoas falam com esse nome, "
            "então as falas não foram juntadas. Confirme quem é quem no participantes.md."
        )
    sem_nome = sum(1 for e in eventos if e[2] == SEM_NOME)
    if sem_nome:
        avisos.append(f"{sem_nome} fala(s) sem nome de falante na origem: marcadas como '{SEM_NOME}'.")

    blocos = juntar_em_blocos(eventos, a.max_fala_seg, avisos)
    stopwords = None if a.sem_stopwords else carregar_stopwords(*filter(None, [a.stopwords]))
    mantidos, removidos = gravar(Path(a.saida), a.nome_reuniao or entrada.name, blocos, avisos, stopwords,
                                 a.min_conteudo)
    por_stopwords = sum(1 for b in blocos if b["ruido"].startswith(PREFIXO_STOPWORDS))

    print(f"OK: {len(blocos)} falas numeradas ({blocos[0]['id']} a {blocos[-1]['id']}); "
          f"{removidos} de ruído removido(s) (ver limpeza.md), {mantidos} vão para a IA. Saída em {a.saida}/")
    print("Filtro de stopwords: " + (f"{por_stopwords} dessas fala(s) saíram por ele." if stopwords is not None
                                     else "desligado (--sem-stopwords)."))
    for av in avisos:
        print(f"AVISO: {av}")


if __name__ == "__main__":
    main()
