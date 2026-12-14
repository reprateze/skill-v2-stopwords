# skill-v2-stopwords: etapas separadas + filtro de stopwords (teste)

Cópia do [skill-v2](https://github.com/reprateze/skill-v2) (ramo `etapas-separadas`, commit `a9f3605`) para testar a
sugestão da gestora: **usar stopwords para tirar, antes da IA, as falas que não dizem nada**. Todo o resto (habilidades,
resolvedor, validador, documento) é igual ao skill-v2. O que mudou está na seção
[Filtro de stopwords](#filtro-de-stopwords-o-que-esta-versao-testa).

---

Gera o documento de levantamento de requisitos a partir da transcrição de uma reunião do Google Meet, para o analista
não precisar rever a gravação. A IA (Gemini, por habilidades) trabalha em **etapas separadas, cada uma numa conversa
própria**. Scripts Python locais conferem cada trecho citado e montam o documento.

## Stopwords: o que esta versão testa

Stopword é palavra que sozinha não diz nada sobre o sistema: artigo, preposição, pronome, muleta ("né", "tipo",
"então"), saudação ("oi", "bom dia"). Esta versão usa as stopwords em três lugares. **Fora isso, o fluxo, as conferências
e o documento são os do skill-v2**, e `--sem-stopwords` reproduz o skill-v2 arquivo por arquivo (conferido no fluxo
inteiro com as respostas gravadas).

### 1. Filtro antes da IA (preparação)

Depois das regras de ruído do skill-v2, sai a fala **inteira** que, tirando as stopwords
(`requisitos/texto/stopwords-pt.txt`) e os nomes dos participantes, não tem nenhuma palavra de conteúdo. Vai para
o `limpeza.md` com o motivo "só stopwords". **Nunca sai:** fala com número, negação, `<MARCADOR>`, pergunta,
confirmação/decisão ("Fechado.", "Certo.", "Pode.") ou que **responde a uma pergunta** ("Tudo bem." depois de "Posso
gravar?" é consentimento, e o Gemini citou essa fala; pergunta que já saiu como ruído, como "tão me ouvindo?", não
protege a resposta).

As stopwords não são apagadas de dentro das falas: a IA cita trecho literal e o resolvedor procura esse trecho.

### 2. Assunto novo (recorte da etapa 2 e revisão do analista)

Depois da etapa 1, o `pontos_chave.py` procura as falas não citadas com palavras de conteúdo que **não aparecem em
nenhum lugar da extração**. É o jeito de achar o assunto que a extração esqueceu por inteiro, que nem sempre tem número
ou negação ("no Sul a gente tem muito problema de produto vencido na prateleira"). Para ordenar, além da lista
principal ele ignora as palavras de `requisitos/texto/stopwords-assunto-pt.txt` (verbos e substantivos genéricos de conversa, números
por extenso), que **nunca cortam fala**: só deixam de contar como "palavra nova".

As mais novas (no mínimo 5, ou 10% das falas não citadas):
- entram no `recorte-chave.md` marcadas `não citada: assunto novo`; a habilidade `requisitos-2-consolidacao` sabe o que
  fazer com elas (**reenvie a habilidade no Gemini**);
- ganham uma seção no `falas-sem-citacao.md` e uma linha no Anexo C do documento, para o analista.

A lista também traz o papo fora do assunto (futebol, almoço, conexão caiu): o analista vê, mas nada é cortado.

### 3. Negação por stopwords (recorte da etapa 2 e revisão do analista)

O sinal "negação" do `pontos_chave.py` só reconhecia uma lista fixa ("não pode", "não vai", "não tem"...). Agora conta
também o **"não" seguido, em até 3 palavras, de uma palavra de conteúdo** (fora das duas listas de stopwords e dos
nomes): "Isso **não estava na proposta**?", "Vendedor **não gosta de gastar plano**", "**não dá pra vender**".
"Não sei se isso...", "Não, tá bom, pode seguir." continuam de fora, porque depois do "não" só vem stopword. Como os
outros sinais, não corta nada: só põe a fala no recorte da etapa 2 (marcada `não citada: negação`) e na lista do
`falas-sem-citacao.md`. A habilidade da etapa 2 já trata a marca `negação`: não precisa reenviar.

É a mudança que mais trouxe falas do gabarito para o recorte por texto a mais (tabela abaixo), e pegou o T-247 do I10,
o item que a extração da Força de Vendas esqueceu por inteiro e que o assunto novo não pegava.

### Opções

| Opção (`python -m requisitos 0 ...`) | Efeito |
|---|---|
| (nenhuma) | filtro, assunto novo e negação por stopwords ligados, mínimo 1 palavra de conteúdo |
| `--sem-stopwords` | desliga os três: igual ao skill-v2 |
| `--min-conteudo N` | a fala precisa de N palavras de conteúdo para ficar (só para experimento) |

`python -m requisitos.preparacao.stopwords saida/falas.json` mostra o que o filtro tiraria;
`python -m requisitos.conferencia.pontos_chave ... --sem-assunto-novo` gera o recorte sem stopwords (sem assunto novo
e com a negação da lista fixa).

### Medição (14/12/2026)

Refazer: `python testes/medir_stopwords.py` e `python testes/medir_assunto_novo.py`. Os casos que viraram regra
("Tudo bem." depois de pergunta fica, "Tá ótimo." sai, "Fechado." fica, a lista que corta não tem palavra de
confirmação) estão em `testes/test_stopwords.py`: rode `python -m unittest discover -s testes` antes de mexer nas listas. Extrações usadas: a resposta
gravada da Ruptura e a da rodada A1 da Força de Vendas (`testes/forca-de-vendas/extracao-gemini-a1.json`).

**Filtro** (falas a mais que saem; perdas = itens do gabarito que pedem para a fala ficar):

| `--min-conteudo` | Ruptura | Força de Vendas | Itens perdidos |
|---|---|---|---|
| **1 (padrão)** | 2 falas, 0,2% do texto | 5 falas, 0,2% | **nenhum** |
| 2 | 1,2% | 0,6% | B12, B21, B26, I7, I8 (FdV); A4, A8 (Ruptura) |
| 3 | 2,5% | 1,2% | os de cima e B14, B27, E2, F13, F5 |

**Assunto novo e negação por stopwords** (recorte da etapa 2, sem → com stopwords):

| | Ruptura | Força de Vendas |
|---|---|---|
| Item que a extração esqueceu por inteiro | E4 (produto vencido): **1º da lista** do assunto novo (e agora também com o sinal de negação) | I10 (divergência sobre a proposta): fora da lista do assunto novo; **T-247 entra no recorte pela negação** |
| Recorte da etapa 2 | 76% → 81% do texto | 80% → 84% |
| Falas do gabarito fora do recorte | 6 → 3 | 24 → 18 |
| Falas do gabarito nas 40 mais fortes do `falas-sem-citacao.md` | — | 13 → 17 |

Só a negação por stopwords, por cima do assunto novo: Ruptura 4 → 3 falas fora (+0,5% do texto), Força de Vendas
23 → 18 (+1,9%). O I10 não é assunto novo, é um conflito sobre um assunto que a extração tem ("integração",
"proposta"): contar palavras novas não pega isso; a negação ("não estava na proposta") pega.

Contexto de custo: somando as três etapas da Ruptura, o texto da reunião é ~27% do que vai para o Gemini; os JSONs
(`extracao.json`, `requisitos.json`) são ~71%. O filtro economiza ~0,3% do total; o assunto novo custa ~+1% e melhora
o que a etapa 2 vê.

### O que foi testado e ficou de fora

- **Apagar stopwords de dentro das falas:** quebra a citação literal e tira negações ("não").
- **Mínimo de 2 ou mais palavras de conteúdo:** perde regras (tabela acima).
- **Recorte por BM25 com a extração:** o que a extração esqueceu não se parece com ela; ficou pior que o atual.
- **TextTiling (Hearst, 1997) para cortar trechos fora do assunto:** a segmentação acha os trechos certos, mas
  classificar "fora do assunto" por vocabulário confunde papo com requisito novo citado uma vez (cortou o limite do
  conector, itens C9, C10, F8, ou o encerramento, A4); no máximo 1% do texto. O papel útil dele (mostrar o papo
  paralelo) ficou com o assunto novo, sem cortar nada.
- **Pôr no recorte a fala vizinha curta (até N palavras de conteúdo):** as falas do gabarito que ficavam fora eram
  quase todas respostas curtas ("Hoje é por item.", "Assim pode."), mas a regra traz muito "Isso.", "Ok.": na Ruptura,
  +5,5% do texto para 1 fala a mais; com N = 4 ou 5, o recorte passa de 90% e perde o sentido.
- **Pôr no recorte a confirmação curta logo depois de uma fala do recorte:** 2 falas do gabarito em 17 trazidas.
- **Ordenar o assunto novo por palavra que se repete em 2+ falas, ou pela proporção de palavras novas:** melhora uma
  reunião e piora a outra (Ruptura 2 → 4 acertos em 5; Força de Vendas 4 → 3 em 16). Com só duas reuniões, ficou a
  ordenação atual.
- **Avisar evidência sem nenhuma palavra de conteúdo em comum com o item:** as 5 que marcaria (Força de Vendas; 0 na
  Ruptura) estão todas certas (contexto, "Vamos fazer assim: a gente fecha esse número..."): só alarme falso.
- **Negação por stopwords só com a lista que corta:** mesmo ganho no recorte, mas "isso", "pode" (que não estão nela)
  contavam como conteúdo depois do "não"; com as duas listas, uma fala a menos e 17 (não 16) do gabarito no topo da lista.

## Fluxo

```
Transcrição do Meet (.txt ou .docx)
  -> [script]  Preparação: numera as falas ([T-001]...) e tira só ruído certo (cumprimentos, teste de áudio, despedidas)
               e, nesta versão, as falas sem palavra de conteúdo depois de tirar as stopwords
  -> [script]  Privacidade: nomes viram papéis, termos sigilosos viram <MARCADOR>, e-mail/telefone/CPF/CNPJ saem
  -> [Gemini]  Etapa 1, extração (conversa nova): lê a reunião inteira e devolve contexto, objetivo, requisitos e pendências
  -> [script]  Confere a extração e monta o recorte-chave (nesta versão, com as falas de assunto novo)
  -> [Gemini]  Etapa 2, consolidação (conversa nova): lê a extração e o recorte-chave, não a reunião inteira, e devolve
               critérios de aceite, escopo, cobertura e falas importantes que a extração deixou de fora
  -> [script]  Confere e monta o documento padrão (Markdown e Word), sem IA
  -> [Gemini]  Etapa 3, revisão independente (opcional, conversa nova): lê a reunião e o resultado e só aponta problemas
  -> [script]  Confere os apontamentos e monta o documento de novo, com o Anexo E
  -> [analista] Revisão pelo Anexo A, pelo Anexo E e pelo falas-sem-citacao.md
```

| Etapa | Habilidade | Anexos | O que devolve |
|---|---|---|---|
| 1 | `requisitos-1-extracao` | `transcricao.md`, `participantes.md` | contexto, objetivo, requisitos, pendências |
| 2 | `requisitos-2-consolidacao` | `extracao.json`, `recorte-chave.md`, `participantes.md` | critérios de aceite, escopo, cobertura, pendências de "possível requisito não extraído" |
| 3 (opcional) | `requisitos-3-revisao` | `transcricao.md`, `requisitos.json`, `participantes.md` | apontamentos: omissão, status, valor, interpretação, evidência |

Por que cada etapa é assim:

- **A reunião vai inteira, num arquivo só.** Não há partes nem cortes de tempo.
- **A consolidação não relê a reunião.** Ela recebe o `recorte-chave.md`: as falas que a extração citou e as falas com
  número, prazo, negação ou decisão que a extração não citou. A tarefa dela inclui olhar essas falas e apontar o que
  pode ter ficado de fora. É o "segundo olhar" que a separação em etapas oferece.
- **A revisão independente** é uma leitura nova, sem o histórico da extração. Ela não altera nada: cada apontamento
  vai para o Anexo E e o analista decide. É opcional porque custa uma segunda leitura da reunião.
- **O documento sai de script.** O que está no documento é exatamente o que passou na conferência.
- **Trecho literal, nunca ID digitado.** O modelo copia um trecho curto da fala (`{"trecho": "..."}`) e o
  o resolvedor acha a fala e põe `[T-034] [00:05:00]`. Trecho que não existe não passa.

O limite dos scripts: eles conferem que cada citação existe e aponta para a fala certa, não que a interpretação está certa.
Por isso existem a revisão independente e a revisão do analista.

## O código

O código é um pacote Python, `requisitos/`, dividido pelo momento do fluxo em que cada parte trabalha:

| Pasta / módulo | O que faz |
|---|---|
| `preparacao/` | Antes da IA. `leitura`: lê o Meet (TXT ou DOCX), o Teams (VTT/DOCX) ou texto. `falas`: junta e numera as falas. `ruido`: decide o que é ruído certo. `stopwords`: as regras do filtro de stopwords (esta versão). `transcricao`: grava a transcrição numerada e o `limpeza.md`. `anonimizacao`: troca nomes e termos sigilosos antes de qualquer envio e, no fim, devolve os termos reais numa cópia do documento (`--restaurar`) |
| `texto/` | Usado pelas duas fases (esta versão): as listas `stopwords-pt.txt` (corta) e `stopwords-assunto-pt.txt` (só ordena), e `palavras`: o que é palavra, marcador, negação e palavra de conteúdo, para o filtro e o assunto novo enxergarem igual |
| `conferencia/` | Depois da IA. `respostas`: lê a resposta do Gemini (em pedaços, cortada ou sem as cercas). `resolvedor`: troca cada trecho citado pelo ID e horário da fala. `validador/`: confere IDs, horários, citações, listas fechadas e a coerência do JSON. `pontos_chave`: falas importantes que nenhum item citou e, nesta versão, as de assunto novo |
| `documento/` | Sem IA. `gerador`: monta o documento padrão a partir do JSON conferido. `word`: Markdown para Word (LibreOffice ou, no Windows, o próprio Word) |
| `fluxo.py` | Chama os módulos na ordem certa depois de cada resposta e prepara os anexos do passo seguinte (`python -m requisitos`) |
| `ao_vivo.py` | Modo ao vivo: acompanha a pasta de downloads, copia os pedidos e confere cada resposta (`python demo.py`) |
| `plataforma.py` | O que muda entre Windows e Linux: área de transferência, abrir arquivo, pasta de downloads |

Regras da organização:
- **Cada módulo faz uma coisa.** Os de `preparacao/`, `conferencia/` e `documento/` não sabem que o Gemini existe: recebem
  arquivos e devolvem arquivos. Quem conhece as etapas é o `fluxo.py`; quem conhece a tela e os downloads é o `ao_vivo.py`.
- **Uma fase não importa outra.** `preparacao/`, `conferencia/` e `documento/` não importam umas das outras; o que duas
  fases usam igual fica em `texto/`, que não importa nada do projeto.
- **Cada módulo roda sozinho**, para testar ou usar fora do fluxo: `python -m requisitos.conferencia.validador --help`.
- **Sem dependências externas**: só a biblioteca padrão do Python 3.8+, para rodar em qualquer computador da empresa.

## Como usar

Precisa de Python 3.8 ou mais novo (o código usa só o que existe no 3.8). Não há dependências externas. Antes da primeira vez, crie as três habilidades no
Gemini (veja `gemini/COMO-USAR.md`).

### Modo ao vivo (recomendado)

```bash
python demo.py nova reuniao.txt --nome "Nome da reunião"
python demo.py revisao        # opcional, depois do documento: revisão independente
```

O terminal para na privacidade (você preenche o papel de cada pessoa e os termos sigilosos e aperta Enter) e depois
acompanha a pasta de downloads. Em cada etapa ele copia o pedido e abre a pasta com os anexos: no Gemini é abrir uma
conversa nova, Ctrl+V, arrastar os arquivos e baixar a resposta. Se a conferência reprovar, a correção já fica copiada
para colar na mesma conversa. No fim, o Word abre sozinho.

Para ver o fluxo com a reunião de exemplo: `python demo.py exemplo`. Plano B, sem Gemini: `python demo.py gravada` em
outro terminal (veja `demo/LEIA-ME.md`).

No Windows, use `py -3` no lugar de `python`, no PowerShell, dentro da pasta do projeto.

### Linha de comando

```bash
python -m requisitos 0 reuniao.txt --nome "Nome da reunião" --pasta execucoes/minha-reuniao
# preencher participantes.md e sigilosos.txt
python -m requisitos anonimizar --pasta execucoes/minha-reuniao
python -m requisitos 1 resposta-etapa-1.txt --pasta execucoes/minha-reuniao
python -m requisitos 2 resposta-etapa-2.txt --pasta execucoes/minha-reuniao   # gera o documento
python -m requisitos revisao --pasta execucoes/minha-reuniao                  # opcional
python -m requisitos 3 resposta-etapa-3.txt --pasta execucoes/minha-reuniao   # documento com o Anexo E
```

## O documento

Seções 1 a 6 (contexto e objetivo, escopo, regras de negócio, requisitos não funcionais, critérios de aceite,
pendências) e os anexos: A (pontos de atenção), B (cobertura do roteiro), C (notas de rastreabilidade), D (texto de cada
fala citada) e E (apontamentos da revisão independente, quando ela roda). Sai anonimizado e, para uso interno, com os
nomes reais.

## Limites conhecidos

- O uso do Gemini é manual: duas ou três conversas, colando ou baixando cada resposta.
- As respostas gravadas da demonstração (`demo/gravadas/`) cobrem as etapas 1 e 2; não há revisão gravada.
- O recorte-chave da reunião de teste de ruptura ficou com 75% do texto: numa reunião densa, a consolidação lê quase
  tanto quanto leria a reunião inteira. Ele não tem teto de tamanho, de propósito; o tamanho aparece no cabeçalho.
- Na cobertura do roteiro, "Não abordada" quer dizer "não encontrado no recorte": o texto avisa para conferir na
  transcrição.
- Reuniões acima de 2h rodam do mesmo jeito, mas nunca foram medidas contra gabarito. O script avisa.
- A anonimização troca só o que está em `participantes.md` e `sigilosos.txt`. Nome que ninguém marcou passa.
- Os horários do Google Meet são aproximados: o Meet só marca o horário a cada ~5 minutos.
- No Windows, o modo ao vivo e a conversão para Word pelo próprio Word foram adaptados, mas não testados numa máquina real.

## Estrutura

```
demo.py                     atalho do modo ao vivo (python demo.py exemplo)
requisitos/                 o código (pacote Python)
  texto/                    palavras e as duas listas de stopwords (usado pela preparação e pela conferência)
  preparacao/               leitura, falas, ruido, stopwords, transcricao, anonimizacao
  conferencia/              respostas, resolvedor, validador/, pontos_chave
  documento/                gerador, word
  fluxo.py                  o fluxo passo a passo (python -m requisitos)
  ao_vivo.py                modo ao vivo
  plataforma.py             Windows e Linux
gemini/                     habilidades e guia de uso
demo/                       reunião de exemplo, arquivos de privacidade e respostas gravadas
testes/                     reuniões de teste com gabarito, testes automáticos (test_stopwords.py) e as medições
```

Transcrições e execuções (`execucao*/`, `execucoes/`, incluindo as pastas `privado/`) ficam fora do repositório, pelo
`.gitignore`. A versão anterior desta mesma abordagem (seis habilidades, reunião dividida em partes, documento escrito
pela IA) está na tag `v2-antes-simplificacao`.
