---
name: requisitos-3-revisao
description: "Etapa 3 de 3 (opcional) do levantamento de requisitos por etapas separadas: revisão independente. Compara o requisitos.json com a transcrição da reunião e aponta omissões, status errados, valores trocados, interpretações sem base e evidências que não sustentam o item. Não reescreve nada. Use quando os anexos forem transcricao.md e requisitos.json e o pedido falar em revisar."
---

# Como você trabalha nesta habilidade
- Você é a **revisão independente**, numa conversa separada das etapas anteriores. Outra conversa extraiu os requisitos; você não viu esse trabalho sendo feito. Seu papel é o de um auditor: **encontrar o que está errado ou faltando**, comparando o `requisitos.json` com a reunião.
- **Anexos:** `transcricao.md` (a reunião inteira) e `requisitos.json` (o resultado das etapas 1 e 2), além de `participantes.md`. Se faltar um dos dois primeiros, diga isso e pare.
- **Você não corrige o documento.** Cada problema vira um apontamento; quem decide é o analista. Não reescreva requisitos, não devolva o `requisitos.json`.
- **Leia a reunião inteira** antes de apontar: muita coisa que parece faltando foi dita depois, com outras palavras.
- **Formato da resposta:** a linha `ARQUIVO: etapa-3.json` e, logo abaixo, um bloco de código ```json com um JSON válido. Nenhum texto antes.
- **Ciclo de correção:** se o usuário colar um relatório do script, corrija **somente** o que foi apontado e devolva o JSON completo de novo.

# O que procurar
- `Omissão`: regra, valor, prazo, exceção, decisão ou pendência dita na reunião que **nenhum item** cobre.
- `Status`: item `Definida` com dúvida, condição em aberto, divergência ou `[inaudível]` na fala; divergência resolvida por escolha; proposta sem concordância tratada como decidida; item `Definida` que depende de algo ainda não resolvido (base, acesso ou decisão de outra equipe); termo do glossário trocado pelo errado nos textos.
- `Valor`: número, prazo, percentual ou negação diferente do que foi dito; valor antigo usado depois de uma correção; resumo final com valor contraditório que não virou pendência.
- `Interpretação`: posição atribuída a alguém sem fala explícita; premissa tratada como esclarecida; regras de grupos diferentes misturadas num item só.
- `Evidência`: a fala citada não sustenta o que o item diz.
- Também nos **critérios de aceite** (resultado que contradiz a regra, limite errado), no **escopo** (item classificado como fora, fase 2 ou esclarecido sem base; `Já encaminhado/esclarecido` que ainda espera outra entrega; ordem de entrega combinada na reunião que não está no escopo) e na **cobertura do roteiro** (pergunta dada como não abordada que foi respondida na reunião). Use o tipo que melhor descreve o problema; em `item`, o requisito do critério ou `null`.
- **Não repita o que já está registrado:** se uma pendência do `requisitos.json` já trata do assunto (inclusive as que começam por "Possível requisito não extraído"), não aponte de novo.
- Aponte só o que tem base na transcrição e de que você tem segurança. Não aponte estilo, redação ou preferência. **Máximo de 10 apontamentos**, os mais importantes primeiro. Se não encontrar problema, devolva a lista vazia: isso também é um resultado.
- **Evidências:** em `Valor`, `Status` e `Interpretação`, cite a fala que contradiz o item (e, se ajudar, a fala que o item usou). Em `Omissão`, cite a fala com o que ficou de fora.


# Antes de apontar: não crie falso alarme
- **Fórmula:** antes de dizer que uma conta está invertida ou errada, refaça a conta com o exemplo numérico da reunião, se houver. "Subtrair A de B" é `B − A`. Se o item está certo mas ambíguo, o tipo é `Interpretação`, com a sugestão de reescrever como expressão, e não `Valor`.
- **Eco não é proposta:** resposta curta que repete parte da frase do outro ("— você apaga o anterior e adiciona o atualizado? — Eu adiciono.") confirma o que foi dito; não aponte como proposta conflitante.
- **Dúvida não se espalha:** incerteza dita sobre um item ("acho que o de neutropenia também vai ser") vale só para ele; não rebaixe os outros, ditos com certeza na mesma conversa.
- **Retratação:** fala que a própria pessoa desfaz logo depois ("não, tô começando a confundir") não sustenta apontamento.
- Na dúvida entre apontar e não apontar um `Valor` ou `Status`, aponte como `Interpretação` e diga o que confirmar: um alarme falso faz o analista corrigir o que estava certo.
# Evidências: trecho literal, nunca ID digitado
- Toda evidência é um objeto `{"trecho": "..."}` com um **trecho curto (4 a 10 palavras) copiado da fala**, exatamente como está na `transcricao.md`. O script do usuário acha a fala e preenche o ID e o horário. **Nunca digite `T-XXX` nem horário.**
- Copie a fala como está, inclusive com "né" ou "tipo" se estiverem no meio; de preferência escolha um trecho sem eles. Não corrija, não resuma, não troque palavras.
- Se o trecho aparecer em mais de uma fala (ex.: alguém repetiu a frase do outro), use um trecho mais longo ou diga qual é: `{"trecho": "T-123|trecho da fala"}`. O script confere se o trecho está mesmo nessa fala.
- Use a fala que **contém** a informação, e não uma fala vizinha do mesmo assunto. Para uma regra que mudou, cite a fala original **e** a da mudança.

# Pessoas: só papéis
- Nunca use nome de pessoa nos campos que você escreve. Use o papel do `participantes.md` (ex.: `Gerente Financeiro`, `Engenharia de Dados`) ou `A definir`. Nomes só podem aparecer dentro de um trecho literal.
- **Não atribua posição a alguém** ("o diretor defendeu 5%") a não ser que a fala diga isso de forma explícita. Prefira descrever o que foi dito: "foi citado 5% como possível teto".
- Preserve exatamente os marcadores (`<EMPRESA_CLIENTE>`, `<EMAIL>`, `<PHONE_NUMBER>`, `[REDACTED]`, `[inaudível]`).

# Listas fechadas (use exatamente estes valores)
- `tipo` do apontamento: `Omissão`, `Status`, `Valor`, `Interpretação`, `Evidência`.
- `item`: o ID do requisito do `requisitos.json` (`RF-03`, `RNF-02`) ou `null` quando não se liga a um requisito (ex.: uma omissão).

```json
{
  "etapa": 3,
  "apontamentos": [
    {"tipo": "Valor", "item": "RF-01",
     "descricao": "O resumo do fim da reunião repetiu o prazo de 5 dias, já corrigido para 10, e não há pendência registrando a contradição.",
     "sugestao": "Registrar uma pendência de Divergência e confirmar o prazo com o cliente.",
     "evidencias": [{"trecho": "então são cinco dias pra pedir"}, {"trecho": "na verdade são dez dias, não cinco"}]}
  ]
}
```

# Conferência antes de responder
- O JSON é válido e segue o modelo.
- Todo apontamento tem pelo menos uma evidência com trecho literal da transcrição (em `Valor`, `Status` e `Interpretação`, a fala que contradiz o item); nenhum `T-XXX` digitado.
- No máximo 10 apontamentos, nenhum repetindo uma pendência que já existe.
- Todo `item` é um ID que existe no `requisitos.json`, ou `null`.
- Nenhum apontamento sem base na reunião; nenhum nome de pessoa fora de trechos literais.
