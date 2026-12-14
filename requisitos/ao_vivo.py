#!/usr/bin/env python3
"""
requisitos.ao_vivo (atalho: demo.py) — o fluxo inteiro com o Gemini web, sem digitar comando a cada etapa.

    python demo.py nova REUNIAO.txt [--nome "Nome"]   começa uma análise e fica acompanhando (modo ao vivo)
    python demo.py exemplo                            começa com a reunião de exemplo (participantes e sigilosos prontos)
    python demo.py                                    volta a acompanhar a análise atual (depois de um Ctrl+C)
    python demo.py onde                               mostra onde parou e copia de novo o pedido
    python demo.py revisao                            depois do documento: revisão independente (opcional), conversa nova
    python demo.py gravada                            plano B: usa a resposta gravada da etapa atual (só na reunião de exemplo)
    python demo.py ARQUIVO...                         processa arquivos de resposta e sai (sem acompanhar)

O fluxo tem uma habilidade por etapa no Gemini, cada uma numa conversa NOVA:
  1. Privacidade (no computador): você preenche o papel de cada pessoa e os termos sigilosos; o script anonimiza.
  2. Etapa 1, extração: lê a reunião inteira e devolve contexto, objetivo, requisitos e pendências.
  3. Etapa 2, consolidação: lê a extração e um recorte da reunião e devolve critérios, escopo e cobertura.
  4. Etapa 3, revisão independente (opcional): lê a reunião e o resultado e só aponta problemas (Anexo E).
Em cada etapa: conversa NOVA, cole o pedido, arraste os anexos e baixe o arquivo que o Gemini gerar.
O demo.py fica de olho na pasta de downloads: cada arquivo baixado é conferido na hora (resolvedor + validador).
  - Reprovou: a correção fica copiada; cole na MESMA conversa e baixe o arquivo novo.
  - O Gemini respondeu só em texto, sem arquivo: clique em copiar na resposta e aperte Enter no terminal.
No fim, o documento é montado por script e abre sozinho.

A análise atual fica em execucoes/.atual.
"""

import hashlib
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from requisitos.plataforma import abrir, copiar, pasta_downloads, preparar_terminal, esperar_enter  # noqa: E402
from requisitos import plataforma as sistema  # noqa: E402
FLUXO = [sys.executable, "-X", "utf8", "-m", "requisitos"]  # o fluxo (requisitos/fluxo.py), rodado da raiz
EXECUCOES = RAIZ / "execucoes"
ATUAL = EXECUCOES / ".atual"
DEMO = RAIZ / "demo"
REUNIAO_EXEMPLO = RAIZ / "testes/reuniao-ruptura/reuniao-ruptura.txt"  # a mesma do gabarito (gerar_reuniao.py)

PEDIDOS = {
    1: "@requisitos-1-extracao Extraia os requisitos desta reunião: contexto, objetivo, requisitos e pendências.",
    2: "@requisitos-2-consolidacao Consolide a extração anexada: critérios de aceite, escopo, cobertura do roteiro "
       "e falas importantes que ficaram de fora.",
    3: "@requisitos-3-revisao Revise o levantamento anexado contra a transcrição e aponte os problemas.",
}
NOMES = {"privacidade": "Privacidade", 1: "Etapa 1: extração", 2: "Etapa 2: consolidação",
         3: "Etapa 3: revisão", "fim": "Documento"}
EXTENSOES = {".md", ".json", ".txt"}

AO_VIVO = False  # muda as instruções: no modo ao vivo não se digita comando


class Parar(Exception):
    """Mensagem para quem está usando. Fora do modo ao vivo encerra; no modo ao vivo só avisa e continua."""


# ------------------------------------------------------------------ cores (só se for terminal)

def _cor(codigo):
    return (lambda t: f"\033[{codigo}m{t}\033[0m") if sys.stdout.isatty() else (lambda t: t)


VERDE, VERMELHO, AMARELO, AZUL, NEGRITO, CINZA = (_cor(c) for c in ("32", "31", "33", "36", "1", "2"))


def colar():
    texto = sistema.colar()
    if texto is None:
        raise Parar("Não consegui ler a área de transferência"
                    + ("." if sistema.WINDOWS else " (precisa de wl-paste ou xclip)."))
    return texto


# ------------------------------------------------------------------ estado

def pasta_atual():
    if not ATUAL.exists():
        raise Parar("Nenhuma análise começada. Rode: python demo.py nova REUNIAO.txt")
    p = Path(ATUAL.read_text(encoding="utf-8").strip())
    if not p.exists():
        raise Parar(f"A pasta {p} não existe mais. Comece de novo: python demo.py nova REUNIAO.txt")
    return p


def etapa_atual(p):
    """Deduz a etapa pelos arquivos (o fluxo só deixa na pasta o que passou na conferência)."""
    if not (p / "privado" / "mapa.json").exists():
        return "privacidade"
    for n in (1, 2):
        if not (p / f"etapa-{n}.json").exists():
            return n
    if (p / ".revisao").exists() and not (p / "etapa-3.json").exists():
        return 3
    return "fim"


def com_revisao(p):
    return (p / ".revisao").exists() or (p / "etapa-3.json").exists()


def progresso(p, etapa):
    seq = ["privacidade", 1, 2] + ([3] if com_revisao(p) else []) + ["fim"]
    atual = seq.index(etapa)
    itens = []
    for i, e in enumerate(seq):
        if i < atual or (e == "fim" and etapa == "fim"):
            itens.append(VERDE("[ok] " + NOMES[e]))
        elif i == atual:
            itens.append(NEGRITO(AZUL("[>>] " + NOMES[e])))
        else:
            itens.append(CINZA("[  ] " + NOMES[e]))
    return "  ".join(itens)


def instruir(p, abrir_pasta=True):
    """Mostra o que fazer agora e deixa o pedido copiado."""
    etapa = etapa_atual(p)
    print("\n" + "-" * 70)
    print(progresso(p, etapa))
    print()
    if etapa == "fim":
        docx = p / "levantamento-requisitos.docx"
        print(VERDE(NEGRITO("PRONTO: documento de requisitos gerado e conferido.")))
        print(f"   {p / 'levantamento-requisitos.md'}")
        if docx.exists():
            print(f"   {docx}")
        print(f"   Falas sem citação: {p / 'falas-sem-citacao.md'}")
        print(f"   Conferência: {p / 'validacao.md'}")
        reais = p / "levantamento-requisitos-nomes-reais.md"
        if reais.exists():
            print(f"   Com os nomes reais (só para uso interno): {reais}")
        if not (p / "etapa-3.json").exists():
            print(CINZA("   Opcional: revisão independente numa conversa nova (Anexo E): python demo.py revisao"))
        return
    if etapa == "privacidade":
        print(NEGRITO("PRIVACIDADE: você preenche, no computador. Nada foi enviado ao Gemini ainda."))
        print("   1. participantes.md: troque cada 'A confirmar' pelo papel da pessoa, ex.: Diretor Comercial (Empresa X)")
        print("   2. sigilosos.txt: tire o '# ' das sugestões que forem sigilosas (empresas, clientes, pessoas de fora)")
        print("      e acrescente o que faltar. Nome de sistema que a análise precisa (ex.: SAP) normalmente fica.")
        print("   " + ("Os dois arquivos foram abertos. Edite, salve e aperte Enter aqui."
                       if AO_VIVO else "Depois rode: python demo.py"))
        return
    n = etapa
    txt = PEDIDOS[n]
    copiou = copiar(txt)
    print(NEGRITO(f"GEMINI, {NOMES[n].upper()}"))
    print(f"   1. Gemini: conversa NOVA, Ctrl+V {'(pedido já copiado)' if copiou else ''}")
    print(f"        {AZUL(txt)}")
    envio = p / "enviar"
    print(f"   2. Arraste os arquivos da janela que abriu: {', '.join(a.name for a in sorted(envio.iterdir()))}")
    if abrir_pasta:
        abrir(envio)
    print("   3. " + ("Baixe o arquivo que o Gemini gerar (ou copie a resposta e aperte Enter). O resto é comigo."
                    if AO_VIVO else "Copie a resposta do Gemini e rode: python demo.py"))


# ------------------------------------------------------------------ comandos

def nova(args, exemplo=False):
    if not args:
        raise Parar("Uso: python demo.py nova REUNIAO.txt [--nome \"Nome da reunião\"]")
    transcricao = Path(args[0]).expanduser().resolve()
    if not transcricao.exists():
        raise Parar(f"Arquivo não encontrado: {transcricao}")
    if "--nome" in args and args.index("--nome") + 1 >= len(args):
        raise Parar("Faltou o nome depois de --nome, ex.: --nome \"Painel de Ruptura\"")
    nome = args[args.index("--nome") + 1] if "--nome" in args else transcricao.stem
    slug = re.sub(r"[^\w\-]+", "-", nome.lower()).strip("-")[:60] or "analise"
    p = EXECUCOES / slug
    if p.exists():
        if not exemplo:
            raise Parar(f"Já existe {p}.\nApague a pasta {p.relative_to(RAIZ)} ou use outro --nome.")
        shutil.rmtree(p)  # a reunião de exemplo recomeça do zero a cada demonstração
    r = subprocess.run(FLUXO + ["0", str(transcricao), "--nome", nome, "--pasta", str(p)],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(r.stdout + r.stderr)
        raise Parar("A etapa 0 falhou (veja acima).")
    ok = r.stdout.splitlines()[0] if r.stdout else ""
    print(VERDE("[ok] Preparação (script): ") + ok.replace("OK: ", "").split(" Saída em")[0])
    if exemplo:
        shutil.copy(DEMO / "participantes.md", p / "participantes.md")
        shutil.copy(DEMO / "sigilosos.txt", p / "sigilosos.txt")
        (p / ".exemplo").write_text("ok\n", encoding="utf-8")
        print(CINZA("   (reunião de exemplo: participantes.md e sigilosos.txt já vêm preenchidos; confira e aperte Enter)"))
    EXECUCOES.mkdir(exist_ok=True)
    ATUAL.write_text(str(p), encoding="utf-8")
    return p


def privacidade(p):
    faltam = re.findall(r"^\|\s*([^|]+?)\s*\|\s*\d+\s*\|\s*A confirmar\s*\|",
                        (p / "participantes.md").read_text(encoding="utf-8"), re.M)
    if faltam:
        raise Parar(f"Falta o papel de: {', '.join(faltam)} (participantes.md). Preencha, salve e "
                    + ("aperte Enter de novo." if AO_VIVO else "rode python demo.py de novo."))
    cod, saida = rodar_passo(p, ["anonimizar"])
    if cod != 0:
        raise Parar("A anonimização falhou (veja acima).")
    print(VERDE("[ok] Transcrição anonimizada no seu computador. Os originais ficaram em privado/ (nunca anexe)."))
    instruir(p)


def rodar_passo(p, args):
    r = subprocess.run(FLUXO + args + ["--pasta", str(p)],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
    saida = r.stdout + r.stderr
    # mostra só o resultado da conferência; as instruções de "próximo passo" quem dá é o demo.py
    for linha in saida.splitlines():
        if linha.startswith((">>> PRÓXIMO", ">>> PRONTO", "!!!", ">>> PRIVACIDADE")):
            break
        if "python -m requisitos" in linha or not linha.strip():
            continue
        if linha.startswith("Resolvedor") and ("OK: 0 " in linha or "não resolvidas" in linha):
            continue  # 0 = etapa sem trechos novos; "não resolvidas" = a lista de problemas aparece logo abaixo
        linha = re.sub(r"Recorte: OK: recorte-chave com (.*?)\. Gravado em.*", r"Recorte-chave para a etapa 2: \1", linha)
        linha = re.sub(r"Resolvedor: OK: (\d+) evidências resolvidas.*", r"\1 citações ligadas a falas reais da reunião", linha)
        linha = re.sub(r"Validador \(([^)]*)\): (Resultado: )?", r"Conferência (\1): ", linha)
        linha = re.sub(r"Revisão: OK: (\d+) fala\(s\)-chave sem citação, (\d+) termo\(s\) a verificar.*",
                       r"Falas importantes sem citação: \1; termos a verificar: \2 (falas-sem-citacao.md)",
                       linha)
        print("   " + linha.strip())
    return r.returncode, saida


def processar(p, arquivos):
    etapa = etapa_atual(p)
    if etapa == "fim":
        instruir(p)
        return
    if etapa == "privacidade":
        privacidade(p)
        return

    arquivos = [Path(a).expanduser() for a in arquivos]  # "~/..." entre aspas não é expandido pelo shell
    faltando = [str(a) for a in arquivos if not a.is_file()]
    if faltando:
        raise Parar("Arquivo não encontrado: " + ", ".join(faltando)
                    + "\nDica: digite o começo do nome e aperte Tab para o terminal completar.")
    textos = [a.read_text(encoding="utf-8-sig") for a in arquivos] if arquivos else [colar()]
    texto = "\n\n".join(textos)
    if not texto.strip():
        raise Parar("A resposta está vazia. Copie (ou baixe) a resposta do Gemini e tente de novo.")
    if texto.strip() in PEDIDOS.values():
        raise Parar("O que está copiado é o PEDIDO. Cole no Gemini, depois copie a RESPOSTA dele.")
    if texto.startswith("O script local apontou problemas"):
        raise Parar("O que está copiado é a CORREÇÃO. Cole na mesma conversa do Gemini e pegue a resposta nova.")
    marca = hashlib.sha1(texto.encode()).hexdigest()
    ultimo = p / ".demo-ultimo"
    if ultimo.exists() and ultimo.read_text() == marca:
        raise Parar("Essa resposta já foi processada. Pegue a resposta nova do Gemini.")
    ultimo.write_text(marca)

    # resposta em pedaços (o Gemini escreveu CONTINUA): guarda e espera o resto
    pedacos = p / "pedacos"
    marca_etapa = pedacos / ".etapa"
    if pedacos.exists() and (not marca_etapa.exists() or marca_etapa.read_text() != str(etapa)):
        shutil.rmtree(pedacos)
    pedacos.mkdir(exist_ok=True)
    marca_etapa.write_text(str(etapa))
    for t in textos:
        (pedacos / f"{len(list(pedacos.glob('*.txt'))) + 1:02d}.txt").write_text(t, encoding="utf-8")
    todos = sorted(str(x) for x in pedacos.glob("*.txt"))
    ultima_linha = (texto.strip().splitlines() or [""])[-1].strip().strip("*`")
    if ultima_linha == "CONTINUA":
        print(AMARELO(f"[..] Pedaço {len(todos)} guardado (o Gemini escreveu CONTINUA)."))
        print("   No Gemini, mande \"continue\" e pegue a próxima parte da resposta.")
        return

    nomes = ", ".join(a.name for a in arquivos) if arquivos else "resposta copiada"
    print(f"\n{NOMES[etapa]}: recebi {nomes}. Conferindo...")
    try:
        cod, saida = rodar_passo(p, [str(etapa)] + todos)
    finally:
        shutil.rmtree(pedacos, ignore_errors=True)

    if "!!! Deu erro" in saida:
        problemas = [l for l in (p / "correcao.txt").read_text(encoding="utf-8").splitlines()
                     if l.startswith(("- ", "| ERRO", "Faltou", "O JSON", "Não achei"))]
        print(VERMELHO(NEGRITO("[ERRO] A conferência reprovou:")))
        for l in problemas[:8]:
            print(VERMELHO("   " + l))
        if len(problemas) > 8:
            print(VERMELHO(f"   ... e mais {len(problemas) - 8}"))
        print("\n   A mensagem de correção JÁ ESTÁ COPIADA: Ctrl+V na MESMA conversa do Gemini.")
        print("   " + ("Depois baixe o arquivo corrigido." if AO_VIVO else "Depois pegue a resposta nova e rode python demo.py."))
        return
    if cod != 0:
        raise Parar("O fluxo falhou (veja a mensagem acima).")
    print(VERDE("[ok] Passou na conferência."))
    instruir(p)


def gravada(p):
    """Plano B da demonstração: resposta real do Gemini gravada para a reunião de exemplo."""
    if not (p / ".exemplo").exists():
        raise Parar("As respostas gravadas são só da reunião de exemplo (python demo.py exemplo).")
    etapa = etapa_atual(p)
    if etapa == 3:
        raise Parar("Não há resposta gravada da revisão (ela é opcional). Rode-a no Gemini ou mostre o documento sem ela.")
    if etapa not in (1, 2):
        raise Parar("Não há resposta gravada para esta etapa." if etapa != "fim" else "A análise já terminou.")
    print(AMARELO(f"[gravada] Usando a resposta gravada da etapa {etapa} (demo/gravadas/etapa-{etapa}.txt)."))
    processar(p, [DEMO / "gravadas" / f"etapa-{etapa}.txt"])


def revisao(p):
    etapa = etapa_atual(p)
    if etapa == 3:  # a revisão já foi pedida antes (ex.: depois de um Ctrl+C): só volta a acompanhar
        return p
    if (p / "etapa-3.json").exists():
        raise Parar("A revisão independente já foi feita: o documento já tem o Anexo E.\n"
                    f"Para refazer, apague {p / 'etapa-3.json'} e rode python demo.py revisao de novo.")
    if etapa != "fim":
        raise Parar("A revisão é feita sobre o documento pronto: termine as etapas 1 e 2 antes.")
    cod, _ = rodar_passo(p, ["revisao"])
    if cod != 0:
        raise Parar("Não consegui preparar a revisão (veja acima).")
    return p


# ------------------------------------------------------------------ modo ao vivo

def foto(pasta):
    out = {}
    for f in pasta.iterdir():
        try:
            if f.is_file():
                st = f.stat()
                out[f] = (st.st_mtime, st.st_size)
        except FileNotFoundError:
            pass  # arquivo temporário do navegador que sumiu no meio
    return out


def parece_resposta(arquivo):
    """Resposta do Gemini tem bloco de código, a linha ARQUIVO: ou um JSON; outros downloads não contam."""
    try:
        texto = arquivo.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return False
    return "```" in texto or "ARQUIVO:" in texto or texto.lstrip().startswith("{")


def ao_vivo(p):
    global AO_VIVO
    AO_VIVO = True
    downloads = pasta_downloads()
    visto = foto(downloads)  # o que já estava lá antes não conta
    instruir(p)
    print(CINZA(f"\n   (acompanhando {downloads} · Enter = usar a resposta copiada · Ctrl+C = sair)"))
    privacidade_aberta = False
    vista = etapa_atual(p)
    while True:
        etapa = etapa_atual(p)
        if etapa != vista:  # avançou por fora (ex.: "python demo.py gravada" em outro terminal)
            instruir(p, abrir_pasta=False)
            vista = etapa
        if etapa == "fim":
            docx = p / "levantamento-requisitos.docx"
            abrir(docx if docx.exists() else p / "levantamento-requisitos.md")
            return
        if etapa == "privacidade" and not privacidade_aberta:
            abrir(p / "participantes.md")
            abrir(p / "sigilosos.txt")
            privacidade_aberta = True

        tecla = esperar_enter(1.0)
        if tecla is None:  # entrada fechada
            return
        if tecla:
            try:
                processar(p, [])  # na privacidade confere o preenchimento; nas etapas usa o que está copiado
            except Parar as e:
                print(AMARELO(f"[!] {e}"))
            visto, vista = foto(downloads), etapa_atual(p)
            continue
        if etapa == "privacidade":
            continue

        agora = foto(downloads)
        novos = [f for f, (m, s) in agora.items()
                 if visto.get(f) != (m, s) and s > 0 and f.suffix.lower() in EXTENSOES]
        if not novos:
            visto = dict(agora)
            continue
        time.sleep(0.8)  # espera o navegador terminar de gravar
        depois = foto(downloads)
        if any(depois.get(f) != agora[f] for f in novos):
            continue  # ainda gravando; olha de novo no próximo ciclo
        respostas = [f for f in novos if parece_resposta(f)]
        for f in novos:
            if f not in respostas:
                print(CINZA(f"   (ignorei {f.name}: não parece resposta do Gemini)"))
        if not respostas:
            visto = foto(downloads)
            continue
        try:
            processar(p, sorted(respostas, key=lambda f: agora[f][0]))
        except Parar as e:
            print(AMARELO(f"[!] {e}"))
        visto, vista = foto(downloads), etapa_atual(p)


# ------------------------------------------------------------------ entrada

def main():
    preparar_terminal()
    args = sys.argv[1:]
    try:
        if args and args[0] in ("-h", "--help", "ajuda"):
            print(__doc__)
        elif args and args[0] == "nova":
            ao_vivo(nova(args[1:]))
        elif args and args[0] == "exemplo":
            ao_vivo(nova([str(REUNIAO_EXEMPLO), "--nome", "Painel de Ruptura de Estoque"], exemplo=True))
        elif args and args[0] == "onde":
            instruir(pasta_atual())
        elif args and args[0] == "revisao":
            ao_vivo(revisao(pasta_atual()))
        elif args and args[0] == "gravada":
            gravada(pasta_atual())
        elif args:
            processar(pasta_atual(), args)
        else:
            ao_vivo(pasta_atual())
    except Parar as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        print("\nParei de acompanhar. Para continuar de onde parou: python demo.py")


if __name__ == "__main__":
    main()
