# PRD — Japanese Study App v3

**Versão:** 1.1 (revisada após a Etapa 0)
**Data:** 8 de dezembro de 2026
**Status:** aprovado para a Etapa 1
**Fonte:** Especificação v3 + respostas do dono do produto + relatório da Etapa 0 (`docs/etapa-0/relatorio.md`)
**Público:** dono do produto (avaliação etapa por etapa) e IA construtora

Este PRD é a fonte da verdade do projeto. Se o app fizer algo diferente do que está aqui, o PRD vence. A Etapa 0 foi concluída em 08/12/2026; as mudanças que ela trouxe estão marcadas com **[Etapa 0]** e resumidas na seção "Resultado da Etapa 0".

---

## Decisões fechadas com o dono do produto

| # | Tema | Decisão |
|---|---|---|
| D-01 | O que conta como palavra conhecida no WaniKani | Item em **Guru ou acima** (`srs_stage >= 5`) |
| D-02 | Onde ficam os tokens | **Só no `.env` fora da pasta do projeto**, em `C:\Users\markr\.config\japanese-study\.env`. A tela de Configurações mostra apenas "conectado / não conectado" e instruções |
| D-03 | Renshuu | Entra no MVP para **progresso e cobertura**, depois que a Etapa 0 confirmou o caminho em massa por schedule (`mastery` por termo). Limiar de domínio 70 (configurável), cache obrigatório (cota de 500 chamadas/dia) |
| D-04 | Ranking | Cobertura na faixa ideal primeiro, depois repetição das palavras novas; qualidade de legenda e nível ideal também pesam |
| D-05 | Onde o app roda | **Só no PC**, local, responsivo. Sem celular e sem hospedagem por enquanto |
| D-06 | Hoje vs Descobrir | **Hoje** = o que foi feito no dia + progresso ao longo do tempo. **Descobrir** = sugestões de vídeos e outros materiais |
| D-07 | Legenda | É critério de primeira importância. Sem legenda obtível, o usuário cola a legenda; isso muda o ranking |
| D-08 | Idioma da interface | Português do Brasil |
| D-09 | Significados das palavras | Inglês do JMdict no MVP (o usuário tem inglês avançado). Tradução para PT-BR fica fora |

---

## Resultado da Etapa 0 (v1.1)

Relatório completo: `docs/etapa-0/relatorio.md`. Números medidos em 08/12/2026, na máquina do usuário.

| Ponto | Antes (v1.0) | Depois da Etapa 0 |
|---|---|---|
| Tokenizador | candidato SudachiPy ou fugashi | **SudachiPy + SudachiDict Core** (Apache-2.0). Melhor lematização (東京, する) e velocidade equivalente |
| Dicionário | JMdict a confirmar | **JMdict_e do EDRDG**, CC BY-SA 4.0, com seleção de entrada pela classe gramatical (homógrafos: は não é "feather") |
| Renshuu | só progresso, cobertura se viável | **Progresso e cobertura viáveis**: `/schedule/{id}/list` traz termos com domínio (`mastery`), 50 por página. Cota real **500 chamadas/dia**, cache obrigatório. Limiar de "conhecida" **70** (configurável) |
| Legendas | taxa desconhecida | **67% legíveis** em 30 vídeos (17% manual, 50% automática); 33% dependem de colar legenda. `youtube-transcript-api` 1.2.6 funcionou, 0 erros |
| Busca YouTube | filtro a verificar | `videoCaption=closedCaption` retornou 10/10 com legenda declarada; **não garante que a legenda é em japonês** |
| WaniKani | cabeçalhos de limite documentados | Cabeçalhos `RateLimit-*` **não vieram** nas respostas 200; o app trata 429 com backoff sem depender deles |
| Lista base | ~200 itens | **226 itens v0** gerados do JMdict + essenciais; curadoria na Etapa 1 |

Nenhuma decisão anterior foi revertida.

---

## Glossário

- **Material:** vídeo do YouTube, podcast, artigo ou texto que o app pode sugerir ou analisar.
- **Análise:** tokenizar um texto ou legenda e classificar cada token contra o vocabulário conhecido.
- **Cobertura:** porcentagem do texto analisado que você compreende, segundo a regra da seção 3 (RF-42).
- **Faixa-alvo (banda ideal):** intervalo de cobertura considerado bom para compreensão. Padrão inicial 88–96%, ajustável.
- **Token:** unidade produzida pelo tokenizador (palavra, partícula, símbolo, número).
- **Lema (lemma):** forma de dicionário de uma palavra (ex.: 食べました → 食べる).
- **Conhecida:** palavra que o app considera que você já sabe.
- **Desconhecida:** palavra que o app não encontrou nas fontes de conhecimento.
- **Ignorada:** palavra que você mandou excluir da conta (nomes próprios, por exemplo).
- **Neutra:** token que não entra na conta (pontuação, número, texto em latim).
- **Fonte de conhecimento:** de onde o app tira o que você sabe (lista base, manual, WaniKani, Renshuu).
- **Fonte de descoberta:** de onde o app tira materiais (canais curados, RSS de texto, busca do YouTube, URL colada).

---

## 1. Objetivo, usuário e problema

### 1.1 Objetivo

Um app local, de uso diário, que responde em menos de um minuto:

1. **O que eu faço hoje?** Revisões pendentes, meta da semana, registro rápido do que estudei.
2. **O que eu assisto/leio agora?** Materiais no meu nível, com cobertura estimada, palavras novas que valem a pena e legenda que dá para analisar.
3. **Quanto deste texto eu entendo?** Colar texto ou legenda e ver a cobertura, as palavras novas e o nível (difícil / ideal / fácil).
4. **Estou progredindo?** Tempo por semana, vocabulário conhecido ao longo do tempo e cobertura dos materiais que consumi.

### 1.2 Usuário

Uma única pessoa: o dono do app. Falante nativo de português, estudante de japonês, usuário de WaniKani (e possivelmente Renshuu), em Windows, com pouco tempo por dia e sem intenção de ler código. Ele avalia o resultado de cada etapa rodando o app e lendo este PRD.

### 1.3 Problema

- O progresso de japonês está espalhado entre WaniKani, Renshuu, anotações e vídeos soltos.
- Escolher o que assistir é chute: vídeo bonito pode estar muito acima ou muito abaixo do nível.
- Legendas são frágeis: se o app depender delas, ele quebra.
- Não há medida honesta de "entendi este material", só sensação.

### 1.4 Proposta de valor

Estimar o quanto cada material serve para você **antes** de assistir, usando o seu vocabulário conhecido, e continuar útil quando a legenda não puder ser lida. A análise melhora a sugestão; ela nunca impede a sugestão de existir.

### 1.5 Princípios do produto

1. **A análise é um bônus, não a base.** Descoberta funciona com RSS e fontes estáveis.
2. **Local e privado.** Seus dados ficam no seu PC; tokens ficam fora do projeto.
3. **Custo zero.** Nenhum serviço pago, nenhuma chave com cartão.
4. **Uso diário rápido.** Abrir, ver, escolher, registrar. Poucos cliques.
5. **Sem pressão.** Meta e streak informam; não cobram.
6. **Estimativa honesta.** O app diz que é estimativa e mostra de onde ela vem.

---

## 2. Escopo

### 2.1 Dentro do escopo

- App web local (FastAPI + Jinja2 + HTMX + Tailwind CDN + Chart.js, SQLite), um usuário, Windows.
- Quatro telas: **Hoje**, **Descobrir**, **Analisar**, **Configurações**.
- Conhecimento de palavras: lista base embutida, lista manual, WaniKani (Guru+) e Renshuu (o que a API permitir).
- Descoberta: fontes curadas por RSS (YouTube e texto), URL/texto colado e busca por palavra-chave no YouTube (Etapa 6).
- Análise de textos e legendas: tokenização, cobertura, palavras novas com leitura/significado/frequência, ações "já sei" e "ignorar".
- Sugestões com ranking explicável, filtros e feedback.
- Progresso: registro manual, dados de WaniKani/Renshuu, três gráficos.
- Testes automáticos, textos de teste, modo demo, README e um commit por etapa.

### 2.2 Fora do escopo

- App nativo de celular, tablet ou outro sistema operacional.
- Múltiplos usuários, login, senha, hospedagem, sincronização em nuvem.
- Fazer revisões ou lições do WaniKani/Renshuu dentro do app (o app conta e linka; não substitui os sites).
- Sistema próprio de SRS/flashcards com agendamento.
- APIs pagas, tradução automática por LLM, geração de conteúdo.
- Tradução dos significados para PT-BR (o MVP mostra o gloss em inglês do JMdict).
- Baixar vídeos ou arquivos de mídia; o app só lê legendas e metadados.
- Cálculo automático de tempo assistido (o tempo é registrado por você).
- Escrita no Renshuu (somente leitura).
- Backup em nuvem; apenas exportação local.
- Instalador empacotado; o app roda pelo comando do README.
- Acessibilidade completa WCAG AA (boa prática, não certificação).

---

## 3. Requisitos funcionais

Convenções dos critérios de aceite: "→" significa "faça e observe". Tudo é verificado rodando o app, sem ler código. Quando um valor depende do tokenizador ou de API real, o critério usa **relação** (subiu, desceu, apareceu uma vez) ou remete ao relatório da Etapa 0, nunca um número inventado.

### 3.1 Global

**RF-01 — Navegação e layout global**

Descrição: navegação fixa com as quatro telas (Hoje, Descobrir, Analisar, Configurações). Hoje é a rota inicial. Cada tela tem título próprio e um indicador discreto de conexões (quantas fontes de conhecimento estão ativas).

Aceite: abra o app → cai em Hoje; clique nas quatro abas → cada uma abre com título correto, sem erro 404; em janela de 400 px de largura a navegação continua utilizável.

**RF-02 — Tema claro e escuro**

Descrição: alternância em Configurações; preferência salva no banco.

Aceite: alterne para escuro → a tela muda na hora; recarregue com F5 → continua escuro; alterne de volta → continua claro após recarregar.

**RF-03 — Primeira execução**

Descrição: com banco vazio, mostre um onboarding curto com três passos: (1) conectar fontes de conhecimento, (2) adicionar fontes para descobrir, (3) começar a analisar. Cada passo leva à tela correspondente.

Aceite: apague os dados (ou use um banco novo) → abra o app → aparece o onboarding; clique em cada passo → vai para a tela certa; depois de usar o app uma vez, o onboarding não volta a atrapalhar (pode ser reaberto em Configurações).

**RF-04 — Modo demo**

Descrição: um botão em Configurações liga o modo demo com dados fictícios (fontes, materiais, análises, registros e gráficos) em banco separado, sem sujar os dados reais.

Aceite: ligue o modo demo → Hoje, Descobrir e Analisar mostram conteúdo de exemplo; desligue → os dados reais voltam exatamente como estavam.

### 3.2 Hoje

**RF-05 — Cabeçalho do dia, meta semanal e streak**

Descrição: data local por extenso, barra da meta semanal (minutos) e streak em dias. A semana começa na segunda-feira; o fuso é o do computador. Streak = dias consecutivos com pelo menos uma atividade (registro manual ou estudo sincronizado de WaniKani/Renshuu). Não há notificações nem punição por quebrar.

Aceite: com meta de 150 min e 30 min registrados, a barra mostra 20%; registre mais 60 min → 60%; mude a meta em Configurações → a barra se ajusta sem recarregar. Registre atividade hoje → streak sobe; apague o registro de hoje → streak volta.

**RF-06 — Revisões pendentes**

Descrição: cartões "WaniKani" e "Renshuu" com revisões e lições disponíveis agora (quando conectados) e link para o site correspondente abrir em nova aba. Sem conexão, o cartão mostra "não conectado" e um link para Configurações.

Aceite: com WaniKani conectado, o número exibido bate com o `/summary` do site no mesmo minuto (tolerância 1); clique → abre wanikani.com em nova aba. Desconecte em Configurações → o cartão volta ao estado "não conectado".

**RF-07 — Registro manual de estudo**

Descrição: formulário rápido com categoria (gramática, escuta, leitura, vídeo, outro), minutos e nota opcional. Data padrão = hoje; permite corrigir para até 30 dias atrás. Lista os registros de hoje com opção de excluir.

Aceite: adicione "Leitura, 20 min" → aparece na lista de hoje e a meta sobe 20 min; recarregue → continua; exclua → a meta desce 20 min e o gráfico da semana perde 20 min.

**RF-08 — Gráfico de tempo por semana**

Descrição: barras das últimas 12 semanas somando os minutos de todas as origens (manual + sincronizada).

Aceite: com registros em três semanas diferentes, aparecem três barras com valores iguais às somas; sem dados, mostra "sem dados ainda" e um botão para registrar.

**RF-09 — Gráfico de vocabulário conhecido ao longo do tempo**

Descrição: linha cumulativa de palavras conhecidas por data, alimentada por eventos de conhecimento (manual, base, WaniKani, Renshuu). Palavras ignoradas não entram.

Aceite: marque uma palavra como "já sei" no Analisar → a linha de hoje sobe uma unidade; marque a mesma palavra de volta para desconhecida (se a tela oferecer) ou ignore outra → a contagem de conhecidas não muda ao ignorar.

**RF-10 — Gráfico de cobertura dos materiais consumidos**

Descrição: por semana, a média de cobertura dos materiais marcados como assistidos/lidos naquela semana, com a média geral em linha tracejada.

Aceite: marque como assistido um vídeo analisado com cobertura X → o ponto da semana considera X; marque um segundo com cobertura Y → a média da semana vira (X+Y)/2; sem materiais consumidos → estado vazio explicando o que fazer.

**RF-11 — Cartões-resumo do progresso**

Descrição: quatro cartões: palavras conhecidas, materiais consumidos, cobertura média dos consumidos e minutos nas últimas 4 semanas.

Aceite: cada número bate com a tela de origem (lista de conhecidas, lista de assistidos, gráfico de cobertura, gráfico de tempo) na mesma data; ao registrar/alterar qualquer coisa, os cartões atualizam sem reiniciar o app.

**RF-12 — Estados vazios e de erro do Hoje**

Descrição: primeira execução, WaniKani sem token, token inválido, Renshuu sem chave, API fora do ar, sem internet e nenhum registro.

Aceite: simule cada caso (banco novo, token errado no `.env`, desconectar a internet) → cada bloco mostra uma mensagem curta em português, com um botão de ação (tentar de novo, ir para Configurações, registrar manualmente) e sem tela branca; o restante da página continua funcionando.

### 3.3 Descobrir

**RF-13 — Fontes curadas**

Descrição: lista de fontes (canal do YouTube, podcast, site/RSS de texto) com nome, tipo, URL, liga/desliga e remover. Adicionar valida por URL e por tipo. A lista inicial vem embutida e pode ser editada; a lista inicial é validada na Etapa 0.

Aceite: adicione um canal válido → aparece na lista; desligue → os materiais dele somem do feed padrão (filtro "todos" os mostra marcados como inativos); remova → some, com confirmação e sem apagar materiais já salvos/assistidos.

**RF-14 — Atualização de fontes e entrada de materiais**

Descrição: botão "Atualizar fontes" (e atualização automática ao abrir a tela, no máximo a cada 30 min) busca RSS de todas as fontes ativas, cria materiais novos, deduplica por ID externo/URL e marca os que já existem. Materiais aparecem antes de qualquer análise.

Aceite: adicione um canal do YouTube e clique em atualizar → vídeos reais aparecem em menos de 5 s na tela; clique de novo → não duplica nenhum cartão; desligue a internet e atualize → aparece aviso de erro por fonte e os cartões já carregados continuam visíveis.

**RF-15 — Cartão de material**

Descrição: cada cartão mostra miniatura, título, autor/canal, data, duração (quando conhecida), selo de cobertura com cor, selo de qualidade de legenda (manual / automática / colada / indisponível), até 3 palavras novas mais importantes com leitura, e ações rápidas (salvar, assistido, feedback). Campos ausentes mostram "—", nunca erro.

Aceite: abra Descobrir com pelo menos cinco materiais → todos os cartões têm título, miniatura ou placeholder e selo; um vídeo sem análise mostra "análise indisponível" (ou "analisando…") e não quebra a grade; um vídeo analisado mostra a % com a mesma cor da legenda da faixa (difícil/ideal/fácil).

**RF-16 — Filtros e ordenação**

Descrição: filtros por fonte, faixa de cobertura (mín./máx.), duração máxima, velocidade máxima (caracteres/min), qualidade de legenda, salvos, não assistidos e "sem análise". Ordenação: melhor ranking (padrão), mais recente, menor duração e maior cobertura.

Aceite: aplique "duração ≤ 15 min" → todos os cartões visíveis têm duração ≤ 15 min ou "duração desconhecida" com selo explicando por que passou; limpe o filtro → a lista volta; a ordenação "mais recente" mostra as datas em ordem decrescente.

**RF-17 — Ranking e explicação**

Descrição: o ranking usa a fórmula da seção 3.6 (RF-42 e RF-45). Cada cartão analisado tem "Por que este?" com a nota quebrada: faixa de cobertura, repetição, qualidade da legenda e ajuste de feedback. Materiais sem análise não entram no ranking por nível e ficam numa seção separada ("sem análise").

Aceite: com pelo menos três materiais analisados, a ordem do feed bate com a nota exibida em cada "Por que este?" (maior nota acima); um material sem análise não aparece entre os analisados; mudar a faixa-alvo em Configurações reordena o feed na próxima atualização.

**RF-18 — Feedback do material**

Descrição: botões "muito difícil", "bom", "muito fácil" e "já assisti". O feedback fica salvo por material e ajusta o ranking seguinte (regra em RF-45). "Já assisti" move o cartão para assistidos e registra a cobertura no gráfico de consumidos.

Aceite: marque "muito difícil" no primeiro cartão → após recarregar, ele perde pelo menos 3 posições (ou sai do topo) e o "Por que este?" mostra o ajuste negativo; marque "bom" em outro → o ajuste é neutro; desfaça o feedback em Configurações/Dados (ou no detalhe) → a ordem volta.

**RF-19 — Salvar e marcar assistido**

Descrição: "salvar" guarda para depois (filtro "salvos"); "assistido" marca consumo e move para o histórico. Ambos persistem no banco e aparecem no detalhe.

Aceite: salve um cartão → recarregue → ele continua salvo e aparece no filtro "salvos"; marque assistido → sai do feed padrão e entra em "assistidos"; desfaça no detalhe → volta.

**RF-20 — Detalhe do material**

Descrição: página do material com metadados, selos, cobertura, lista de palavras novas (leitura, significado, ocorrências), ações (já sei / ignorar por palavra, salvar, assistido, feedback, abrir no site, colar legenda, reanalisar) e a última análise.

Aceite: abra um cartão → detalhe com título, link para o vídeo e lista com pelo menos uma palavra quando analisado; marque uma palavra como "já sei" → a % e a lista mudam na hora; volte → o cartão reflete a mudança.

**RF-21 — Análise em segundo plano**

Descrição: ao carregar materiais, a análise roda em fila no servidor, um material por vez, com progresso por fonte e por cartão ("na fila", "analisando", "concluído", "falhou"). A tela nunca espera a análise terminar para mostrar cartões. Falha tem "tentar de novo" e não trava a fila.

Aceite: adicione uma fonte com vários vídeos → os cartões aparecem imediatamente e os selos vão preenchendo sozinhos (atualização a cada ~2 s); navegue para outra tela e volte → o progresso continuou; derrube a internet no meio → os materiais restantes ficam "falhou" com botão de tentar de novo e os já analisados permanecem.

**RF-22 — "Análise indisponível" e colar legenda**

Descrição: quando a legenda não pode ser obtida (sem legenda, erro, rate limit), o cartão continua visível com o selo "análise indisponível" e o botão "colar legenda". O texto colado é salvo com qualidade "colada", analisado e passa a valer no ranking.

Aceite: pegue um vídeo sem legenda → selo aparece; clique em "colar legenda", cole T6 (seção 9) → a análise aparece em menos de 5 s e o cartão ganha cobertura e selo "colada"; recarregue → o texto colado continua salvo.

**RF-23 — Adicionar URL ou texto manualmente**

Descrição: em Descobrir, colar uma URL (YouTube ou artigo) ou um texto cria um material manual. URL de YouTube vira material de vídeo; texto vira material de texto; URL inválida ou página não suportada mostra mensagem e mantém o campo preenchido.

Aceite: cole uma URL de vídeo válida → o cartão aparece com título obtido (ou "título desconhecido" com link); cole um texto → cartão de texto analisável; cole "xyz" → mensagem "URL inválida" sem perder o que você digitou.

**RF-24 — Busca por palavra-chave no YouTube (Etapa 6)**

Descrição: campo de busca por tema usando a YouTube Data API (chave opcional no `.env`), com filtro de legendas quando o dado existir, resultados em cache por 24 h e busca só sob demanda. Sem chave, o campo fica desabilitado com explicação.

Aceite: com chave, busque "japonês para iniciantes" → aparecem cartões do YouTube em menos de 10 s; repita a mesma busca → responde na hora (cache) e não duplica; sem chave → campo desabilitado com texto "adicione YOUTUBE_API_KEY no .env". Estouro de cota → aviso e resultados em cache continuam.

**RF-25 — Estados vazios e de erro do Descobrir**

Descrição: sem fontes, fontes sem vídeos novos, tudo analisando, busca sem resultado, API fora, sem internet e legenda indisponível.

Aceite: cada caso mostra mensagem em português com ação (adicionar fonte, tentar de novo, colar legenda, abrir cache) e nenhum outro bloco da tela quebra.

### 3.4 Analisar

**RF-26 — Analisar texto colado**

Descrição: área de texto + botão "Analisar". Aceita japonês, linhas quebradas e legendas longas. Conta caracteres e mostra o limite (ver RF-32).

Aceite: cole T1 (seção 9) e analise → aparece o resultado; cole vazio ou só espaços → "Cole um texto para analisar" e nada é salvo; cole 100 mil caracteres → mensagem do limite e o texto permanece na área.

**RF-27 — Texto colorido e legenda de cores**

Descrição: o texto é exibido com destaque por token: conhecido (verde), desconhecido (vermelho/âmbar), ignorado (cinza tracejado), neutro (sem cor). A legenda das cores fica visível e usa também rótulo/ícone, não só cor.

Aceite: analise T1 → partículas aparecem como conhecidas, palavras fora da base como desconhecidas; passe o mouse/toque em um token → mostra forma de dicionário, leitura e status; uma pessoa daltônica consegue distinguir pelos ícones/rótulos.

**RF-28 — Resumo da análise e indicador de nível**

Descrição: mostra cobertura em %, total de tokens, conhecidos, desconhecidos, ignorados e neutros, e o selo difícil (< faixa mínima), ideal (dentro da faixa) ou fácil (> faixa máxima). Faixa padrão 88–96%, configurável.

Aceite: analise T1 → os números somam o total (conhecidos + desconhecidos + ignorados + neutros = total); mude a faixa em Configurações para 90–98 → o selo do mesmo texto muda de acordo com a nova faixa, sem reanalisar.

**RF-29 — Lista de palavras novas**

Descrição: cada palavra nova uma única vez, com forma de dicionário, leitura em kana, significado (inglês do JMdict quando existir) e número de ocorrências no texto, ordenada por ocorrências (desc) e depois por prioridade da palavra no JMdict. Máximo de 200 linhas na tela, com aviso se houver mais.

Aceite: analise T2 → 猫 aparece uma vez com "3 ocorrências"; uma palavra sem entrada no dicionário mostra "sem definição no dicionário" em vez de linha vazia; a ordem começa pela palavra de maior ocorrência.

**RF-30 — Ações "já sei" e "ignorar" com recálculo imediato**

Descrição: por palavra nova, "já sei" grava conhecimento manual e "ignorar" grava ignorada. Os dois recalculam a análise na hora, sem recarregar a página. Ambas as listas são gerenciáveis em Configurações.

Aceite: em T2, marque 猫 como "já sei" → a % sobe e 猫 sai da lista; em outro texto, marque uma palavra como ignorada → ela sai da lista e o denominador diminui (a % pode subir); desfaça em Configurações → a palavra volta ao estado desconhecido na próxima análise.

**RF-31 — Histórico de análises**

Descrição: últimas análises com data, trecho inicial, cobertura e origem (texto colado ou material). Abrir reexibe o resultado salvo; excluir remove do histórico (sem apagar conhecimento marcado).

Aceite: analise T1 e T3 → duas entradas no histórico; abra T1 → resultado igual ao da primeira vez; exclua T3 → some da lista e as palavras marcadas como conhecidas continuam conhecidas.

**RF-32 — Limites de entrada e erros do Analisar**

Descrição: limite de 100 mil caracteres por análise; texto acima disso é recusado com a contagem atual; HTML colado é tratado como texto (nunca executado); erro interno mantém o texto na área e mostra um ID de erro curto.

Aceite: cole HTML com script (T5) → aparece como texto, nenhum alerta executa; cole acima do limite → mensagem com o número de caracteres; recarregue → nada foi salvo pela metade.

### 3.5 Configurações

**RF-33 — Gerenciar fontes**

Descrição: mesma gestão do RF-13, centralizada aqui: adicionar, editar nome/URL, ativar/desativar e remover. Validação de URL por tipo.

Aceite: adicione, edite e remova uma fonte → as mudanças refletem em Descobrir na hora; URL inválida → mensagem e nada é salvo.

**RF-34 — Conexões e tokens**

Descrição: para WaniKani, Renshuu e YouTube API, mostra apenas o status (não configurado / configurado / inválido / conectado), a última sincronização e instruções de como editar o `.env` fora do projeto. **Nunca** mostra, mascara, copia ou registra o valor do token.

Aceite: com o `.env` preenchido, a tela mostra "conectado" e a data; apague o valor do `.env` e reinicie → "não configurado"; um token errado → "inválido" com instrução; em nenhum caso a tela exibe qualquer parte do token (confira também o código-fonte da página com Ctrl+U, se quiser).

**RF-35 — Testar conexão, sincronizar agora e desconectar**

Descrição: botões por fonte. Testar faz uma chamada mínima autorizada; sincronizar atualiza o cache; desconectar desativa a fonte no app (não apaga o token do `.env`).

Aceite: clique em testar com token válido → "conectado, usuário X" em menos de 10 s; com token inválido → mensagem clara em vez de erro técnico; desconectar → os dados da fonte somem do Hoje e do conhecimento, mas o `.env` continua intacto (o status volta a "não conectado"); religar → dados voltam.

**RF-36 — Preferências**

Descrição: faixa-alvo mínima e máxima (padrão 88–96), meta semanal em minutos (padrão 150), tema e modo demo.

Aceite: mude a faixa e a meta → os selos e as barras se ajustam imediatamente; valores inválidos (mínimo ≥ máximo, meta negativa) → mensagem e não salva.

**RF-37 — Listas de conhecimento**

Descrição: três abas: manual (conhecidas que você marcou), base (lista embutida, somente leitura, com versão) e ignoradas (com desfazer). Importar/exportar a manual em CSV ou TXT (uma palavra por linha).

Aceite: marque uma palavra no Analisar → aparece na aba manual; importe um arquivo com 3 palavras → as 3 aparecem; remova uma → volta a desconhecida; desfaça uma ignorada → volta à lista de novas.

**RF-38 — Dados: backup, exportar e limpar**

Descrição: "baixar backup do banco" (arquivo SQLite), "exportar dados" (JSON legível) e "limpar dados" com confirmação por digitação. O modo demo nunca toca no banco real.

Aceite: clique em backup → um arquivo é baixado; em exportar → JSON abre e contém conhecidas, registros e materiais; "limpar" pede confirmação, e depois o app volta ao onboarding; cancelar → nada muda.

**RF-39 — Sobre, versão, créditos e avisos**

Descrição: versão do app, data, créditos de dados (JMdict CC BY-SA, Sudachi e outras licenças reais do que for usado), aviso "ferramenta não oficial do WaniKani" e "não afiliado ao Renshuu/YouTube".

Aceite: a tela lista cada fonte de dados usada e a licença correspondente; o aviso de não oficial aparece no Sobre e no rodapé.

### 3.6 Motor de conhecimento e análise

**RF-40 — Tokenização e normalização**

Descrição: tokenizador japonês único para todo o app: **SudachiPy + SudachiDict Core** (Apache-2.0), modo C, com lematização (decisão confirmada na Etapa 0). Normaliza NFKC antes de tokenizar, remove espaços repetidos e preserva a posição dos tokens para colorir o texto original.

Aceite: o mesmo texto colado em Analisar e usado como legenda de um material gera a mesma contagem de tokens e a mesma %; emojis, pontuação e quebras de linha não viram palavras.

**RF-41 — Classificação de tokens**

Descrição: cada token recebe um estado:
- **neutro:** pontuação, números, tokens só em latim, emoji e espaços;
- **conhecida:** lema presente na lista base, na manual, no WaniKani Guru+ ou no Renshuu (quando ativo);
- **ignorada:** lema na lista de ignoradas;
- **desconhecida:** todo o resto.
A precedência é: ignorada > conhecida > desconhecida > neutra (a ignorada exclui a palavra da conta).

Aceite: em T3, "2026" e "JLPT N5" são neutros (não entram na conta); em T1, は e を são conhecidas pela base; marque uma palavra como ignorada → ela muda de cor e de estado.

**RF-42 — Cálculo de cobertura e palavras novas**

Descrição — regras fechadas:
- Denominador = número de tokens ocorridos que não são neutros nem ignorados.
- Numerador = tokens ocorridos classificados como conhecidos.
- Cobertura (%) = numerador ÷ denominador × 100, arredondada a 1 decimal.
- Cada **ocorrência** desconhecida conta no denominador (você não entende a palavra de novo a cada vez que ela aparece).
- A **lista** de palavras novas mostra cada lema uma vez, com a contagem de ocorrências.
- Cobertura por léxico (palavras únicas) é exibida como número secundário, para diagnóstico, nunca como número principal.
- Partículas e auxiliares da lista base contam como conhecidas e entram no denominador.
- Texto vazio ou só neutro → cobertura "n/d" e mensagem, nunca divisão por zero.

Aceite: em T2, se o total não neutro é N e 猫 ocorre 3 vezes, marcar 猫 como conhecida aumenta a % em exatamente 3/N × 100 (com tolerância de arredondamento); a % principal e a "por léxico" aparecem separadas e rotuladas; ignorar 猫 diminui o denominador em 3 e a % muda para um valor calculável à mão a partir dos números mostrados.

**RF-43 — Dicionário: leitura, significado e frequência**

Descrição: dicionário local **JMdict_e do EDRDG** (CC BY-SA 4.0, com atribuição e atualização periódica) para leitura em kana, gloss em inglês e prioridade de frequência (marcadores do JMdict). A entrada é escolhida pela classe gramatical do token; se ainda for ambígua, mostrar até 2 sentidos com o mesmo destaque. Frequência exibida = ocorrências no texto (primária) + prioridade do dicionário (secundária). Sem entrada → "sem definição no dicionário" e um link para pesquisar no Renshuu/WaniKani.

Aceite: uma palavra comum mostra leitura e gloss; uma palavra rara inventada mostra "sem definição"; a ordem da lista usa ocorrências antes de prioridade.

**RF-44 — Precedência das fontes de conhecimento**

Descrição: uma palavra pode aparecer em várias fontes. Regra: ignorada (manual) > conhecida manual > WaniKani Guru+ > Renshuu (quando ativo) > lista base. A tela de palavra mostra de qual fonte veio o estado atual.

Aceite: marque no Analisar uma palavra que também existe no WaniKani como "já sei" → o estado passa a ser manual; desfaça → volta a ser WaniKani; ignore → vira ignorada em qualquer caso.

**RF-45 — Ranking de sugestões**

Descrição — fórmula única, exibida no "Por que este?":
- Só entram materiais com análise concluída.
- `F = 100` se cobertura dentro da faixa; senão `max(0, 100 − 3 × distância em pontos percentuais até a faixa mais próxima)`.
- `R = min(100, 50 × (média de ocorrências por palavra nova − 1))`, com piso 0; palavras novas com 1 ocorrência dão 0, com 3 ocorrências dão 100 (média).
- `Q = 100` (legenda manual), `80` (colada), `60` (automática).
- `Ajuste = 0` sem feedback; `−30` para "muito difícil"; `0` para "bom"; `−10` para "muito fácil". O ajuste de uma fonte é a média dos últimos 5 feedbacks dela, limitado a ±10, e entra como desempate.
- `Nota = 0,6 × F + 0,3 × R + 0,1 × Q + Ajuste`.
- Empate → menor duração, depois mais recente.
- Sem legenda → fora do ranking; fica na seção "sem análise".

Aceite: com três materiais, a nota exibida de cada um bate com a conta feita à mão a partir dos valores mostrados; marcar "muito difícil" no primeiro derruba a nota dele em 30 e o reordena; um material sem análise não tem nota e aparece fora da lista ordenada.

---

## 4. Requisitos não funcionais

**NFR-01 — Custo zero.** Nenhum serviço pago, nenhuma assinatura, nenhuma chave que exija cartão. Usar apenas WaniKai/Renshuu (contas do usuário), YouTube Data API (cota gratuita), RSS e bibliotecas de legenda gratuitas. Se a cota acabar, o app degrada (cache) e explica; não cobra.

**NFR-02 — Privacidade e segredos.** Tokens apenas no `.env` externo (`C:\Users\markr\.config\japanese-study\.env`). Nunca aparecem em HTML, logs, mensagens de erro, banco, capturas ou commits. Texto colado é analisado localmente e não é enviado a nenhum serviço externo. Só metadados necessários vão para WaniKani, Renshuu e YouTube. O `.gitignore` ignora `.env`, bancos e logs. A IA nunca abre nem imprime o `.env`.

**NFR-03 — Dados locais.** SQLite em um arquivo dentro da pasta de dados do projeto; um usuário; WAL ligado; backup/exportação em um clique (RF-38).

**NFR-04 — Desempenho.** Início do app em até 5 s; Hoje em até 2 s com cache; primeiros cartões de Descobrir em até 5 s após RSS; análise de 10 mil caracteres em até 3 s; análise de legenda em segundo plano sem bloquear a navegação; atualização da UI a cada ~2 s enquanto houver fila.

**NFR-05 — Resiliência e offline.** Recursos locais continuam sem internet: analisar texto, histórico, listas de conhecimento, registro manual, backup e configurações. Recursos online mostram estado claro ("sem internet", "usando cache de HH:MM") e nunca tela branca.

**NFR-06 — Tratamento de erros.** Toda mensagem é em português, curta e acionável, sem stack trace, sem nome de tabela, sem token. Erro inesperado mostra um ID curto e grava o detalhe num log local sem segredos. Cada situação da seção 5.4 tem mensagem e ação previstas.

**NFR-07 — Segurança básica.** Autoescape do Jinja ligado; texto colado é sempre tratado como texto (RF-32); URLs coladas só aceitam http/https públicos (bloquear localhost, 127.0.0.1 e faixas privadas para evitar SSRF); formulários usam POST; cookies inexistentes no MVP (uso local); nenhuma resposta da API é inserida na página como HTML bruto sem sanitização.

**NFR-08 — Interface.** Responsivo de 360 px a desktop; claro e escuro; contraste legível; status nunca só por cor; foco de teclado visível; fontes japonesas do sistema com fallback; sem animações que atrapalhem.

**NFR-09 — Manutenibilidade.** Testes automáticos com um comando único (`pytest`), cobrindo o motor de cobertura e as regras de ranking; modo demo; README curto com como rodar, testar e restaurar backup; um commit por etapa; nenhuma feature além da etapa atual.

**NFR-10 — Licenças e atribuições.** Mostrar no Sobre as licenças de JMdict (CC BY-SA), Sudachi (Apache-2.0 a confirmar), Tailwind e Chart.js (CDN, licenças dos projetos) e o aviso de ferramenta não oficial do WaniKani e não afiliada ao Renshuu/YouTube.

**NFR-11 — Idioma.** Interface em PT-BR. Glosses dos significados em inglês no MVP. Textos de ajuda curtos e sem jargão.

**NFR-12 — Quotas e limites.** Cache obrigatório para YouTube API, WaniKani, Renshuu e RSS; backoff exponencial em 429; uma requisição por vez por fonte; nunca repetir em loop; o usuário pode forçar atualização, mas vê o estado.

---

## 5. Telas e fluxos

### 5.1 Estrutura global

- Barra superior com nome do app, abas Hoje · Descobrir · Analisar · Configurações e um indicador discreto de conexões (bolinha + "2 fontes").
- Conteúdo com largura máxima confortável, cartões com cantos arredondados e sombra leve.
- Rodapé: "dados locais · ferramenta não oficial do WaniKani · não afiliada ao Renshuu ou YouTube".
- Tema claro/escuro e foco de teclado visível.

### 5.2 Hoje

**Aparece:**
1. Cabeçalho com data, meta semanal (barra) e streak.
2. Cartões de revisões pendentes (WaniKani, Renshuu) com links.
3. Registro manual: formulário + lista de hoje.
4. Cartões-resumo (4 números).
5. Três gráficos: tempo por semana, vocabulário conhecido, cobertura dos consumidos.

**Estados vazios:** primeiro uso (onboarding), WaniKani/Renshuu não conectados, nenhum registro hoje, nenhum material consumido, nenhum dado para os gráficos.
**Estados de erro:** token inválido, API fora, sem internet, limite de requisições. Cada bloco falha sozinho; os outros continuam.

### 5.3 Descobrir

**Feed:** barra de filtros, botão atualizar fontes, grade de cartões, seção "sem análise" e botão "adicionar URL/texto".
**Detalhe do material:** rota própria com tudo do RF-20.
**Estados vazios:** nenhuma fonte; fontes sem novidades; nenhum material analisado ainda; filtros sem resultado.
**Estados de erro:** fonte inválida/fora, legenda indisponível (selo + colar), busca sem chave, cota, sem internet.

### 5.4 Analisar

**Aparece:** área de texto, contador de caracteres, botão Analisar; resultado com resumo, texto colorido, legenda e lista de palavras novas; histórico abaixo.
**Estados vazios:** nenhuma análise ainda, com T1 de exemplo clicável.
**Estados de erro:** texto vazio, acima do limite, erro interno, texto sem tokens reconhecíveis.

### 5.5 Configurações

Seções em ordem: Fontes · Conexões · Preferências · Conhecimento · Dados · Sobre. Cada seção funciona sozinha e tem seus estados de erro (URL inválida, token inválido, valor inválido, confirmação).

### 5.6 Fluxos principais

1. **Primeira execução:** abrir → onboarding → conectar WaniKai (opcional) → adicionar fonte → Descobrir.
2. **Conectar WaniKani:** editar o `.env` fora do projeto (instrução na tela) → reiniciar o app → Configurações mostra conectado → sincronizar → Hoje mostra revisões.
3. **Descobrir e assistir:** Descobrir → atualizar fontes → cartões aparecem → filtrar → abrir detalhe → salvar ou assistir → marcar assistido → cobertura entra no gráfico.
4. **Sem legenda:** cartão com "análise indisponível" → colar legenda → análise → ranking atualizado.
5. **Analisar texto:** Analisar → colar → ver % e palavras novas → marcar já sei/ignorar → ver % mudar → histórico.
6. **Registrar estudo:** Hoje → formulário → salvar → barra e gráfico mudam.
7. **Desconectar:** Configurações → desconectar → dados somem das telas, `.env` intacto.

---

## 6. Modelo de dados

SQLite, um arquivo, timestamps em UTC ISO 8601 (exceto datas de registro em YYYY-MM-DD local). Chaves estrangeiras ativas. Nenhum campo guarda token.

**app_settings** — `key` PK, `value`, `updated_at`.

**sources** — `id` PK, `kind` (youtube_channel | podcast | site | rss_text), `name`, `url` único, `channel_id` (nullable), `enabled` (0/1), `created_at`, `last_fetch_at`, `last_status` (ok | error | never), `last_error`.

**materials** — `id` PK, `source_id` FK nullable, `kind` (video | text), `url` único, `external_id`, `title`, `author`, `thumbnail_url`, `duration_seconds`, `published_at`, `subtitle_status` (unknown | manual | auto | none | pasted), `saved` (0/1), `watched` (0/1), `feedback` (nullable: hard | good | easy), `consumed_at`, `consumed_coverage`, `created_at`, `updated_at`.

**subtitles** — `id` PK, `material_id` FK, `origin` (api_manual | api_auto | pasted), `language`, `text`, `char_count`, `fetched_at`; único por (`material_id`, `origin`).

**analyses** — `id` PK, `material_id` FK nullable, `input_hash`, `origin` (text | subtitle), `text_chars`, `token_count`, `known_tokens`, `unknown_tokens`, `ignored_tokens`, `neutral_tokens`, `coverage_pct`, `lexical_coverage_pct`, `band` (hard | ideal | easy | na), `created_at`.

**analysis_words** — `id` PK, `analysis_id` FK, `lemma`, `surface_examples`, `reading`, `gloss`, `occurrences`, `state_at_analysis` (known | unknown | ignored).

**word_knowledge** — `lemma_norm` PK, `display`, `reading`, `status` (known | ignored), `origin` (manual | wanikani | base | renshuu), `source_ref`, `created_at`, `updated_at`.

**knowledge_events** — `id` PK, `lemma_norm`, `status`, `origin`, `created_at` (alimenta o gráfico RF-09).

**wanikani_subjects_cache** — `subject_id` PK, `object_type` (vocabulary | kana_vocabulary | kanji | radical), `characters`, `slug`, `level`, `data_updated_at`.

**wanikani_assignments_cache** — `subject_id` PK, `srs_stage`, `available_at`, `started_at`, `passed_at`, `burned_at`, `data_updated_at`.

**wanikani_summary_cache** — `id` PK (linha única), `fetched_at`, `reviews_available`, `lessons_available`, `next_review_at`.

**renshuu_profile_cache** — `id` PK (linha única), `fetched_at`, `today_all`, `today_vocab`, `today_grammar`, `today_kanji`, `today_sent`, `total_studied`, `streak_days`, `level_progress_json`, `raw_json`.

**renshuu_usage_cache** — `id` PK, `fetched_at`, `calls_today`, `daily_allowance`.

**study_logs** — `id` PK, `date` (YYYY-MM-DD), `category` (grammar | listening | reading | video | other), `minutes`, `note`, `origin` (manual | wanikani | renshuu), `created_at`.

**daily_stats** — `date` PK, `known_words`, `ignored_words`, `minutes_studied`, `materials_consumed`, `avg_coverage`.

**api_cache** — `cache_key` PK, `payload`, `fetched_at`, `expires_at`.

**jobs** — `id` PK, `kind` (analyze_material | refresh_source | sync_wanikani | sync_renshuu), `ref_id`, `status` (pending | running | done | failed), `progress`, `error`, `created_at`, `started_at`, `finished_at`.

**app_logs** — `id` PK, `level`, `message`, `context_json` (sem segredos), `created_at`.

Regras: `materials.url` único; `word_knowledge` é a fonte do estado atual; `knowledge_events` é histórico; exclusões de fonte não apagam materiais salvos/assistidos (viram `source_id` nulo com selo "fonte removida").

---

## 7. Integrações

### 7.1 WaniKani

**O que o app usa:** `/user` (nome, nível), `/assignments` (estágio SRS, disponível em), `/subjects` (vocabulário e kana), `/summary` (revisões e lições disponíveis).

**Autenticação:** token pessoal em `Authorization: Bearer`, cabeçalho `Wanikani-Revision: 20170710`, HTTPS. Token no `.env` externo.

**Regra de conhecimento:** vocabulário e kana com `srs_stage >= 5` (Guru+) contam como conhecidos. Kanji e radicais não marcam palavras sozinhos.

**Cache:** sincronização manual + automática no máximo a cada 6 h; usar paginação e `updated_after`; guardar subjects e assignments localmente.

**Limite:** 60 requisições/minuto (documentado). O app faz uma requisição por vez e respeita `429` com backoff.

**Quando falha:** 401 → "Token do WaniKani inválido ou expirado. Edite o `.env` e reinicie."; 429 → "Limite do WaniKani atingido; tento de novo em instantes."; 5xx/timeout → "Não consegui falar com o WaniKani agora; mostrando dados de HH:MM." com os dados em cache; sem token → "WaniKani não conectado" + instruções. Nunca apaga o cache por causa de erro.

### 7.2 Renshuu

**O que a documentação consultada mostra** (`https://api.renshuu.org/api-docs`, consultado em 08/12/2026): autenticação bearer; `/profile` com contadores do dia e totais por tipo, progresso por nível JLPT e streaks; `/heatmap` com o calendário semanal; `/schedule` com as schedules e as contagens de revisão/novos do dia; `/schedule/{id}/list` com os termos da schedule paginados (50 por página), cada um com `user_data.mastery_avg_perc`; `/word/search`, `/kanji/search`, `/grammar/search` para dicionário; `/lists` e `/list/all/{termtype}`. Toda resposta traz o uso diário da API.

**O que o MVP usa (decidido na Etapa 0):**
- Progresso: `/profile` (hoje, total, streak, níveis JLPT) e `/heatmap`.
- Revisões do dia: `/schedule` (soma de revisões pendentes por schedule).
- Cobertura: percorrer as schedules com `/schedule/{id}/list` e tratar como conhecido o termo com `mastery_avg_perc >= 70` (limiar configurável). A sincronização é incremental, com cache de até 7 dias e botão "sincronizar agora"; a cota real é de **500 chamadas/dia** e o app mostra o consumo retornado pela API.
- O app não escreve nada no Renshuu no MVP.

**Quando falha:** 401/403 → chave inválida ou recurso Pro; cota diária esgotada → aviso e dados em cache; 5xx/timeout → cache + aviso; sem chave → não conectado. Nunca apaga o cache por causa de erro.

### 7.3 YouTube RSS

**O que o app usa:** feed público do canal (`https://www.youtube.com/feeds/videos.xml?channel_id=...`), que traz os vídeos recentes com título, link, data e miniatura. É a descoberta padrão, sem chave de API.

**Limitações:** traz só os itens recentes do canal (não o catálogo inteiro) e **não traz duração nem legenda**. Duração/velocidade só existem depois de obtidas por outra via; se não existirem, o cartão mostra "—" e o filtro correspondente não exclui por falta de dado.

**Quando falha:** canal inválido (feed vazio) → "canal sem vídeos ou URL incorreta"; 404/timeout → erro na fonte com "tentar de novo"; as outras fontes continuam.

### 7.4 YouTube Data API (opcional)

**O que o app usa:** `search.list` com `type=video`, `q`, `relevanceLanguage=ja` e `videoCaption=closedCaption` (parâmetro confirmado na documentação em 08/12/2026; na Etapa 0 retornou 10/10 vídeos com legenda declarada, mas **não garante que a legenda é em japonês** nem distingue manual de automática); em seguida `videos.list` para duração e detalhes.

**Cota:** a busca é a chamada mais cara; a cota gratuita é diária e limitada (valor exato **[Etapa 0]**). Por isso: cache de 24 h por busca, busca sob demanda, `maxResults` pequeno e nenhuma busca automática em segundo plano.

**Quando falha:** sem chave → campo desabilitado com instrução; 403 de cota → aviso e resultados em cache; 400 → "busca inválida"; 5xx → tentar de novo.

### 7.5 Legendas

**O que o app usa:** uma biblioteca não oficial (ex.: youtube-transcript-api) e/ou yt-dlp para baixar **apenas legendas**, manual primeiro e automática como fallback. **Medido na Etapa 0** com `youtube-transcript-api` 1.2.6 em 30 vídeos: 5 com legenda manual (17%), 15 só automática (50%), 7 sem legenda japonesa (23%), 3 com legendas desabilitadas (10%), 0 erros. **Total legível: 67%.** Um download de teste trouxe 11.937 caracteres em 0,8 s.

**Regras:** uma legenda por material (a manual vence a automática); texto guardado localmente para análise; nada de vídeo baixado; uso pessoal, sem redistribuição; o módulo é isolado para poder quebrar sem derrubar o app.

**Quando falha:** selo "análise indisponível" + botão "colar legenda"; até 3 tentativas por material por sessão; a falha nunca remove o cartão nem impede salvar/assistir.

### 7.6 Fontes de texto (RSS/podcast/artigo)

**O que o app usa:** RSS do site ou texto colado; extração do conteúdo principal quando possível. Se a extração falhar, mostra o link e oferece colar o texto. Podcasts entram se tiverem transcrição pública; se não, ficam como link sem análise.

---

## 8. Etapas

Cada etapa termina com: testes passando, README atualizado, modo demo funcionando, um commit e um resumo do que foi entregue. Você só pede a etapa atual; nada além.

### Etapa 0 — Verificação (sem app)

**Objetivo:** trocar suposições por números antes de construir.

**Entregáveis** (relatório em `docs/etapa-0/relatorio.md`, sem UI):
1. WaniKani: token válido, nível, contagens de subjects/assignments, quantas palavras em Guru+, revisões/lições agora e cabeçalhos de limite.
2. Renshuu: campos reais de `/profile` e `/heatmap`; quais endpoints úteis funcionam; se há caminho em massa para "conhecidas"; cota diária; o que exige Pro.
3. YouTube: 5 canais para iniciantes, ~30 vídeos; quantos têm legenda legível (%), manual vs automática; RSS funciona em todos; busca com `videoCaption` retorna o que promete; quota consumida.
4. Legendas: testar a biblioteca candidata nos mesmos ~30 vídeos; taxa de sucesso e falhas típicas.
5. Tokenizador: comparar 2 candidatos (SudachiPy e fugashi/UniDic) em 3 textos de teste; cobertura estável, tempo, instalação no Windows e licenças.
6. Dicionário: JMdict cobre quantos tokens dos textos; leitura e gloss presentes; licença.
7. Lista base inicial: ~200 itens (partículas, auxiliares, palavras muito comuns) com fonte declarada.
8. Tabela final de decisão: **seguir / ajustar / descartar** para cada fonte.

**Aceite (você verifica):** o relatório tem números reais e uma decisão por integração; você lê e aprova. Nenhuma tela do app foi construída. Se a legenda tiver sucesso baixo, a descoberta segue com "colar legenda"; se o Renshuu não tiver nada útil, ele é adiado; se a busca do YouTube não filtrar legenda como esperado, o filtro sai do escopo e a busca continua sem ele.

### Etapa 1 — MVP visual + medidor

**Entregáveis:** esqueleto das 4 telas (Hoje e Descobrir podem estar vazias com estado "em breve"), tema, Analisar funcionando com lista base + manual, histórico, testes, demo, README.

**Aceite (você faz):** rode o app pelo comando do README; cole T1 → vê texto colorido, % e palavras novas; marque "já sei" → a % muda na hora; ignore uma palavra → o denominador muda; recarregue → histórico salvo; tema escuro persiste; janela estreita continua utilizável; `pytest` passa e os textos T1–T4 têm resultado esperado no relatório de testes. Já parece um app, não uma página crua.

### Etapa 2 — WaniKani

**Entregáveis:** leitura do token, sincronização, cache, conhecidas Guru+, revisões no Hoje (versão mínima), erros tratados, desconectar.

**Aceite (você faz):** configure o token no `.env` externo e reinicie → Configurações mostra conectado; sincronize → o número de palavras conhecidas do WaniKani bate com o perfil do site em ±5%; confira 10 palavras aleatórias que você domina → todas aparecem como conhecidas no Analisar; cole o mesmo T1 antes e depois → a cobertura sobe ou fica igual, nunca cai; troque o token por um inválido → mensagem clara e dados em cache preservados; desconecte → volta ao estado base + manual.

### Etapa 3 — Descoberta MVP

**Entregáveis:** fontes por RSS, fila de análise em segundo plano, cartões com selos, filtros, colar legenda, salvar/assistido.

**Aceite (você faz):** adicione 3 canais → vídeos reais aparecem em ≤5 s; os selos preenchem sozinhos; um vídeo sem legenda aparece com "análise indisponível" e sem erro; cole T6 nele → ganha cobertura e selo "colada"; salve e marque assistido → persiste após recarregar; um canal inválido mostra erro só nele; a fila termina e a barra some.

### Etapa 4 — Hoje + Progresso

**Entregáveis:** cabeçalho, meta, streak, registro manual, revisões (se conectado), 3 gráficos, cartões-resumo, estados vazios.

**Aceite (você faz):** sem nenhuma API conectada → Hoje mostra registro manual, gráficos com estado vazio e explicação; registre 20 min de leitura → barra e gráfico mudam; mude a meta → barra se ajusta; com WaniKai conectado → revisões batem com o site (±1); marque um material como assistido → ele entra no gráfico de cobertura; tudo persiste após reiniciar.

### Etapa 5 — Renshuu

**Entregáveis:** `/profile` e `/heatmap` com cache, cartões no Hoje, revisões de hoje via `/schedule`; cobertura via `/schedule/{id}/list` com limiar de domínio (padrão 70, configurável), sincronização incremental, consumo da cota visível e desconectar.

**Aceite (você faz):** conecte a chave → os números de hoje e o streak batem com o renshuu.org (±1); as revisões de hoje somam o que o site mostra (±1); um termo com domínio ≥70 aparece como conhecido no Analisar e um com domínio <70 não; mude o limiar em Configurações → a cobertura recalcula; desconecte → os cartões somem, o cálculo volta a WaniKani + manual e o app continua; a tela mostra quantas chamadas da cota foram usadas.

### Etapa 6 — Busca por palavra-chave e ranking com feedback

**Entregáveis:** busca YouTube com cache, filtro de legenda quando houver, fórmula de ranking completa, "Por que este?", feedback e ajuste.

**Aceite (você faz):** busque um tema → sugestões ordenadas com nota e explicação; marque "muito difícil" no topo → após recarregar ele cai pelo menos 3 posições ou sai do topo; marque "bom" → não é penalizado; material sem análise fica fora do ranking; repetir a busca não duplica e responde do cache; sem chave o campo explica o que falta.

---

## 9. Plano de testes

### 9.1 Textos de exemplo

Os textos abaixo são a base de teste do medidor. A % exata é calibrada na Etapa 0/1; o que vale desde já são as invariantes.

**T1 — iniciante:** 私は毎日日本語を勉強します。

**T2 — repetição:** 猫が好きです。猫は可愛いです。猫が走ります。

**T3 — mistura de scripts:** 2026年に東京でJLPT N5を受けました。

**T4 — intermediário casual:** 昨日、友だちと渋谷に行って、映画を見た。めっちゃ楽しかった！

**T5 — entradas inválidas:** vazio; só espaços; `<script>alert(1)</script>`; texto com 100.001 caracteres.

**T6 — legenda colada:** 「ねえ、見て！あの猫、めっちゃかわいい！」「また猫を見てる…」

### 9.2 Resultados esperados

| ID | Entrada / ação | Resultado esperado |
|---|---|---|
| CT-01 | Analisar T1 | Sem erro; cobertura alta (acima de 80% só com a base e ≥90% após WaniKani); partículas は/を conhecidas; palavras fora da base listadas uma vez cada |
| CT-02 | Analisar T2 | 猫 aparece **uma vez** na lista, com 3 ocorrências; marcar 猫 como conhecida sobe a % em exatamente 3/N (N = tokens não neutros, exibido na tela) |
| CT-03 | Analisar T3 | "2026" e "JLPT N5" são neutros e não entram no denominador; 東京 aparece como nova |
| CT-04 | Analisar T4 | Sem erro; pelo menos 4 palavras novas; a lista ordena por ocorrências |
| CT-05 | T5 vazio/espacos | Mensagem "Cole um texto para analisar"; nada salvo no histórico |
| CT-06 | T5 HTML | O script aparece como texto; nenhum alerta executa |
| CT-07 | T5 longo | Mensagem do limite com a contagem; texto permanece na área |
| CT-08 | T6 colar legenda em um vídeo | Análise concluída; selo "colada"; cobertura exibida; persiste após recarregar |
| CT-09 | Analisar T1 duas vezes | Mesma %, mesma lista, mesma ordem (determinismo) |
| CT-10 | Ignorar uma palavra de T1 | Ela sai da lista; o denominador cai pelo número de ocorrências; a % calculável à mão bate (tolerância 0,1) |
| CT-11 | WaniKani token inválido | Mensagem em português, sem token; dados em cache continuam |
| CT-12 | Renshuu sem chave | Cartões "não conectado"; Hoje funciona sem eles |
| CT-13 | Fonte RSS inválida | Erro só naquela fonte; os outros cartões continuam |
| CT-14 | Sem internet | Analisar, histórico e registro manual funcionam; Descobrir mostra aviso |
| CT-15 | Feedback "muito difícil" | Nota cai 30; material desce no ranking após recarregar |
| CT-16 | Modo demo ligado/desligado | Dados fictícios aparecem e desaparecem; banco real intacto |
| CT-17 | Backup | Arquivo baixado abre como SQLite e tem os dados; exportar JSON contém as tabelas principais |

### 9.3 Testes de API (com dados reais)

- WaniKani: token válido, inválido, sem internet, 429 (simulado), cache.
- Renshuu: chave válida, inválida, sem chave, cota esgotada (simulada), endpoint Pro (se ocorrer).
- YouTube RSS: canal válido, inválido, offline.
- YouTube API: sem chave, chave inválida, cota esgotada (simulada), busca repetida (cache).
- Legendas: com manual, só automática, sem legenda, falha de rede, texto colado.

### 9.4 Testes por etapa

Cada etapa entrega um checklist curto no README com os casos acima que ela cobre. Nenhuma etapa é aceita só com "funciona"; o checklist marca cada caso como passou ou falhou.

---

## 10. Riscos e perguntas em aberto

### 10.1 Riscos

| Risco | Impacto | Mitigação |
|---|---|---|
| Legendas difíceis de obter ou biblioteca quebrada | Alto | Módulo isolado; "colar legenda" sempre disponível; medir na Etapa 0 |
| Uso não oficial do YouTube/ToS | Médio/Alto | Uso pessoal, sem redistribuir conteúdo; isolar e documentar |
| Tokenizador casar mal com as palavras do WaniKani | Médio | Normalização por lema e aliases; fase de ajuste após a Etapa 2 |
| Renshuu sem endpoint em massa ou com cota curta | Médio | Usar só progresso; descartar se nada for útil (D-03) |
| Cota da YouTube API | Médio | Cache 24 h, busca sob demanda, sem busca automática |
| Tailwind/Chart.js via CDN sem internet | Baixo | Fallback de CSS mínimo; gráficos somem com aviso, não quebram |
| Escopo crescendo ("aproveitar para melhorar") | Alto | Uma etapa por vez; PRD vence; nada fora do pedido |
| Perda do SQLite | Alto | Backup/exportação (RF-38); documentar restauração |
| Vazamento de token em log/erro | Alto | `.env` externo, log redigido, revisão de erros (NFR-02) |
| Marca/UI do WaniKani | Baixo | UI própria e aviso de não oficial |
| Fonte inicial curada ruim | Médio | Validada na Etapa 0 com vídeos reais |

### 10.2 Perguntas em aberto (e quando serão respondidas)

1. ~~O `videoCaption=closedCaption` filtra manual, automática ou ambas?~~ Resolvido: garante legenda declarada (10/10 na amostra), não garante a língua nem distingue manual de automática.
2. ~~Qual a taxa real de legendas legíveis nos canais de iniciante?~~ Resolvido: 67% (17% manual, 50% automática) em 30 vídeos.
3. ~~O Renshuu tem um caminho em massa para "conhecidas" dentro da cota? Exige Pro?~~ Resolvido: sim, `/schedule/{id}/list` com `mastery`; cota de 500 chamadas/dia; o teste não exigiu Pro. Limiar 70.
4. ~~Qual tokenizador performa melhor nos textos reais (SudachiPy vs fugashi)?~~ Resolvido: SudachiPy + SudachiDict Core.
5. ~~A biblioteca de legendas funciona neste Windows, com quais falhas típicas?~~ Resolvido: youtube-transcript-api 1.2.6, 0 erros em 30 vídeos; 33% sem legenda japonesa.
6. A faixa-alvo 88–96% é boa para o seu nível? Ajustar após a primeira semana de uso.
7. Legenda colada deve valer Q=80 no ranking ou depender de você confirmar a origem? Começa em 80; revisar na Etapa 3.
8. "Muito fácil" deve mesmo penalizar (−10) ou só "muito difícil" deve? Mantido −10 até você usar e dizer.
9. Traduzir os glosses para PT-BR no futuro? Fora do MVP.
10. Hospedar depois? Fora do MVP; se um dia acontecer, revisar tokens e autenticação.

### 10.3 Lista consolidada "a verificar na Etapa 0" (concluída)

Concluída em 08/12/2026. Relatório: `docs/etapa-0/relatorio.md`.

O que segue pendente para a Etapa 1 em diante:
- Curadoria da lista base v0 (226 itens) e revisão do limiar de domínio do Renshuu (70) com uso real.
- Confirmar o custo exato em cota de cada chamada da YouTube Data API.
- Escolher as fontes curadas iniciais definitivas com o dono do produto (as 5 testadas são válidas).
