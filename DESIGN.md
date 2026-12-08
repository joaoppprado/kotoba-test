# Design system — kotoba

Superfície **Operate** (ferramenta diária). Direção: caderno de estudo. Papel quente, tinta, um selo vermelho. Contenção e precisão; nada de enfeite.

## Tokens

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| paper | `#F7F4EE` | `#111418` | fundo |
| surface | `#FFFDF9` | `#191E25` | cartões, campos |
| ink | `#1F2933` | `#E7E4DD` | texto, ação primária |
| muted | `#667085` | `#98A2AC` | secundário |
| line | `#E4DED3` | `#2B323B` | bordas |
| accent | `#B23A2E` | `#D9695C` | marca, foco, erro, desconhecido |
| known | `#2F7D5A` | `#6FBF95` | cobertura conhecida |
| ignored | `#8B8F98` | `#7B838D` | ignorado |

Sem sombras pesadas. Profundidade = borda + superfície. Nunca cartões aninhados.

## Tipografia

- Uma família de UI: Segoe UI/system-ui. Sem fonte de display.
- Escala fixa em rem, razão ~1.2: 12/14/15/17/20/30 px.
- Japonês: Yu Gothic UI > Hiragino Sans > Meiryo > Noto Sans JP.
- Linha de leitura 65–75ch; tabelas podem ser densas.

## Espaçamento e layout

Base 4/8 px. Seção 32–40 px. Largura máxima 64rem (5xl); 72rem (6xl) no Analisar. Grid quebra em uma coluna abaixo de 768 px. Nada de overflow em 400 px.

## Componentes

- `.nav-link`: texto muted; ativo com sublinhado accent de 2 px, sem pílula.
- `.btn-primary`: fundo ink, texto paper. `.btn-quiet`: borda line. `.btn-ghost`: só texto.
- `.field`: borda line, fundo surface, foco accent de 2 px.
- `.chip`: difícil/ideal/fácil/na, sempre com rótulo textual.
- `.tok`: conhecido (verde translúcido), novo (vermelho translúcido), ignorado (cinza tracejado), neutro.
- `.seg`: controle segmentado para tema.

## Estados

Todo controle tem hover, foco visível, ativo e desabilitado. Toda tela tem vazio, carregando, erro e sucesso. Erro nomeia o problema e a recuperação. Status nunca só por cor: sempre rótulo, ícone ou padrão.

## Movimento

120–150 ms, só para mudança de estado. Nenhuma animação de entrada de página.

## Regras

- Uma ação primária por bloco.
- Copy em PT-BR, curta, humana; sem "lorem".
- Sem emoji como ícone.
- Funciona com teclado e em claro/escuro/400 px.
