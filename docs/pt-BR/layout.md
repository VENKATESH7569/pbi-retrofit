# O arquivo de layout

O arquivo de layout guarda as decisões de um relatório: qual página vai para qual aba, quais
slicers ficam na barra, quais visuais viram cartões de indicador e como gráficos e tabelas se
organizam em linhas. É YAML (ou JSON) e é conferido contra o
[`layout.schema.json`](../../src/pbi_retrofit/schemas/layout.schema.json) antes de qualquer coisa
rodar. As chaves são em inglês; os comentários podem ser em qualquer idioma.

`pbi-retrofit inventory RELATORIO --layout layout.yaml` gera um rascunho. Comece por ele.

## Como citar páginas e visuais

- **Páginas**: nome interno, nome exibido (`Visão Geral`) ou posição (`page-2`).
- **Visuais**: qualquer um destes
  - o apelido legível do inventário: `chart-vendas-por-mes`, `slicer-regiao`;
  - o apelido neutro (tipo e ordem na página, de cima para baixo): `chart-3`, `slicer-1`.
    Inventários anonimizados usam esses;
  - o nome do visual (20 caracteres hexadecimais).

Uma referência desconhecida interrompe a migração com uma mensagem clara; nada é gravado.

## Exemplo completo

```yaml
schemaVersion: "1.0"
report:
  title: "Vendas"                # texto da caixa [title]
  navigation: tabs               # tabs | two-level
  note: "Dados sintéticos."      # texto da caixa [note] (cada página pode trocar)
  lastUpdate:                    # valor da caixa [last-update]
    table: Sales
    column: OrderDate            # ou  measure: "Ultima Atualizacao"
    aggregation: max             # max | min (só colunas)
    format: "dd/MM/yyyy"
    label: "Último pedido: "
defaults:
  pieToDonut: true               # pizza vira rosca
  splitMultiCards: true          # cartão com 3 valores vira 3 cartões
  kpiTitleCase: asis             # asis | upper
  moreFiltersPerRow: 6           # slicers por linha no painel de filtros extras
grid:                            # opcional: troca o que o modelo define
  margin: 24
  gap: 24
pages:
  - source: Visão Geral
    tab: "Visão Geral"           # texto da aba; false = página sem aba
    filters:
      main: [slicer-regiao, slicer-canal, slicer-categoria, slicer-segmento]
      right: slicer-data-do-pedido   # vai para a posição do [slicer-date]
      more: [slicer-produto, slicer-cliente]   # painel de filtros extras
    kpis:
      - card-total-de-vendas                   # dividido em um cartão por valor
      - { visual: card-unidades, title: "Unidades" }
    rows:
      - [{ visual: chart-vendas-por-mes, width: 2/3 }, { visual: chart-vendas-por-canal, width: 1/3 }]
      - [{ visual: table-produtos, width: 1, height: 450, title: "Mais vendidos" }]
    drop: [text-visao-geral, shape-7773b2]     # elementos do cabeçalho antigo
```

## Chaves

### `report`

| Chave | Significado |
| --- | --- |
| `title` | Texto da caixa `[title]` |
| `navigation` | `tabs` (uma aba por página) ou `two-level` (abas para grupos, sub-abas para páginas) |
| `groups` | Com `two-level`: `[{label, pages: [página ou {source, label}]}]` |
| `note` | Texto da caixa `[note]` |
| `lastUpdate` | `{table, column \| measure, aggregation, format, label, suffix}` |
| `tabWidth`, `tabsRight`, `tabsAlign` | Largura das abas, borda direita da última aba, alinhamento `right` ou `left` |
| `subtabs` | `{width, height}` das sub-abas (navegação em dois níveis) |

### `pages[]`

| Chave | Significado |
| --- | --- |
| `source` | A página no relatório original |
| `tab` | Texto da aba, ou `false` para página acessada só por links |
| `note` | Troca o `report.note` nesta página |
| `body` | `rows` (padrão): linha de KPIs e linhas de gráficos. `keep`: o corpo mantém a composição original (veja abaixo) |
| `filters.main` | Slicers distribuídos na área de slicers do modelo, da esquerda para a direita |
| `filters.right` | O slicer colocado onde o modelo tem `[slicer-date]`. Slicer de lista também é aceito |
| `filters.more` | Slicers do painel de filtros extras, aberto pelo `[more-filters]` |
| `kpis` | Cartões da linha de indicadores. Itens: uma referência, ou `{visual, title, titles, split}` |
| `rows` | Lista de linhas. Cada linha é uma lista de `{visual, width, height, title, as, note}` |
| `drop` | Visuais deixados de fora de propósito (cala o aviso) |

Itens das linhas:

- `width`: fração da linha, `1/2`, `2/3`, `0.25`. Padrão: partes iguais.
- `height`: em pixels. Padrão: 350 para gráficos, 450 para tabelas e matrizes. A linha fica com a
  altura do item mais alto.
- `title`: troca o título do visual.
- `as`: `donut` ou `pie`, para trocar o `pieToDonut` de um gráfico.
- `note`: `false` para não colocar o `[table-note]` abaixo de uma tabela.

## Telas montadas à mão (`body: keep`)

Algumas páginas são desenhadas à mão, e não organizadas em linhas: uma grade de cards com caixas de texto como rótulos, um
fluxo de cards de status com botões que abrem pop-ups, várias tabelas empilhadas no mesmo lugar e
alternadas por bookmarks. Levar isso para linhas quebraria tudo. Com `body: keep` o modelo troca
cabeçalho, abas, barra de filtros e tema, e o corpo abaixo mantém a composição: posições, pop-ups
ocultos, botões e bookmarks continuam funcionando. O corpo desce para baixo da barra de filtros e
se ajusta à largura do modelo (cresce no máximo 1,25 vez, por exemplo quando um painel lateral
antigo de slicers foi para a barra). `kpis` e `rows` são ignorados; `drop` lista o cabeçalho e o
fundo antigos.

O rascunho do layout sugere `body: keep` quando a página tem muitos cards que não são KPIs, visuais
de dados sobrepostos ou vários botões que abrem bookmarks.

## O que acontece com visuais não listados

Páginas fora de `pages` ficam como estão (um aviso informa). Numa página listada, um **visual
de dados** (gráfico, tabela, cartão, slicer) que não foi posicionado nem está em `drop` é removido
**com aviso**, para nada sumir em silêncio. Formas, imagens e caixas de texto do layout antigo
saem sem aviso.

## O que é sempre preservado

Consultas, ordenações, filtros de relatório, página e visual (`filterConfig`), modo do slicer,
configuração de seleção, seleção salva, grupos de sincronização, interações entre os visuais que
ficaram, pacotes de visuais personalizados e os nomes dos visuais de dados. Bookmarks que só
mostravam ou escondiam partes do layout antigo, e que nenhum botão usa mais, são removidos e
listados no `RETROFIT-REPORT.md`.

O modelo decide a aparência; o relatório mantém o que decide como um valor é lido: o formato
numérico dos cards de KPI (unidades, casas decimais), títulos que estavam ocultos (a não ser que o
layout dê um `title`), padrões de conteúdo do tema antigo, como rótulos "valor (percentual)" nos
donuts, e imagens do relatório que um visual mantido ainda usa (ícones num card). Quando o modelo
foi salvo sem tema base da Microsoft, o relatório mantém o seu, para os padrões do Power BI não
mudarem.
