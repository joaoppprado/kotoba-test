# kotoba · estudo de japonês

App local para medir o que você entende de um texto japonês, guardar o histórico e (mais adiante) descobrir material no seu nível. Windows, uso pessoal, custo zero.

**Etapa atual: 6 (Busca no YouTube + ranking).** PRD em `PRD.md`.

## Rodar

No PowerShell, na pasta do projeto:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Dicionário (uma vez): coloque `JMdict_e.gz` em `data\` e rode

```powershell
.venv\Scripts\python -m app.dictionary
```

Depois:

```powershell
.venv\Scripts\python -m uvicorn app.asgi:app --reload
```

Abra http://127.0.0.1:8000. A primeira carga do dicionário pode demorar; as seguintes usam `data\dictionary.db`.

## Testar

```powershell
.venv\Scripts\python -m pytest
```

## Segredos

O `.env` real fica **fora** da pasta do projeto, em `C:\Users\markr\.config\japanese-study\.env`. Nunca crie um `.env` aqui, nunca cole token no chat e nunca commite segredo. O `.env.example` só tem os nomes das variáveis. Antes de abrir o projeto com um modelo de privacidade incerta, confirme que não existe `.env` nesta pasta.

## Dados e backup

- Banco real: `data\app.db` (SQLite).
- Modo demo: `data\demo.db`, separado; nunca toca no real.
- Dicionário estático: `data\dictionary.db`.
- Backup: com o app parado, copie `data\app.db` para outro lugar. Restaurar = devolver o arquivo com o app parado.

## Estrutura

```
app/            FastAPI, templates Jinja2/HTMX, CSS
tests/          pytest (motor, rotas, conhecimento)
data/           base_words.json, bancos SQLite (não versionar)
etapa0/         scripts e dados da Etapa 0 (não fazem parte do app)
PRD.md          fonte da verdade do produto
PRODUCT.md      contexto do produto (impeccable)
DESIGN.md       tokens e regras de UI
```

## O que já está pronto (Etapas 1–6)

- 4 telas com navegação, tema claro/escuro e estados vazios.
- Analisar: tokenização Sudachi, cobertura por ocorrência, palavras novas com leitura/gloss, marcar "já sei"/"ignorar" com recálculo imediato, histórico.
- Lista manual e ignoradas em Configurações; modo demo; testes.
- WaniKani: conexão pelo `.env` externo, sincronização com cache, palavras em Guru+ e revisões/lições no Hoje.
- Descoberta: fontes por RSS, busca por palavra-chave no YouTube (com cache), análise em segundo plano, cartões com selos, filtros, salvar/assistido, legenda colada e detalhe do material.
- Hoje: meta semanal configurável, streak, registro manual de estudo e 3 gráficos (tempo por semana, vocabulário conhecido, cobertura dos materiais consumidos).
- Renshuu: perfil, revisões do dia, cobertura por domínio com limiar configurável e cota da API visível.
- Ranking explicável por material ("por que este?") com feedback difícil/bom/fácil ajustando as próximas sugestões.

## O que ainda não existe

Todas as etapas do PRD foram implementadas. Ideias para depois: hospedagem, tradução dos significados para PT-BR e mais fontes de descoberta.

## Licenças

Dados de dicionário: [JMdict](https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project), EDRDG, CC BY-SA 4.0. Tokenização: SudachiPy + SudachiDict Core, Apache-2.0. Ferramenta não oficial do WaniKani; não afiliada ao Renshuu ou ao YouTube.
