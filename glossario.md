# Glossário do projeto

Palavras que a transcrição costuma errar (nome de sistema, sigla, termo do domínio). **Suba este arquivo nos arquivos
da habilidade no Gemini** (extração; no skill-v2 e no stopwords, também na consolidação). A habilidade usa o glossário
quando ele está lá ou anexado na conversa.

- A IA usa o **termo certo** nos textos que escreve; o trecho citado continua como está na fala (o script confere letra
  por letra).
- Termo que não está aqui (ou sem glossário): a IA não corrige e abre a pendência "Termo a verificar", para o analista
  conferir.
- Linha com o termo entre colchetes (`[XYZ]`) está **a confirmar**: a IA não usa como termo certo. Tire os colchetes
  quando souber o que é e suba o arquivo de novo.
- **Este arquivo fica no repositório (público) e vai para o Gemini sem passar pela anonimização.** Termo de cliente ou
  sigiloso não entra aqui: vai no `glossario.md` da pasta da execução, que o `anonimizar` anonimiza e anexa.

| Termo certo | Como pode aparecer na transcrição | O que é |
|---|---|---|
| Apelis | apeliz, apélis, apelys, a pelis | Sistema de onde vêm as datas de exames (indicadores assistenciais) |
| CID | cid, c i d, cê i dê | Classificação Internacional de Doenças |
| PS | pê esse, p s, pronto socorro | Pronto-Socorro |
| Anatomopatológico | anátomo, anatomo, anatomopatologico | Exame anatomopatológico (falado "anátomo") |
| Sepse | seps, ceps, sepis | Indicador de taxa de mortalidade por sepse (óbitos por sepse, pacientes com sepse, choque séptico). A pasta no bucket pode ter sido criada como "seps": confira o nome real |
| HSP | h s p, agá esse pê | Sistema de onde vem a base de novos pacientes tratados |
