# Demonstração

- A reunião do exemplo é `testes/reuniao-ruptura/reuniao-ruptura.txt`, a mesma do gabarito (gerada por
  `gerar_reuniao.py`; não há cópia aqui, para as duas não se desencontrarem). Formato do Google Meet, Painel de Ruptura
  de Estoque, 37 minutos, 7 pessoas, duas dividindo o microfone da sala. Tem armadilhas plantadas: uma correção feita 20 minutos depois, uma decisão
  sem consenso e uma fala cortada por queda de conexão. O gabarito está em `testes/reuniao-ruptura/GABARITO.md`.
- `participantes.md` e `sigilosos.txt`: a privacidade já preenchida para essa reunião.
- `gravadas/etapa-1.txt` e `etapa-2.txt`: plano B. É a resposta **real** do Gemini para essa reunião, gravada no fluxo
  anterior (dezembro de 2026) e convertida para as etapas atuais. As evidências estão como trechos literais, então o
  resolvedor trabalha de verdade quando elas são usadas. Não há resposta gravada da revisão independente.

## Roteiro sugerido

1. Limpe a pasta Downloads e confira que as habilidades `requisitos-1-extracao` e `requisitos-2-consolidacao` (e, se for
   mostrar, `requisitos-3-revisao`) estão criadas no Gemini.
2. `python demo.py exemplo`: mostre a `limpeza.md` (o que o script tirou e por quê) e o `participantes.md`; aperte Enter.
   Mostre a `transcricao.md` que vai para o Gemini, já sem nomes.
3. Etapa 1 ao vivo no Gemini, numa conversa nova. Se algo der errado (demora, resposta cortada, habilidade não ativou),
   em outro terminal: `python demo.py gravada`. O terminal principal percebe e segue.
4. Etapa 2 numa conversa nova: mostre o `recorte-chave.md`, que é o que a consolidação lê no lugar da reunião inteira.
5. O Word abre sozinho. Mostre o Anexo A, o `falas-sem-citacao.md` e uma referência `[T-XXX]` levando à fala na transcrição.
6. Opcional: `python demo.py revisao` e a etapa 3 numa conversa nova; o documento volta com o Anexo E.

Para recomeçar do zero, rode `python demo.py exemplo` de novo: a análise de exemplo é apagada e refeita.
