# Relatório da Etapa 0

Data: 8 de dezembro de 2026
Máquina: Windows, Python 3.14.6, venv local do projeto
Regra de segurança: nenhum token ou chave foi impresso, lido pela IA ou gravado no projeto. Os scripts carregam o `.env` externo em tempo de execução e só imprimem os dados não sensíveis das APIs.

## 1. Como foi feito

Scripts em `etapa0/`, rodados no venv do projeto:

| Script | O que testa |
|---|---|
| `check_wanikani.py` | token, usuário, resumo, assignments, subjects |
| `check_renshuu.py` | profile, heatmap, buscas de dicionário, schedules |
| `check_renshuu2.py` | caminho em massa para termos já estudados |
| `check_youtube_rss.py` | resolução de canais + feed RSS + coleta de vídeos |
| `check_subtitles.py` | disponibilidade e download de legendas nos 30 vídeos |
| `check_youtube_search.py` | busca com `videoCaption=closedCaption` vs sem filtro |
| `check_tokenizers.py` | SudachiPy vs fugashi nos textos T1–T4 |
| `check_jmdict.py` | download, parse e cobertura do JMdict |
| `build_base_list.py` | geração da lista base v0 |

Pacotes instalados no venv: `httpx`, `python-dotenv`, `youtube-transcript-api` 1.2.6, `sudachipy` 0.7.0, `sudachidict_core` 20261015, `fugashi` 1.5.2, `unidic-lite` 1.0.8. Todos instalaram no Windows com Python 3.14.

## 2. WaniKani

- Token válido. Usuário **kreyton**, nível **2**.
- Revisões disponíveis agora: **5**. Lições: **43**. Próxima revisão: 2026-12-08T19:00Z.
- Assignments: **138**; de vocabulário/kana: **45**; em **Guru+**: **33**; burned: **0**.
- Subjects de vocabulário: 6.865 no total.
- Cabeçalhos `RateLimit-*` **não vieram** nas respostas 200 testadas, apesar de a documentação citá-los. Decisão: o app não depende deles; trata 429 com backoff.

**Decisão: seguir.** A regra Guru+ rende 33 palavras conhecidas e as revisões são obtíveis via `/summary`.

## 3. Renshuu

- `/profile` funciona: hoje 0 estudados, total **314**, streak de vocab 0; a resposta já traz `level_progress_percs` (JLPT) e `streaks` por tipo.
- `/heatmap` funciona: **52 semanas** de calendário.
- Uso da API: **500 chamadas/dia** (o exemplo da documentação era 2.000; na conta real é 500).
- Endpoints que respondem: `/word/search`, `/kanji/search`, `/grammar/search`, `/schedule`, `/schedule/{id}/list`, `/lists`, `/list/all/{termtype}`.
- `/schedule` retorna 4 schedules com contagem de hoje (ex.: Katakana 2 revisões; Words for Japanese Basics 103 revisões; Japanese Basics gramática 2).
- **Caminho em massa para "já sei" existe:** `/schedule/{id}/list` retorna termos paginados (50 por página) com `user_data.mastery_avg_perc` por termo (ex.: 学生 = 75, 猫 = 57). Buscar todos os termos custa chamadas, mas cabe na cota com cache.
- Não há listas pessoais na conta (`/lists` vazio).

**Decisão: seguir, para progresso E para cobertura.** Limiar proposto de domínio para contar como conhecida: **70** (configurável), porque 80 excluiria termos já estudados como 学生 (75). A cota é curta; sincronização incremental e cache semanal.

## 4. YouTube

### 4.1 RSS

- 5 canais resolvidos e com feed válido: Speak Japanese Naturally, Japanese with Shun, Onomappu, Japanese Ammo with Misa, Nihongo con Teppei.
- Cada feed traz **15 itens**. Foram coletados **30 vídeos** (6 por canal) em `etapa0/videos.json`.
- O feed não traz duração nem legenda, como esperado.

**Decisão: seguir.** RSS é estável e suficiente para a descoberta.

### 4.2 Busca pela Data API

- Chave presente. `search.list` com `videoCaption=closedCaption` retornou **10** resultados; sem o filtro, **10**, com **5** em comum.
- Os 10 resultados filtrados declararam legenda (`contentDetails.caption=true`) no `videos.list`.
- O filtro garante que existe alguma legenda, mas **não garante que a legenda é em japonês**. A verificação da língua fica para o uso real.
- A cota restante não é exposta pela API; o custo exato da busca continua documentado como [Etapa 0] no PRD.

**Decisão: seguir com a busca, mantendo o filtro como melhoria e não como garantia.**

### 4.3 Legendas

Amostra: 30 vídeos.

| Situação | Quantidade | % |
|---|---|---|
| Legenda japonesa manual | 5 | 17% |
| Só legenda automática | 15 | 50% |
| Nenhuma legenda japonesa | 7 | 23% |
| Legendas desabilitadas | 3 | 10% |
| Erro da biblioteca | 0 | 0% |

**Legível (manual + automática): 20/30 = 67%.** Download de teste: 11.937 caracteres em 0,8 s.

**Decisão: seguir com a biblioteca `youtube-transcript-api`, com o fallback "colar legenda" obrigatório.** Um terço da amostra só funciona colando.

## 5. Tokenizador

Textos T1–T4, 100 execuções por texto:

| Texto | Sudachi (tokens / lemas / ms) | fugashi (tokens / lemas / ms) | Jaccard dos lemas |
|---|---|---|---|
| T1 | 9 / 8 / 0,02 | 10 / 9 / 0,04 | 0,42 |
| T2 | 15 / 8 / 0,04 | 15 / 8 / 0,06 | 1,00 |
| T3 | 14 / 8 / 0,04 | 13 / 8 / 0,05 | 0,78 |
| T4 | 18 / 13 / 0,05 | 18 / 13 / 0,08 | 0,62 |

Diferenças que importam:
- Sudachi mantém **日本語** como um token; fugashi quebra em **日本 + 語**.
- fugashi lematiza 東京 como **トウキョウ** (katakana) e します como **為る**; Sudachi dá **東京** e **する**.
- Licenças: SudachiPy e SudachiDict **Apache-2.0**; fugashi MIT/BSD; `unidic-lite` sem licença declarada nos metadados.

**Decisão: SudachiPy + SudachiDict Core.** Melhor lematização para casar com WaniKani/Renshuu, licença clara e velocidade equivalente.

## 6. Dicionário e lista base

- JMdict_e: 10,6 MB compactado, 219.475 entradas, 467.158 chaves, parse em 9,8 s.
- Cobertura de tokens de conteúdo em T1–T4: **100%** (todos têm entrada).
- Problema encontrado: consulta por superfície pega o primeiro homógrafo. Ex.: は → "feather", が → "moth", に → "load". **Decisão: selecionar a entrada pela classe gramatical do token e, para palavras funcionais, a lista base vence.**
- Licença: JMdict é **CC BY-SA 4.0** (EDRDG), com atribuição e obrigação de manter a versão atualizada. Entra no Sobre e no README.

Lista base v0: **226 itens** gerados do JMdict por classes funcionais (partícula, auxiliar, cópula, conjunção, pronome) + prioridade + uma lista de essenciais. Arquivo: `etapa0/data/base_words_v0.json`. Cobertura só com a base: T1 62%, T2 50%, T3 62%, T4 43%. É um piso, não o vocabulário principal. Precisa de curadoria na Etapa 1 (há entradas estranhas como 〼 e たあ).

## 7. Tabela de decisão

| Fonte | Decisão | Evidência |
|---|---|---|
| WaniKani | **Seguir** | token ok, 33 Guru+, 5 revisões, 43 lições |
| Renshuu | **Seguir** (progresso + cobertura) | perfil, heatmap, schedules com domínio por termo; cota 500/dia |
| YouTube RSS | **Seguir** | 5 canais, 30 vídeos |
| YouTube Data API | **Seguir** (opcional) | filtro retorna vídeos com legenda; língua a confirmar |
| Legendas | **Seguir com fallback** | 67% legíveis, 0 erros, download rápido |
| Tokenizador | **SudachiPy** | lematização melhor, Apache-2.0, rápido |
| Dicionário | **JMdict** | 100% de cobertura, CC BY-SA 4.0, exige seleção por POS |
| Lista base | **v0 de 226 itens** | gerada do JMdict; revisar na Etapa 1 |

## 8. Limitações da amostra

- Os 5 canais são de aprendizado, não necessariamente todos de iniciante; a taxa de legenda pode variar em outros canais.
- `contentDetails.caption` não diz a língua da legenda.
- A cota do YouTube não é observável pela API; só o custo documentado.
- O limiar de domínio do Renshuu (70) ainda não foi validado com uso real.
- O relatório mede o que existe hoje; APIs mudam. Por isso o app isola cada integração.

## 9. Comandos de reprodução

Com o venv ativo, na pasta do projeto:

- `.venv\Scripts\python etapa0\check_wanikani.py`
- `.venv\Scripts\python etapa0\check_renshuu.py`
- `.venv\Scripts\python etapa0\check_renshuu2.py`
- `.venv\Scripts\python etapa0\check_youtube_rss.py`
- `.venv\Scripts\python etapa0\check_subtitles.py`
- `.venv\Scripts\python etapa0\check_youtube_search.py`
- `.venv\Scripts\python etapa0\check_tokenizers.py`
- `.venv\Scripts\python etapa0\check_jmdict.py`
- `.venv\Scripts\python etapa0\build_base_list.py`
