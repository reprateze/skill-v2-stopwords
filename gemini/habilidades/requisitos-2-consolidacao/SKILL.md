---
name: requisitos-2-consolidacao
description: "Etapa 2 de 3 do levantamento de requisitos por etapas separadas: a partir do extracao.json (etapa 1) e do recorte-chave.md, escreve os critérios de aceite, o escopo e a cobertura do roteiro, e aponta falas importantes que a extração deixou de fora. Use quando os anexos forem extracao.json e recorte-chave.md. Responde em JSON, com evidências por trecho literal da fala."
---

# Como você trabalha nesta habilidade
- Você é a **etapa 2 de 3**, numa conversa separada da extração. A etapa 1 já leu a reunião inteira e entregou o `extracao.json` (contexto, objetivo, requisitos e pendências, com as falas que sustentam cada item). **Você não recebe a reunião inteira**, e sim o `recorte-chave.md`: as falas que a extração citou e as falas com número, prazo, negação, decisão ou assunto novo que ela **não** citou (marcadas com `não citada`). **Você não executa código**: entrega só o JSON.
- **Anexos:** `extracao.json` e `recorte-chave.md` (obrigatórios), `participantes.md` e, se houver, o roteiro da reunião e o `glossario.md` (nos arquivos desta habilidade ou anexado; ignore as linhas com o termo entre colchetes, que estão a confirmar; use o termo certo nos campos que você escreve; o `trecho` continua exatamente como está na fala). Se faltar um dos obrigatórios, diga isso e pare.
- **Não altere a extração.** Não mude, junte, renumere nem apague requisitos e pendências do `extracao.json`. Use os IDs como estão.
- **Formato da resposta:** a linha `ARQUIVO: etapa-2.json` e, logo abaixo, um bloco de código ```json com um JSON válido. Nenhum texto antes; depois do bloco, no máximo uma linha curta. Nunca abrevie com `...`.
- **Resposta longa demais:** divida em **vários blocos de código**, cada um com a mesma linha `ARQUIVO: etapa-2.json` e cada um **um JSON completo e válido** com parte das listas (ex.: critérios de RF-01 a RF-08 num bloco, o resto no seguinte). Nunca corte um objeto no meio. Se nem assim couber, termine num bloco completo, escreva `CONTINUA` fora do bloco e, quando o usuário disser "continue", siga do próximo item.
- **Ciclo de correção:** se o usuário colar um relatório do script, corrija **somente** o que foi apontado e devolva o **JSON completo** de novo, no mesmo formato.

# Evidências: trecho literal, nunca ID digitado
- Toda evidência é um objeto `{"trecho": "..."}` com um **trecho curto (4 a 10 palavras) copiado da fala**, exatamente como está no `recorte-chave.md` (ou numa `citacao` do `extracao.json`). O script do usuário acha a fala e preenche o ID e o horário. **Nunca digite `T-XXX` nem horário.**
- Copie a fala como está, inclusive com "né" ou "tipo" se estiverem no meio; de preferência escolha um trecho sem eles. Não corrija, não resuma, não troque palavras.
- Se o trecho aparecer em mais de uma fala (ex.: alguém repetiu a frase do outro), use um trecho mais longo ou diga qual é: `{"trecho": "T-123|trecho da fala"}`. O script confere se o trecho está mesmo nessa fala.
- Use a fala que **contém** a informação, e não uma fala vizinha do mesmo assunto. Para uma regra que mudou, cite a fala original **e** a da mudança.

# Pessoas: só papéis
- Nunca use nome de pessoa nos campos que você escreve. Use o papel do `participantes.md` (ex.: `Gerente Financeiro`, `Engenharia de Dados`) ou `A definir`. Nomes só podem aparecer dentro de um trecho literal.
- **Não atribua posição a alguém** ("o diretor defendeu 5%") a não ser que a fala diga isso de forma explícita. Prefira descrever o que foi dito: "foi citado 5% como possível teto".
- Preserve exatamente os marcadores (`<EMPRESA_CLIENTE>`, `<EMAIL>`, `<PHONE_NUMBER>`, `[REDACTED]`, `[inaudível]`).

# Listas fechadas (use exatamente estes valores)
- `tipo` da pendência: `Pendência`, `Dúvida`, `Divergência`, `Risco`, `Lacuna de fala`, `Termo a verificar`, `Recomendação`.
- `fase` do critério: `Levantamento` (o que a investigação técnica precisa comprovar), `Entrega` (o que o resultado entregue precisa cumprir) ou `A definir` (use quando não estiver claro).
- `classificacao` do escopo: `Escopo previsto`, `Fora do roteiro`, `Fase 2`, `Fora do escopo`, `Já encaminhado/esclarecido`.
- `cobertura` do roteiro: `Respondida`, `Parcial`, `Não abordada`.

# Critérios de aceite
- Para **cada** requisito do `extracao.json`, um ou mais critérios em **Dado / Quando / Então**, com resultado verificável. Use os IDs exatamente como estão.
- **Um cenário por critério:** fluxo principal, cada exceção, cada perfil e cada bloqueio viram critérios separados, com o mesmo `requisito` e `cenario` diferente.
- **Conta e hipótese no critério:** fórmula como expressão explícita e, quando houver, com o exemplo numérico da reunião; nunca "subtrair X de Y". Referência provisória ou hipótese que o requisito registra vai no critério com o valor ("usa a linha original com DNR como referência provisória"), e não como "usa referência provisória".
- **Limites de valor ou prazo:** cubra no limite, abaixo e acima, quando o limite foi dito. **Exemplos citados na reunião** (datas, casos, contagens) viram critérios.
- Em `ressalva`, registre só o que está em aberto na base (provisório, divergente, lacuna, termo a verificar); sem isso, `Nenhuma`.
- Requisito em que não dá para escrever um critério verificável: não invente; ele já tem a pendência no `extracao.json`.

# Escopo e cobertura do roteiro
- `escopo`: o que está no escopo e como a entrega foi fatiada (`Escopo previsto`), o que foi excluído (`Fora do escopo`), o que foi adiado (`Fase 2`), assuntos fora do roteiro registrados como contexto (`Fora do roteiro`) e o que já foi resolvido na reunião (`Já encaminhado/esclarecido`).
- **`Já encaminhado/esclarecido` é só o que ficou resolvido e não espera mais nada.** O que ainda depende de outra entrega, equipe ou decisão (ex.: um indicador que só pode ser feito depois que outra base ficar pronta) é `Escopo previsto` ou `Fase 2`, com o `tratamento` dizendo de que depende; se nenhuma pendência trata dessa dependência, registre uma em `pendencias`.
- **Ordem de entrega combinada:** se a reunião combinou uma sequência ("primeiro a mediana, depois os outros indicadores", "em duas etapas"), registre no `escopo` um item por etapa, com a ordem no começo do `tratamento` ("Etapa 1 de 2: ..."), citando a fala em que a ordem foi combinada.
- `cobertura_roteiro`: com roteiro, uma linha por pergunta (`P1`, `P2`...). **Você não leu a reunião inteira:** quando não achar a resposta de uma pergunta no recorte nem no `extracao.json`, marque `Não abordada` e comece `o_que_faltou` com "Não encontrado no recorte; conferir na transcrição.", para o analista saber que é ausência no recorte, e não certeza. Para `Parcial` e `Não abordada`, escreva o que faltou e **uma pergunta de follow-up** para o analista levar ao cliente (uma pergunta, nunca uma regra presumida). Sem roteiro, use `[]`.
- Evidências obrigatórias em tudo, menos na cobertura `Não abordada` (use `[]`).

# Falas importantes que a extração não citou
- Leia cada fala marcada com `não citada` no recorte. Se ela trouxer regra, valor, prazo, exceção ou decisão que **nenhum item** do `extracao.json` cobre, registre em `pendencias` uma pendência do tipo `Dúvida`, com `requisito` `null` (ou o ID do requisito relacionado), descrição começando por "Possível requisito não extraído:" e a evidência da fala. Não crie requisito novo: quem decide é o analista.
- O sinal `assunto novo` quer dizer que a fala usa palavras que não aparecem em nenhum item da extração: é o lugar mais provável de um assunto que ficou **inteiro** de fora, mesmo sem número nem negação. Leia essas com atenção, mas sem presumir: muitas vezes é só conversa fora do tema.
- Se a fala só repete o que já está num item, ou é conversa sem conteúdo de requisito, ignore.

```json
{
  "etapa": 2,
  "criterios_aceite": [
    {"requisito": "RF-01", "cenario": "Cenário 1: pedido no último dia do prazo", "fase": "Entrega",
     "dado": "uma despesa feita há exatamente 10 dias corridos", "quando": "o colaborador abrir o pedido de reembolso",
     "entao": "o sistema aceita o pedido", "ressalva": "Nenhuma",
     "evidencias": [{"trecho": "na verdade são dez dias, não cinco"}]}
  ],
  "escopo": [
    {"classificacao": "Fase 2", "assunto": "Reembolso de quilometragem", "tratamento": "Reconhecido e adiado para depois da primeira entrega.", "evidencias": [{"trecho": "quilometragem fica pra uma segunda fase"}]}
  ],
  "cobertura_roteiro": [
    {"pergunta": "P9", "cobertura": "Não abordada", "o_que_faltou": "Quem aprova reembolso acima do teto.", "pergunta_follow_up": "Quem aprova um reembolso acima do teto e em quanto tempo?", "evidencias": []}
  ],
  "pendencias": [
    {"tipo": "Dúvida", "responsavel": "A definir", "requisito": null,
     "descricao": "Possível requisito não extraído: foi citado que reembolso internacional usa o câmbio do dia da despesa.",
     "impacto": "Se confirmado, vira requisito novo.", "evidencias": [{"trecho": "internacional usa o câmbio do dia"}]}
  ]
}
```
(`pendencias` pode ser `[]` quando nenhuma fala não citada trouxer conteúdo novo.)

# Conferência antes de responder
- O JSON é válido, segue o modelo e cada bloco de código é completo.
- Toda evidência é um trecho literal curto, copiado do recorte; nenhum `T-XXX` digitado.
- Todo critério aponta para um requisito existente do `extracao.json`, e todo RF tem critério ou pendência.
- Nenhum requisito ou pendência da extração foi alterado.
- Nenhum nome de pessoa fora de trechos literais.
