# Tags do modelo

O pbi-retrofit não conhece nenhum modelo de antemão. Você diz qual elemento é qual escrevendo
uma **tag entre colchetes**:

- num visual (caixa de texto, botão, forma, slicer, cartão, gráfico, tabela): *Formatar > Geral
  > Texto alternativo*, por exemplo `[kpi-card]`;
- num grupo: o nome dele no painel *Seleção*, por exemplo `Cabeçalho [header]`.

O modelo é lido de **uma página**: a primeira que tiver tags. Rode
`pbi-retrofit --lang pt inspect-template ./MeuModelo` para ver o que foi encontrado.

## Tags

| Tag | Elemento | Obrigatória | O que o motor faz |
| --- | --- | --- | --- |
| `[header]` | grupo do cabeçalho | sim | copiado para todas as páginas com os filhos sem tag (logo, linhas, fundo) |
| `[title]` | caixa de texto no cabeçalho | sim | recebe o título do relatório (`report.title` no layout); mantém a fonte |
| `[tab-active]` | botão de página, estado ativo | sim¹ | uma cópia por aba, com link de página; usado na página atual |
| `[tab]` | botão de página, estado inativo | sim¹ | o mesmo, para as outras páginas. Marque todas as abas de exemplo: elas são substituídas, não copiadas |
| `[filter-bar]` | grupo da barra de filtros | sim | copiado com os filhos sem tag (fundo, separadores) |
| `[slicer]` | slicer de lista na barra | sim | a formatação vai para os slicers do relatório; a posição dele e dos outros `[slicer]` define a área dos slicers |
| `[slicer-date]` | slicer de data | não | posição e formatação do filtro "da direita" (`filters.right`), em geral um período |
| `[slicer-date-label]` | caixa de texto acima do slicer de data | não | recebe o rótulo do filtro da direita |
| `[more-filters]` | botão "mais filtros" | não | abre o painel de filtros extras (os bookmarks são criados) |
| `[less-filters]` | botão "menos filtros" | não | fecha o painel; se faltar, o `[more-filters]` é reaproveitado |
| `[more-filters-panel]` | grupo dos filtros extras | não | painel escondido; cresce para caber os slicers extras. Um `[slicer]` dentro dele é o exemplo desses slicers |
| `[apply-filters]` | botão "aplicar todos os slicers" | não | copiado como está |
| `[note]` | caixa de texto na barra de filtros | não | recebe `report.note` ou o `note` da página |
| `[last-update]` | caixa de texto na barra de filtros | não | recebe a "última atualização" de `report.lastUpdate` |
| `[kpi-bg]` | forma de fundo de um cartão | sim | uma por indicador; o espaço entre dois `[kpi-bg]` lado a lado é o espaçamento do grid |
| `[kpi-card]` | cartão (antigo ou novo) | sim | um por valor de indicador, sobre o fundo, com o mesmo recuo |
| `[container]` | fundo de gráficos e tabelas (forma ou grupo) | sim | um por gráfico ou tabela; grupos são copiados com as decorações |
| `[chart]` | gráfico de exemplo dentro de um contêiner | não | estilo de eixos, rótulos e legenda, fundo, borda e título vão para os gráficos; o recuo dentro do contêiner é reaproveitado |
| `[table]` | tabela de exemplo dentro de um contêiner | não | estilo de cabeçalho, valores, grade e totais vai para tabelas e matrizes |
| `[table-note]` | caixa de texto abaixo da tabela de exemplo | não | copiada abaixo de cada tabela (desligue por tabela com `note: false`) |
| `[drop]` | qualquer elemento | não | nunca é copiado (textos de exemplo, instruções do designer) |

¹ Pelo menos uma entre `[tab-active]` e `[tab]`.

## Grid

O motor lê o grid do modelo:

- **largura da página**: a largura da página do modelo;
- **margem**: o menor x entre os `[container]` e `[kpi-bg]`;
- **espaçamento**: o espaço horizontal entre dois `[kpi-bg]` lado a lado;
- **topo do conteúdo**: o topo do primeiro `[kpi-bg]` ou `[container]`.

Um visual que ocupa a fração `f` de uma linha tem largura `f × (largura útil + espaçamento) −
espaçamento`, com `largura útil = largura da página − 2 × margem`. Margem e espaçamento podem ser
trocados no layout (`grid:`).

## Bom saber

- **Estado de exemplo é ignorado.** Uma seleção salva num slicer de exemplo, ou uma data inicial
  fixa no slicer de data de exemplo, nunca é copiada. O `inspect-template` avisa.
- **Deixe espaço para o texto.** O Power BI mostra uma barra de rolagem e corta o texto quando a
  caixa de texto é mais baixa do que a fonte pede (cerca de 34px para 9pt, 38px para 11pt, 50px
  para 18pt numa linha). Um card novo que mostra o título do visual e também o próprio rótulo
  empurra o valor para fora: desligue um dos dois. O `inspect-template` avisa nos dois casos, e o
  `migrate` avisa quando as palavras do relatório (um título longo, por exemplo) não cabem mais
  na caixa do modelo.
- **Cores do tema.** O tema do modelo substitui o do relatório. Antes disso, as cores do
  relatório que apontam para o tema antigo viram hexadecimal, para não mudarem.
- **Links em botões decorativos** que apontam para páginas ou bookmarks do modelo são removidos.
- **Imagens** do cabeçalho (logos) vêm dos `StaticResources` do modelo, que substituem os do
  relatório. Os pacotes de visuais personalizados do relatório são mantidos.
- Dois modelos completos e marcados estão em `examples/template-aurora` e `examples/template-boreal`.
