# Japanese Study App v3

## Segredos (regra inviolavel)

- Os tokens ficam FORA desta pasta, em `C:\Users\markr\.config\japanese-study\.env`.
- NUNCA abra, leia, imprima, copie, cole ou edite esse arquivo. Nao o inclua em prompts,
  logs, commits ou respostas.
- NUNCA peca ao usuario para colar tokens no chat.
- O app le os valores via variaveis de ambiente (python-dotenv), nunca hardcoded.
- Nao crie `.env` dentro desta pasta. Se um `.env` aparecer aqui, pare e avise o usuario.
- Para checar se uma chave existe, verifique apenas se a variavel esta definida/vazia,
  sem mostrar o valor.

## Contexto

- Especificacao: `C:\Users\markr\Downloads\Especificação v3 ferramenta de estudo de japonês.md`
- PRD: `PRD.md` nesta pasta.
- Pilha: Python + FastAPI, Jinja2 + HTMX, Tailwind via CDN, Chart.js, SQLite.
