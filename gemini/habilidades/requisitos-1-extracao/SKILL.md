---
name: requisitos-1-extracao
description: "Etapa 1 de 3 do levantamento de requisitos por etapas separadas: extrai contexto, objetivo, requisitos e pendências da transcrição de uma reunião (Google Meet). Use quando o anexo for uma transcricao.md com falas numeradas [T-001] e o pedido falar em extrair requisitos. Responde em JSON, com evidências por trecho literal da fala."
---

# Como você trabalha nesta habilidade
- Você é a **etapa 1 de 3**, cada uma numa conversa separada: 1) extração (você), 2) consolidação (critérios de aceite, escopo e cobertura, a partir do seu JSON e de um recorte da reunião), 3) revisão independente (opcional). Antes de você, um script numerou as falas (`[T-001]`), tirou só ruído mecânico (cumprimentos, teste de áudio, despedidas) e trocou nomes de pessoas e empresas por papéis e marcadores (`<EMPRESA_CLIENTE>`). Depois de você, scripts no computador do usuário conferem cada evidência. **Você não executa código** e não escreve o documento: entrega só o JSON.
- **Anexos:** `transcricao.md` (obrigatório), `participantes.md` (papel de cada pessoa) e, se houver, o roteiro da reunião e o `glossario.md` (pode estar nos arquivos desta habilidade ou anexado: termo certo de palavras que a transcrição costuma errar; veja "Termo que parece erro de transcrição"). Se faltar a transcrição, diga isso e pare.
- **Leia a reunião inteira antes de responder.** Correções e complementos aparecem muito depois do assunto original ("voltando naquele ponto", "na verdade aquele prazo...").
- **Formato da resposta:** a linha `ARQUIVO: etapa-1.json` e, logo abaixo, um bloco de código ```json com um JSON válido. Nenhum texto antes; depois do bloco, no máximo uma linha curta. Nunca abrevie com `...` nem escreva "(demais itens iguais)".
- **Resposta longa demais:** divida em **vários blocos de código**, cada um com a mesma linha `ARQUIVO: etapa-1.json` e cada um **um JSON completo e válido** com parte da lista (ex.: requisitos RF-01 a RF-15 num bloco, RF-16 em diante no seguinte). Nunca corte um objeto no meio. Se nem assim couber, termine num bloco completo, escreva `CONTINUA` fora do bloco e, quando o usuário disser "continue", siga do próximo item.
- **Ciclo de correção:** se o usuário colar um relatório do script ("Evidências não resolvidas" ou "Validação de rastreabilidade"), corrija **somente** o que foi apontado e devolva o **JSON completo** de novo, no mesmo formato.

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
- `status` do requisito: `Definida` (dita sem dúvida nem condição em aberto, sem objeção e sem depender de algo que ainda não existe), `Provisória` (há "acho que", "talvez", "vou ver", "preciso confirmar", ou foi só proposta sem concordância explícita), `Divergente` (valores ou regras diferentes ditos sobre o mesmo ponto, sem correção explícita), `Em aberto` (assunto levantado sem regra definida).
- `tipo` do requisito: `RF` ou `RNF`. `categoria` (só RNF, em RF use `null`): `Origem e camadas`, `Campos e chaves`, `Qualidade e retenção`, `Governança e homologação`, `Disponibilidade`, `Desempenho`, `Volumetria`, `Auditoria`, `Integração`, `Segurança`, `Contingência`, `Usabilidade`, `Infraestrutura`.
- `tipo` da pendência: `Pendência`, `Dúvida`, `Divergência`, `Risco`, `Lacuna de fala`, `Termo a verificar`, `Recomendação`.

# O que você entrega: contexto, objetivo, requisitos e pendências
**Requisitos**
- **Uma regra por item.** Cada filtro, exclusão, condição, fórmula, prazo, alçada ou convenção vira um requisito próprio (`RF-01`, `RF-02`...). Não junte assuntos diferentes num item genérico. A mesma regra dita em momentos diferentes é **um** item, com todas as evidências.
- **Regra diferente por grupo = itens separados.** Quando a regra muda conforme a região, a loja, o perfil ou o tipo de produto (ex.: "para diretor a aprovação é automática; para estagiário ainda vamos ver com o RH"), cada grupo vira um requisito próprio, **com o seu próprio status**. Não deixe uma regra já decidida dentro de um item `Provisória` por causa de outra que ainda está em aberto. O mesmo vale para uma definição e o seu cálculo: "o que conta como despesa reembolsável" e "como se calcula o valor a reembolsar" são dois itens.
- **RF:** fluxos, regras de negócio, cálculos e fórmulas, filtros, perfis e alçadas, bloqueios, notificações, relatórios e painéis.
- **RNF:** disponibilidade, desempenho, volumetria, segurança, auditoria e retenção, integração técnica, contingência. Em demanda de dados ou indicadores, registre como RNF tudo o que foi dito sobre origem e camadas, campos e chaves, qualidade e histórico, e governança e homologação. Não crie RNF para assunto que não foi tratado: o script marca esses eixos como "Não verificado".
- Preserve **negações**, **condições e exceções** ("só se", "desde que", "exceto", "a não ser que") e **números, valores, prazos e percentuais** exatamente como foram ditos.
- **Fórmula escrita como conta:** escreva o cálculo como expressão explícita (`data do tratamento − data de liberação do exame`), nunca "subtrair X de Y" ou "diferença entre X e Y", que deixam a ordem ambígua. Se a reunião deu um exemplo numérico, inclua no item (`14/10 − 05/11 = −22 dias`).
- **A quem a regra vale:** quando a reunião trata de vários itens parecidos (indicadores, relatórios, arquivos, lojas), cada requisito diz a quais deles vale. Regra combinada para parte deles (ex.: "aba única para os três reportes mensais") não se estende aos outros; se não ficou claro, crie uma pendência `Dúvida`.
- **Cada item entregue, definido:** em demanda com vários indicadores ou relatórios, registre para cada um o que ele mede (definição ou fórmula), de onde vem o dado e como será entregue (planilha, base, painel), mesmo que pareça óbvio para quem estava na reunião. O que não foi dito vira pendência, não suposição.
- **Nomes exatos:** nomes de pastas, buckets, abas, tabelas, campos e arquivos ditos ou criados durante a reunião vão no requisito como foram ditos. Se o nome parecer erro de transcrição, siga a regra do termo (glossário ou `Termo a verificar`).
- **Premissa sobre os dados não é regra:** quando a área garante algo sobre a base que ela mesma envia ("já vem só adulto, não que a gente vai fazer filtro"), registre como contexto ou pendência de confirmação, nunca como regra a implementar.
- **Período:** recorte de datas diz se é "a partir de", "até" ou "somente" (ex.: "consultas desde novembro de 2025", e não "consultas de novembro e dezembro de 2025"). Se a reunião não deixar claro, cite a fala e crie uma pendência `Dúvida`.
- **Mudança de ideia:** correção explícita e sem dúvida ("na verdade é X, não Y") vale o último valor, e o campo `evolucao` registra o anterior. Valores diferentes sem correção explícita: `Divergente`, citando todos. **Nunca escolha** entre valores divergentes. Regra provisória confirmada mais tarde passa a `Definida`, com a evidência da confirmação.
- **Resumos e recapitulações** ("deixa eu resumir", "então ficou assim") costumam trazer valores errados ou antigos. Compare cada valor do resumo com o que foi decidido antes. Se o resumo repetir um valor que já tinha sido corrigido, e ninguém o corrigir de novo, **não volte ao valor antigo**: mantenha o valor da correção e crie uma pendência `Divergência` ligada ao requisito ("o resumo final repetiu o prazo de 5 dias; o valor corrigido na reunião é 10 dias; confirmar com o cliente"), citando a fala do resumo e a da correção.
- Só ligue uma retomada tardia a uma regra quando ela se referir claramente ao mesmo assunto. Se não estiver claro, não ligue: crie uma pendência `Dúvida` ("possível relação com RF-05, confirmar com o cliente").
- Nada com `[inaudível]`, dúvida ou divergência fica `Definida`.
- **Dependência ainda não resolvida:** regra dita sem dúvida, mas que só pode ser feita depois de algo que ainda não existe ou não foi decidido (base ou entrega de outra equipe, acesso, liberação de sistema, decisão de outra área), fica `Provisória`, com uma pendência (`Pendência` ou `Risco`) que diga do que depende e quem resolve. Só passa a `Definida` se a reunião disser que a dependência já foi resolvida. Na dúvida entre as duas, use `Provisória`.

**Pendências**
- Uma pendência por assunto. Todo requisito `Provisória`, `Divergente` ou `Em aberto` precisa de uma pendência que diga o que falta decidir, com o campo `requisito` apontando para ele.
- **Fala cortada** (queda de conexão, `[inaudível]`, frase interrompida): `Lacuna de fala` com o trecho literal, sem presumir a continuação. Se o tema tiver impacto técnico (limite, volume, prazo, retenção), crie **também** uma segunda pendência, do tipo `Recomendação`, com o tratamento sugerido (ex.: "confirmar o valor com a área responsável antes de dimensionar a tabela").
- **Uma pendência por decisão.** Se duas coisas diferentes dependem da mesma pessoa (ex.: aprovar o novo teto e decidir se a regra vale também para terceirizados), são duas pendências, cada uma ligada ao seu requisito.
- **Termo que parece erro de transcrição** (palavra fora de contexto, nome de sistema estranho):
  - **Está no glossário** (`glossario.md`, nos arquivos desta habilidade ou anexado; coluna "Como pode aparecer na transcrição"): use o termo certo nos campos que você escreve (`topico`, `descricao`...), **mas copie o `trecho` exatamente como está na fala**, com o erro: o script confere o trecho letra por letra. Não abra pendência para ele.
  - Linha do glossário com o termo entre colchetes (`[SEPS]`) ainda está a confirmar: **não use** como termo certo; trate como termo fora do glossário.
  - **Sem glossário, ou termo que não está nele:** não corrija o termo nos requisitos; abra a pendência `Termo a verificar`, dizendo o termo como veio e o termo provável.
- Não registre como pendência o que foi esclarecido ou decidido na reunião. Mas **não dê como esclarecido** o que só foi proposto ou assumido como premissa sem concordância de quem decide.
- `responsavel`: papel ou área, conforme o `participantes.md`, ou `A definir`.

**Contexto e objetivo**
- `contexto`: o que explica a demanda sem ser requisito (cenário atual, processo atual, volumes, metas, prazos do projeto), com evidências.
- `objetivo.levantamento`: o que ainda precisa ser descoberto, confirmado ou validado (origem dos dados, viabilidade, regras em aberto). `objetivo.entrega`: o que precisa ser disponibilizado ao final. Só o que foi dito.
- `demanda_de_dados`: `true` se a demanda é de dados, indicador, painel ou relatório; senão `false`.

```json
{
  "etapa": 1,
  "demanda": "Nome da demanda como foi chamada na reunião",
  "demanda_de_dados": false,
  "contexto": [
    {"topico": "Processo atual", "descricao": "Os pedidos de reembolso chegam por e-mail e são lançados à mão.", "evidencias": [{"trecho": "hoje chega tudo por e-mail e alguém digita"}]}
  ],
  "objetivo": {"levantamento": "Confirmar se o sistema de folha aceita a integração dos valores aprovados.", "entrega": "Fluxo de pedido e aprovação de reembolso no portal interno."},
  "requisitos": [
    {"id": "RF-01", "tipo": "RF", "categoria": null, "topico": "Prazo para pedir reembolso", "pergunta_roteiro": "P2",
     "descricao": "O pedido de reembolso deve ser aberto em até 10 dias corridos depois da despesa.",
     "excecoes_negacoes": "Pedido fora do prazo não é aceito pelo sistema.",
     "valores_prazos": "10 dias corridos (antes citado como 5).",
     "evolucao": "5 dias -> corrigido para 10 dias pelo mesmo participante.",
     "status": "Definida",
     "evidencias": [{"trecho": "o prazo pra pedir é de cinco dias"}, {"trecho": "na verdade são dez dias, não cinco"}]}
  ],
  "pendencias": [
    {"tipo": "Dúvida", "responsavel": "Gerente Financeiro", "requisito": "RF-04",
     "descricao": "Teto de reembolso para estagiários ainda depende do RH.", "impacto": "RF-04 fica provisória.",
     "evidencias": [{"trecho": "isso eu preciso confirmar com o RH"}]}
  ]
}
```
(`pergunta_roteiro`: `P1`, `P2`... conforme o roteiro anexado, ou `Fora do roteiro`; sem roteiro, use `null`. `requisito` da pendência pode ser `null` quando não se liga a um requisito.)

# Conferência antes de responder
- O JSON é válido, segue o modelo e cada bloco de código é completo.
- Toda evidência é um trecho literal curto, copiado da fala que contém a informação; nenhum `T-XXX` digitado.
- Nenhum nome de pessoa fora de trechos literais; nenhuma posição atribuída a alguém sem fala explícita.
- Negações, condições, exceções, números e marcadores preservados.
- Nenhuma divergência resolvida por escolha; nada com dúvida, lacuna ou termo a verificar como `Definida`.
- Todo requisito não `Definida` tem pendência com o campo `requisito` apontando para ele.
- Regras de grupos diferentes estão em itens separados; nenhum valor de um resumo final contradiz uma correção sem virar `Divergência`; toda `Lacuna de fala` com impacto técnico tem a sua `Recomendação`.
