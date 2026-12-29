# pbi-retrofit

**Aplica o modelo de um designer a relatórios Power BI existentes, na sua máquina.**
Cabeçalho, abas, barra de filtros, cartões de indicadores, contêineres e tema mudam. Consultas,
filtros, comportamento dos slicers e interações continuam iguais. Nada é enviado para fora.

[English](README.md) · [Roadmap](ROADMAP.pt-BR.md) · [Como contribuir](CONTRIBUTING.md) · [Arquitetura](ARCHITECTURE.md) · [Tags do modelo](docs/pt-BR/tags-do-modelo.md) · [Arquivo de layout](docs/pt-BR/layout.md)

---

## Por quê

Um designer entrega um padrão novo para os relatórios (o *modelo*). Você tem dezenas de
relatórios para adaptar. Fazer isso à mão no Power BI Desktop significa refazer cada página e
conferir de novo cada slicer, bookmark e interação.

O pbi-retrofit divide o trabalho em dois:

- um **motor genérico e determinístico**, que sabe levar um relatório para dentro de um modelo
  sem quebrá-lo;
- um **arquivo de layout** curto por relatório, com as decisões que só uma pessoa (ou um
  assistente de IA escolhido por você) pode tomar: quais slicers ficam na barra, quais gráficos
  dividem uma linha, o que sai.

## O que fica privado

- **Sem rede.** A ferramenta não tem nenhum código de rede; um teste falha se algum módulo
  importar `socket`, `urllib`, `http` ou `requests`.
- **Sem dados.** Só metadados são lidos (JSON do PBIR e TMDL). O cache de dados
  (`.pbi/cache.abf`) nunca é aberto nem copiado para a saída. DAX e M nunca são avaliados.
- **O original nunca é alterado.** A saída vai sempre para outra pasta.
- **Nada vai para o Git por acidente.** O `.gitignore` bloqueia `*.pbip`, `*.Report/`,
  `*.SemanticModel/`, inventários e arquivos de layout. Só os exemplos fictícios são permitidos.
- **IA é opcional.** Se quiser que um assistente rascunhe o layout, `inventory --anonymize` troca
  títulos, textos, URLs e nomes de campos por marcadores. O mapa de volta fica em
  `.retrofit/anon-map.json`, na sua máquina. O que você colar num assistente vai para o provedor
  dele: essa parte é escolha sua, não da ferramenta.

## Instalação

Python 3.10 ou mais novo. **No Windows**, ao lado do Power BI Desktop, siga o passo a passo do
[guia para Windows](docs/pt-BR/windows.md): Python sem permissão de administrador, comandos no
PowerShell, organização de pastas e as armadilhas (caminhos longos, OneDrive).

```bash
pipx install pbi-retrofit                # ou: uv tool install pbi-retrofit
pipx install "pbi-retrofit[validate]"    # com validação do layout e dos schemas oficiais do PBIR
```

O código mais recente, antes de uma versão: `pipx install git+https://github.com/edneyroberto/pbi-retrofit`.

A partir de um clone: `python -m venv .venv && .venv/bin/pip install -e ".[dev]"`.

## Começo rápido com os exemplos (5 minutos)

O repositório traz dois modelos fictícios (`examples/template-aurora`, cabeçalho escuro; e
`examples/template-boreal`, cabeçalho claro, 3 filtros, 1366 px de largura) e um relatório de
vendas no estilo antigo, com dados sintéticos (`examples/report-sales`). Troque `template-aurora`
por `template-boreal` abaixo para ver o mesmo relatório no outro visual. `examples/report-hub` é um
relatório desenhado à mão (páginas ocultas, pop-ups, tabelas empilhadas, grade de cards): experimente
`audit` e `inventory` nele.

```bash
cd examples
pbi-retrofit --lang pt inspect-template template-aurora        # 1. lê as tags do modelo
pbi-retrofit --lang pt inventory report-sales --layout meu.yaml # 2. descreve o relatório e rascunha o layout
pbi-retrofit --lang pt migrate --template template-aurora --report report-sales \
                               --layout sales-layout.yaml --out out/vendas   # 3-4. migra e valida
pbi-retrofit --lang pt preview out/vendas                       # 5. wireframe em out/vendas/preview.html
```

Abra `out/vendas/Sales.pbip` no Power BI Desktop. O `out/vendas/RETROFIT-REPORT.md` lista cada
mudança, cada decisão para revisar e o resultado da validação.

## Comece auditando: `audit`

Sem modelo e sem arquivo de layout: aponte para um relatório e ele lista o que está quebrado ou
provavelmente errado, sem alterar nada.

```bash
pbi-retrofit --lang pt audit ./MeuRelatorio     # --json para ferramentas, -o auditoria.txt para guardar
```

*Problemas* são referências quebradas (campos, links, bookmarks, imagens). *Avisos* são texto que
não cabe, cards que mostram o nome duas vezes, visuais que passam da borda da página, slicers ocultos
que ainda filtram, bookmarks que não apontam para nada, botões visíveis sem ação ou com a ação
desativada. *Observações* são bom saber antes de mexer: visuais cobertos por outros, páginas
desenhadas à mão, conteúdo que depende do tema, slicers independentes cujo campo está sincronizado
em outras páginas. O código de saída é 1 quando há problemas. Veja [auditoria](docs/pt-BR/auditoria.md).

## Com os seus relatórios

1. **Salve os dois projetos como PBIP no formato PBIR** (Power BI Desktop: *Arquivo > Salvar como
   > Projeto do Power BI*). Para relatórios antigos, veja [como converter relatórios legados](docs/pt-BR/windows.md#legacy-pbir).
2. **Marque o modelo uma vez.** No Power BI Desktop, escreva uma tag entre colchetes no *Texto
   alternativo* de cada componente (ou no nome de um grupo): `[header]`, `[title]`,
   `[tab-active]`, `[tab]`, `[filter-bar]`, `[slicer]`, `[kpi-bg]`, `[kpi-card]`, `[container]`…
   Veja as [tags do modelo](docs/pt-BR/tags-do-modelo.md). Elementos sem tag do cabeçalho e da
   barra de filtros (logos, linhas, fundos) são copiados como estão.
3. `pbi-retrofit --lang pt inspect-template ./MeuModelo` mostra o que encontrou e o que falta.
4. `pbi-retrofit --lang pt inventory ./MeuBI --layout layout.yaml` gera o `inventory.json` e um
   rascunho do layout. Cada visual ganha um apelido legível, como `chart-vendas-por-regiao`.
5. Revise o `layout.yaml` ([referência](docs/pt-BR/layout.md)) e rode o `migrate`.
6. Abra o resultado no Power BI Desktop e confira. A prévia é só um wireframe.

## Comandos

| Comando | O que faz |
| --- | --- |
| `inspect-template MODELO` | Lê as tags e gera o `template.manifest.json` |
| `inventory RELATORIO [--layout ARQ] [--anonymize]` | Descreve o relatório e rascunha o layout |
| `migrate --template --report --layout --out` | Aplica o modelo, gera o `RETROFIT-REPORT.md` e valida |
| `audit RELATORIO [--json] [-o ARQ]` | Aponta problemas sem alterar nada |
| `validate CAMINHO [--original] [--schemas]` | Referências (campos, recursos, links, bookmarks, interações) e, se quiser, os schemas oficiais |
| `preview CAMINHO [--page NOME]` | Wireframe em HTML das páginas |
| `transform NOME --report --out` | Roda uma transformação sozinha |
| `run receita.yaml` | Roda uma sequência de transformações |
| `list-transforms` | Lista as transformações, inclusive plugins |

Opções gerais: `--lang pt|en` (padrão: `PBI_RETROFIT_LANG`, `LANG` e, sem elas, o idioma do sistema), `--version`. `migrate` e `transform`
aceitam `--dry-run` e não substituem uma pasta de saída com arquivos sem `--force`.

**Schemas oficiais.** `validate --schemas PASTA` confere cada arquivo contra uma cópia local de
[microsoft/json-schemas](https://github.com/microsoft/json-schemas) (MIT). Clone uma vez; a
ferramenta não baixa nada.

## Transformações

| Nome | O que faz |
| --- | --- |
| `layout-migration` | Aplica o modelo de um designer a um relatório |
| `freeze-theme-colors` | Converte cores de tema em hexadecimal, para que a troca de tema não mude as cores |
| `freeze-theme-defaults` | Grava nos visuais os padrões de conteúdo do tema (estilo de rótulos, unidades), para que a troca de tema não mude o que eles mostram |
| `clean-orphan-bookmarks` | Remove bookmarks que apontam para páginas ou visuais que não existem mais |
| `ascii-file-names` | Tira acentos dos nomes de arquivos e pastas e ajusta os caminhos no `.pbip` e no `definition.pbir` |

Novas transformações são plugins Python registrados no grupo de entry points
`pbi_retrofit.transforms`. Veja o [CONTRIBUTING](CONTRIBUTING.md).

## Usando um assistente de IA

A ferramenta funciona completa sem IA. Se quiser ajuda para escrever o layout:

- **Claude** (Claude Code, Claude desktop com skills): [integrations/claude/SKILL.md](integrations/claude/SKILL.md)
- **Codex, Cursor e outros agentes de código**: [integrations/agents/AGENTS.md](integrations/agents/AGENTS.md)
- **Qualquer assistente de chat** (ChatGPT, Gemini, Copilot…): [integrations/generic/PROMPT.md](integrations/generic/PROMPT.md)

Todos seguem a mesma regra: o assistente escreve o layout, a ferramenta valida e executa.

## Limites

- Só PBIR. Relatórios no formato antigo (um único `report.json`) precisam ser salvos em PBIR antes.
- O modelo é lido de uma página: a primeira que tiver tags.
- Visuais personalizados são reposicionados e ganham título e fundo do modelo, mas a formatação
  interna deles não é convertida.
- A prévia é um wireframe, não a renderização real. Confira sempre no Power BI Desktop.

## Quem contribui

Obrigado a todos que ajudam o pbi-retrofit a crescer:

- [@VENKATESH7569](https://github.com/VENKATESH7569): checagens do `audit` para slicers sincronizados
  só em algumas páginas ([#23](https://github.com/edneyroberto/pbi-retrofit/pull/23)) e para botões sem ação ([#24](https://github.com/edneyroberto/pbi-retrofit/pull/24)).

Quer ajudar? Escolha um item do [roadmap](ROADMAP.pt-BR.md) e leia o [CONTRIBUTING](CONTRIBUTING.md).

## Licença

[MIT](LICENSE). Power BI é marca da Microsoft; este projeto não tem vínculo com a Microsoft.
