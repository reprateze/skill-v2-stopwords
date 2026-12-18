# Como usar com o Gemini

O fluxo usa três habilidades, uma por etapa, cada uma numa conversa nova. Os scripts rodam no seu computador, entre uma
etapa e outra.

## 1. Criar as habilidades (uma vez)

No Gemini: Habilidades, Criar, Enviar, e escolha cada pasta de `gemini/habilidades/`:

- `requisitos-1-extracao`
- `requisitos-2-consolidacao`
- `requisitos-3-revisao` (opcional)

Se você tinha as seis habilidades da versão anterior (`requisitos-1-preparacao` até `requisitos-4-documento`) ou a
`requisitos-extracao` do skill-v3, desative as que não for usar, para o Gemini não escolher uma delas por engano.
Use o modelo mais forte disponível (Pro, com raciocínio). Mudou um `SKILL.md`? Envie a pasta de novo.
Nesta versão (stopwords) só a `requisitos-2-consolidacao` mudou: ela explica a marca `assunto novo` do recorte. Ela também
serve para o skill-v2 (lá a marca nunca aparece), então para comparar as duas versões basta subir a daqui.

## 2. Rodar uma reunião

O jeito mais simples é o modo ao vivo (`python demo.py nova reuniao.txt --nome "..."`): ele copia cada pedido, abre a
pasta dos anexos e confere cada arquivo baixado. Na mão, os passos são estes:

| Passo | Onde | O que fazer |
|---|---|---|
| Preparação | terminal | `python -m requisitos 0 reuniao.txt --nome "Nome da reunião"` (se tiver roteiro, salve como `execucao-gemini/roteiro.md` antes) |
| Privacidade | você | Preencha `participantes.md` (papel de cada pessoa) e `sigilosos.txt`; depois `python -m requisitos anonimizar` |
| Etapa 1 | Gemini, conversa nova | Anexe os arquivos de `enviar/` e peça: `@requisitos-1-extracao Extraia os requisitos desta reunião: contexto, objetivo, requisitos e pendências.` Depois: `python -m requisitos 1 resposta.txt` |
| Etapa 2 | Gemini, conversa nova | Anexe os arquivos de `enviar/` (agora `extracao.json` e `recorte-chave.md`) e peça: `@requisitos-2-consolidacao Consolide a extração anexada: critérios de aceite, escopo, cobertura do roteiro e falas importantes que ficaram de fora.` Depois: `python -m requisitos 2 resposta.txt` (gera o documento) |
| Etapa 3 (opcional) | Gemini, conversa nova | `python -m requisitos revisao`, anexe os arquivos de `enviar/` e peça: `@requisitos-3-revisao Revise o levantamento anexado contra a transcrição e aponte os problemas.` Depois: `python -m requisitos 3 resposta.txt` |

Dicas que vieram dos testes:

- Chame a habilidade com `@` no pedido. Sem o `@`, o Gemini pode não ativá-la ou escolher outra.
- Cole o pedido com Ctrl+V em vez de digitar.
- Antes de uma demonstração, limpe a pasta Downloads.

## Quando der erro

O fluxo grava `correcao.txt` e já copia o texto. Cole na **mesma conversa** daquela etapa, pegue a nova resposta e
rode o mesmo comando de novo. Esse ciclo é normal: é a conferência fazendo o papel de trava.

Refazer uma etapa invalida as seguintes: elas vão para `rascunhos/substituidos` e precisam ser feitas de novo.

## Resposta longa

As habilidades pedem que o Gemini divida uma resposta longa em vários blocos de código, cada um um JSON completo. O script
junta sozinho. Se ainda assim ele escrever `CONTINUA`, diga "continue" e passe todos os pedaços:
`python -m requisitos 1 r1.txt r2.txt`.

`python -m requisitos status` mostra em que passo você está.

## Glossário (18/12/2026)

Suba o `glossario.md` da raiz do projeto **nos arquivos da habilidade** de extração (e na de consolidação, quando
houver), junto com as habilidades atualizadas. Com ele, a IA usa o termo certo ("Apelis", e não "apeliz") nos textos,
e o trecho citado continua como está na fala. Termo fora do glossário, ou sem glossário, vira a pendência
"Termo a verificar", como antes. Linha com o termo entre colchetes (`[SEPS]`) está a confirmar e é ignorada.

Esse arquivo vai para o Gemini **sem anonimização**: não ponha nele nome de cliente nem termo sigiloso. Termo de um
cliente vai num `glossario.md` dentro da pasta da execução, e o roteiro vai num `roteiro.md` (ou `.txt`) também na
pasta: o `anonimizar` passa os dois pela mesma anonimização da transcrição e o fluxo anexa nas etapas. `.docx` e `.pdf`
não são anexados (não dá para anonimizar): salve como `.md`.
