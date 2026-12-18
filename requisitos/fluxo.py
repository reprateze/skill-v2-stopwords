#!/usr/bin/env python3
"""
requisitos.fluxo — faz a ponte entre as habilidades do Gemini e os scripts locais (fluxo de etapas separadas).

Cada etapa é uma habilidade própria, numa conversa NOVA do Gemini:
  etapa 1  requisitos-1-extracao      lê a reunião inteira: contexto, objetivo, requisitos e pendências
  etapa 2  requisitos-2-consolidacao  lê o extracao.json e o recorte-chave (não a reunião inteira):
                                      critérios de aceite, escopo, cobertura e falas importantes que ficaram de fora
  etapa 3  requisitos-3-revisao       opcional: revisão independente; lê a reunião e o requisitos.json e só aponta
Depois de cada etapa, este script:
  1. guarda a resposta bruta em respostas/;
  2. separa os blocos de código JSON (aceita a resposta dividida em vários blocos ou com CONTINUA) e junta;
  3. roda o resolvedor (troca {"trecho": ...} por ID e horário da fala) e o validador no conjunto até aqui;
  4. se der erro: grava correcao.txt (e copia) com a mensagem para colar NA MESMA conversa;
  5. se passar: prepara a pasta enviar/ da etapa seguinte; depois da etapa 2 monta o documento (Markdown e Word);
     depois da etapa 3, monta de novo com o Anexo E (apontamentos da revisão).

Comandos (a resposta pode ser arquivo ou "-" para ler da entrada padrão):
  python -m requisitos 0 TRANSCRICAO [--nome "Nome da reunião"]   script: numera as falas e tira só ruído certo
                                   [--sem-stopwords] [--min-conteudo N]  (stopwords e assunto novo: ligados, mínimo 1)
  python -m requisitos anonimizar                                  depois de preencher participantes.md e sigilosos.txt
  python -m requisitos 1 RESPOSTA...                              etapa 1 (extração)
  python -m requisitos 2 RESPOSTA...                              etapa 2 (consolidação) e documento
  python -m requisitos revisao                                     prepara os anexos da etapa 3 (opcional)
  python -m requisitos 3 RESPOSTA...                              etapa 3 (revisão) e documento com o Anexo E
  python -m requisitos documento                                   remonta o documento a partir das etapas aprovadas
  python -m requisitos status                                      o que já foi feito e o que falta

Privacidade: nada vai para o Gemini antes do "anonimizar" (nomes viram papéis, termos sigilosos viram <MARCADOR>).
Os originais ficam em privado/ (nunca anexe). No fim sai também o documento com os termos reais (-nomes-reais).
Opção --pasta (padrão: ./execucao-gemini). Coloque o roteiro como roteiro.md (ou .txt) e, se quiser, um glossario.md dentro da pasta ANTES do anonimizar:
eles passam pela mesma anonimização da transcrição (.docx e .pdf não vão: salve como .md). O glossário
do projeto (glossario.md na raiz) não passa por aqui: suba-o nos arquivos da habilidade no Gemini.
Sem dependências externas.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from requisitos import plataforma as sistema  # noqa: E402  (área de transferência e terminal, Windows ou Linux)
from requisitos.conferencia.respostas import blocos_json, juntar, so_erros  # noqa: E402

PREPARAR = "requisitos.preparacao.transcricao"
RESOLVER = "requisitos.conferencia.resolvedor"
VALIDAR = "requisitos.conferencia.validador"
ANONIMIZAR = "requisitos.preparacao.anonimizacao"
PONTOS = "requisitos.conferencia.pontos_chave"
DOCUMENTO = "requisitos.documento.gerador"
EXPORTAR = "requisitos.documento.word"
LIMITE_TESTADO_SEG = 2 * 3600  # acima disso o fluxo funciona, mas não foi medido contra gabarito

# etapa: (nome, habilidade, listas obrigatórias, arquivo aprovado, o que a IA lê para achar os trechos)
ETAPAS = {
    1: ("extração", "requisitos-1-extracao", ["contexto", "requisitos", "pendencias"], "etapa-1.json",
        "transcricao.md"),
    2: ("consolidação", "requisitos-2-consolidacao", ["criterios_aceite", "escopo", "cobertura_roteiro"],
        "etapa-2.json", "recorte-chave.md"),
    3: ("revisão independente", "requisitos-3-revisao", ["apontamentos"], "etapa-3.json", "transcricao.md"),
}
SAIDAS_FINAIS = ("requisitos.json", "validacao.md", "falas-sem-citacao.md", "levantamento-requisitos.md",
                 "levantamento-requisitos.docx", "levantamento-requisitos-nomes-reais.md",
                 "levantamento-requisitos-nomes-reais.docx")

MSG_CORRECAO = (
    "O script local apontou problemas na etapa {n}. Corrija SOMENTE os itens abaixo, copiando os trechos "
    "literalmente do {fonte} anexado, e devolva o JSON COMPLETO da etapa {n} no mesmo formato "
    "(linha ARQUIVO: etapa-{n}.json + bloco de código). Não resuma nem omita o que já estava certo.\n\n"
)


class Fluxo:
    def __init__(self, pasta: Path):
        self.p = pasta
        self.saida = pasta / "saida"

    def roteiro(self):
        """Roteiro e glossário já anonimizados: o anonimizar grava em saida/ (.docx e .pdf não vão)."""
        return [a for a in (self.saida / "roteiro.md", self.saida / "glossario.md") if a.exists()]

    def ok(self, n):
        return (self.p / ETAPAS[n][3]).exists()

    def enviar(self, n, arquivos):
        destino = self.p / "enviar"
        if destino.exists():
            shutil.rmtree(destino)
        destino.mkdir(parents=True)
        for a in arquivos:
            shutil.copy(a, destino / a.name)
        print(f"\n>>> PRÓXIMO: etapa {n} ({ETAPAS[n][0]}), conversa NOVA no Gemini, com @{ETAPAS[n][1]} no pedido, "
              f"anexando os arquivos de:\n    {destino}")
        for a in sorted(destino.iterdir()):
            print(f"      - {a.name}")
        print(f"    Depois: python -m requisitos {n} resposta.txt")


# Roda um módulo do pacote como programa. "-I" isola: nada da pasta da análise (que tem arquivos baixados) é
# importado por engano; por isso a raiz do projeto entra no caminho de import aqui, e não pela pasta atual.
_INICIO = ("import runpy, sys; sys.path.insert(0, %r); m = sys.argv.pop(1); "
           "runpy.run_module(m, run_name='__main__', alter_sys=True)" % str(RAIZ))


def rodar(cmd, cwd):
    """cmd = [módulo, argumentos...], ex.: [VALIDAR, "--base", "saida/falas.json"]."""
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", _INICIO] + [str(c) for c in cmd], cwd=cwd,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def para_seg(h):
    n = [int(x) for x in h.split(":")] if h else []
    return n[0] * 3600 + n[1] * 60 + n[2] if len(n) == 3 else None


# ------------------------------------------------------------------ respostas da IA


def ler_respostas(caminhos, f: Fluxo, rotulo):
    textos = [sys.stdin.read() if c == "-" else Path(c).read_text(encoding="utf-8-sig") for c in caminhos]
    pasta = f.p / "respostas"
    pasta.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    (pasta / f"{rotulo}-{marca}.txt").write_text("\n\n=====\n\n".join(textos), encoding="utf-8")
    return textos


def correcao(f: Fluxo, n, relatorio: str):
    texto = MSG_CORRECAO.format(n=n, fonte=ETAPAS[n][4]) + relatorio.strip() + "\n"
    (f.p / "correcao.txt").write_text(texto, encoding="utf-8")
    copiou = " (já copiada para a área de transferência)" if sistema.copiar(texto) else ""
    print(f"\n!!! Deu erro. Cole na MESMA conversa do Gemini a mensagem de {f.p / 'correcao.txt'}{copiou}.")
    print("    Depois rode este mesmo comando de novo com a nova resposta.")


def validar(f: Fluxo, arquivos, rotulo, extra=()):
    cod, out = rodar([VALIDAR, "--base", "saida/falas.json", "--preparada", "saida/transcricao.md",
                      "--relatorio-preparacao", "saida/limpeza.md"] + list(arquivos) + list(extra), f.p)
    resumo = re.search(r"Resultado: .*", out)
    print(f"Validador ({rotulo}): {resumo.group(0).replace('**', '') if resumo else out[-300:]}")
    return cod, out


def mostrar_avisos(relatorio_validador: str):
    """Avisos que o analista precisa ver (não bloqueiam): requisito em aberto sem pendência ligada."""
    avisos = [l.split("|")[4].strip() for l in relatorio_validador.splitlines()
              if l.startswith("| AVISO") and "nenhuma pendência aponta" in l]
    if avisos:
        print(f"    Aviso: {len(avisos)} requisito(s) em aberto sem pendência ligada (entram no Anexo A):")
        for av in avisos[:6]:
            print(f"      - {av.split(' e nenhuma')[0]}")


def conjunto(f: Fluxo, ate, rascunho=None):
    """Junta as etapas aprovadas até 'ate'. Os apontamentos da revisão entram como apontamentos_revisao.
    rascunho: a etapa 'ate' ainda em conferência (arquivo em rascunhos/), que substitui a aprovada."""
    def arq(n):
        return rascunho if (rascunho and n == ate) else f.p / ETAPAS[n][3]
    d = juntar([json.loads(arq(n).read_text(encoding="utf-8")) for n in (1, 2) if n <= ate and arq(n).exists()])
    if ate >= 3 and arq(3).exists():
        rev = json.loads(arq(3).read_text(encoding="utf-8"))
        d["apontamentos_revisao"] = rev.get("apontamentos", [])
    d.pop("etapa", None)
    d.pop("apontamentos", None)
    d["reuniao"] = json.loads((f.saida / "falas.json").read_text(encoding="utf-8"))["reuniao"]
    return d


# ------------------------------------------------------------------ etapas


def etapa0(f: Fluxo, a):
    cmd = [PREPARAR, Path(a.args[0]).resolve(), "--saida", f.saida]
    if a.nome:
        cmd += ["--nome-reuniao", a.nome]
    if a.sem_stopwords:
        cmd += ["--sem-stopwords"]
    cmd += ["--min-conteudo", a.min_conteudo]
    f.p.mkdir(parents=True, exist_ok=True)
    cod, out = rodar(cmd, f.p)
    print(out)
    if cod != 0:
        sys.exit(1)
    shutil.copy(f.saida / "participantes.md", f.p / "participantes.md")
    falas = json.loads((f.saida / "falas.json").read_text(encoding="utf-8"))["falas"]
    seg = [s for s in (para_seg(b["inicio"]) for b in falas) if s is not None]
    if seg and seg[-1] > LIMITE_TESTADO_SEG:
        print(f"AVISO: reunião com mais de 2h ({falas[-1]['inicio']}). O fluxo roda igual (a IA lê tudo de uma vez), "
              "mas só foi medido contra gabarito em reuniões de até 1h30: revise com mais cuidado.")
    cod, out = rodar([ANONIMIZAR, f.p, "--sugerir"], f.p)
    print(out)
    print(f"\n>>> PRIVACIDADE (antes de qualquer envio ao Gemini), na pasta {f.p}:")
    print("    1. participantes.md: troque cada 'A confirmar' pelo papel/área da pessoa (ex.: Diretor Comercial (Empresa X))")
    print("    2. sigilosos.txt: tire o '# ' dos termos sigilosos (empresas, clientes, pessoas de fora) ou acrescente outros")
    print("    Depois: python -m requisitos anonimizar")


def anonimizar(f: Fluxo, a):
    cod, out = rodar([ANONIMIZAR, f.p], f.p)
    print(out)
    if cod != 0:
        sys.exit(1)
    shutil.copy(f.saida / "transcricao.md", f.p / "transcricao.md")
    f.enviar(1, [f.p / "transcricao.md", f.p / "participantes.md"] + f.roteiro())


def extra_pontos(f: Fluxo):
    """Etapa 0 com --sem-stopwords: o pontos_chave também não procura assunto novo (fica igual ao skill-v2)."""
    dados = json.loads((f.saida / "falas.json").read_text(encoding="utf-8"))
    return ["--sem-assunto-novo"] if dados.get("filtro_stopwords", "desligado") == "desligado" else []


def preparar_etapa2(f: Fluxo):
    """Recorte-chave + extração aprovada: é o que a consolidação recebe (não a reunião inteira)."""
    cod, out = rodar([PONTOS, "--transcricao", "saida/transcricao.md", "--json", ETAPAS[1][3],
                      "--recorte", "recorte-chave.md"] + extra_pontos(f), f.p)
    print(f"Recorte: {out}")
    shutil.copy(f.p / ETAPAS[1][3], f.p / "extracao.json")
    f.enviar(2, [f.p / "extracao.json", f.p / "recorte-chave.md", f.p / "participantes.md"] + f.roteiro())


def preparar_revisao(f: Fluxo, a=None):
    if not (f.p / "requisitos.json").exists():
        sys.exit("A revisão é feita sobre o documento pronto: termine as etapas 1 e 2 antes.")
    (f.p / ".revisao").write_text("ok\n", encoding="utf-8")
    f.enviar(3, [f.p / "transcricao.md", f.p / "requisitos.json", f.p / "participantes.md"])


def etapa(f: Fluxo, n, a):
    nome, _, chaves, arquivo, _ = ETAPAS[n]
    for anterior in range(1, min(n, 3)):
        if not f.ok(anterior):
            sys.exit(f"A etapa {anterior} ainda não passou na conferência. Termine-a antes da etapa {n}.")
    if n == 3 and not (f.p / "requisitos.json").exists():
        sys.exit("A revisão é feita sobre o documento pronto: termine as etapas 1 e 2 antes.")
    dicts, erro = blocos_json(unidade="etapa", textos=ler_respostas(a.args, f, f"etapa-{n}"))
    if erro:
        correcao(f, n, erro)
        return
    d = juntar(dicts)
    faltam = [k for k in chaves if not isinstance(d.get(k), list)]
    if n == 1:
        if not isinstance(d.get("objetivo"), dict):
            faltam.append("objetivo (objeto com levantamento e entrega)")
        if not isinstance(d.get("demanda_de_dados"), bool):
            faltam.append("demanda_de_dados (true ou false)")
    if faltam:
        outra = d.get("etapa")
        dica = f" A resposta parece ser da etapa {outra}." if outra and outra != n else ""
        correcao(f, n, f"Faltou no JSON da etapa {n}: {', '.join(faltam)}.{dica}")
        return
    if n == 2 and isinstance(d.get("requisitos"), list):
        correcao(f, n, "A etapa 2 não altera a extração: devolva só criterios_aceite, escopo, cobertura_roteiro e "
                       "pendencias (as novas), sem a lista de requisitos.")
        return
    (f.p / "rascunhos").mkdir(exist_ok=True)
    rasc = f.p / "rascunhos" / arquivo
    rasc.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    resolvido = f.p / "rascunhos" / ("resolvido-" + arquivo)
    resolvido.unlink(missing_ok=True)
    cod, out = rodar([RESOLVER, rasc, "--base", "saida/transcricao.md", "--saida", resolvido.relative_to(f.p),
                      "--saida-relatorio", "correcao-resolvedor.md"], f.p)
    print(f"Resolvedor: {out.splitlines()[0] if out else ''}")
    if cod != 0:
        correcao(f, n, out)
        return
    # confere o conjunto até aqui (critério aponta para requisito da extração, apontamento para item existente...)
    parcial = f.p / "rascunhos" / "conjunto.json"
    parcial.write_text(json.dumps(conjunto(f, n, resolvido), ensure_ascii=False, indent=2), encoding="utf-8")
    cod, out = validar(f, [parcial.relative_to(f.p)], f"etapas 1 a {n}" if n > 1 else "etapa 1")
    if cod != 0:
        correcao(f, n, so_erros(out))
        com_erro = f.p / "rascunhos" / "com-erro"
        com_erro.mkdir(exist_ok=True)
        shutil.move(str(resolvido), str(com_erro / arquivo))  # reprovado não substitui o que já estava aprovado
        return
    shutil.move(str(resolvido), str(f.p / arquivo))
    print(f"Etapa {n} ({nome}) OK.")
    if n == 1:
        mostrar_avisos(out)
    for depois in range(n + 1, 4):  # refez uma etapa: as seguintes foram feitas sobre a versão antiga
        velho = f.p / ETAPAS[depois][3]
        if velho.exists():
            substituidos = f.p / "rascunhos" / "substituidos"
            substituidos.mkdir(exist_ok=True)
            shutil.move(str(velho), str(substituidos / velho.name))
            print(f"    (a etapa {depois} anterior foi para rascunhos/substituidos: faça-a de novo)")
    if n < 3:
        (f.p / ".revisao").unlink(missing_ok=True)
        for velho in SAIDAS_FINAIS:
            if n < 2 and (f.p / velho).exists():
                (f.p / velho).unlink()
    if n == 1:
        preparar_etapa2(f)
        return
    documento(f, a)


def documento(f: Fluxo, a):
    if not (f.ok(1) and f.ok(2)):
        sys.exit("Faltam etapas aprovadas: rode python -m requisitos status.")
    (f.p / "requisitos.json").write_text(json.dumps(conjunto(f, 3), ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    cod, out = validar(f, ["requisitos.json"], "conjunto final", ["--saida-relatorio", "validacao.md"])
    if cod != 0:
        print(so_erros(out))
        sys.exit("O conjunto final tem erro (veja acima). Corrija a etapa indicada e rode a etapa de novo.")
    cod, out = rodar([PONTOS, "--transcricao", "saida/transcricao.md", "--json", "requisitos.json",
                      "--saida", "falas-sem-citacao.md"] + extra_pontos(f), f.p)
    print(f"Revisão: {out}")
    cod, out = rodar([DOCUMENTO, "requisitos.json", "--saida", "levantamento-requisitos.md",
                      "--validacao", "validacao.md", "--revisao", "falas-sem-citacao.md",
                      "--transcricao", "saida/transcricao.md"], f.p)
    print(out)
    if cod != 0:
        sys.exit(1)
    cod, out = validar(f, ["levantamento-requisitos.md"], "documento")
    if cod != 0:
        print("    ATENÇÃO: o documento tem referência que não bate com a transcrição; veja:\n" + so_erros(out))
    print(f"\n>>> PRONTO: {f.p / 'levantamento-requisitos.md'}")
    cod, out = rodar([EXPORTAR, "levantamento-requisitos.md"], f.p)
    print("    " + (out if cod == 0 else "Word (.docx) não gerado: " + out))
    if (f.p / "privado" / "mapa.json").exists():  # versão com os termos sigilosos de volta (fica só no computador)
        cod, out = rodar([ANONIMIZAR, f.p, "--restaurar", "levantamento-requisitos.md"], f.p)
        if cod == 0:
            cod2, _ = rodar([EXPORTAR, "levantamento-requisitos-nomes-reais.md"], f.p)
            print("    Com os termos reais (não compartilhe fora da empresa): levantamento-requisitos-nomes-reais.md"
                  + (" e .docx" if cod2 == 0 else ""))
    print("    Revise começando pelo Anexo A e pelo falas-sem-citacao.md.")
    if not f.ok(3):
        print("    Opcional: revisão independente numa conversa nova: python -m requisitos revisao")


def status(f: Fluxo, a):
    itens = [("Preparação (script)", f.saida / "falas.json"), ("Privacidade", f.p / "privado" / "mapa.json")]
    itens += [(f"Etapa {n}: {ETAPAS[n][0]}" + (" (opcional)" if n == 3 else ""), f.p / ETAPAS[n][3]) for n in ETAPAS]
    itens += [("Documento", f.p / "levantamento-requisitos.md")]
    for rot, c in itens:
        print(f"[{'x' if c.exists() else ' '}] {rot}")


def main():
    sistema.preparar_terminal()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etapa", choices=["0", "anonimizar", "1", "2", "3", "revisao", "documento", "status"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--pasta", default="execucao-gemini", help="pasta de trabalho (padrão: ./execucao-gemini)")
    ap.add_argument("--nome", help="nome da reunião (etapa 0)")
    ap.add_argument("--sem-stopwords", action="store_true",
                    help="sem o filtro de stopwords e sem o assunto novo (igual ao skill-v2, para comparar)")
    ap.add_argument("--min-conteudo", type=int, default=1,
                    help="etapa 0: palavras de conteúdo que a fala precisa ter para ficar (padrão: 1)")
    a = ap.parse_args()
    f = Fluxo(Path(a.pasta).resolve())
    if a.etapa in ("0", "1", "2", "3") and not a.args:
        ap.error(f"a etapa {a.etapa} precisa de um arquivo (ou '-'); veja o uso no topo do arquivo")
    if a.etapa in ("1", "2", "3"):
        return etapa(f, int(a.etapa), a)
    {"0": etapa0, "anonimizar": anonimizar, "revisao": preparar_revisao, "documento": documento,
     "status": status}[a.etapa](f, a)


if __name__ == "__main__":
    main()
