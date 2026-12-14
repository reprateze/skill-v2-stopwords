"""
requisitos: da transcrição de uma reunião ao documento de levantamento de requisitos, com o Gemini web.

Pacotes, na ordem do fluxo:
  texto/        o que a preparação e a conferência usam igual: listas de stopwords e palavras de conteúdo
  preparacao/   transcricao (lê o Meet ou o Teams, numera as falas, tira o ruído e, nesta versão, as falas só com
                stopwords) e anonimizacao (nomes -> papéis)
  conferencia/  resolvedor (trecho literal -> [T-XXX]), validador (IDs, citações, listas fechadas)
                e pontos_chave (falas importantes que nada citou e, nesta versão, as de assunto novo)
  documento/    gerador (Markdown a partir do JSON conferido) e word (.docx)
  fluxo         as etapas com o Gemini: recebe a resposta, confere e prepara a próxima
  ao_vivo       modo de demonstração: acompanha a pasta de downloads (atalho: python demo.py)
  plataforma    o que muda entre Windows e Linux

Uso:  python -m requisitos --help          (o fluxo, etapa por etapa)
      python demo.py exemplo               (o fluxo inteiro, acompanhando os downloads)
Sem dependências externas: só a biblioteca padrão do Python 3.8+.
"""
