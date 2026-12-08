# Roadmap

[English](ROADMAP.md)

Para onde o pbi-retrofit vai e onde ajuda é bem-vinda. Os itens mudam conforme relatórios reais
ensinam algo; dentro de cada seção, a ordem é a ordem em que faríamos. Para pegar um item, abra uma
issue (ou comente na que já existe), para duas pessoas não construírem a mesma coisa.

## Agora: 0.2 (não lançada)

Pronto: `audit`, `body: keep` para páginas desenhadas à mão, o modelo Boreal, o exemplo desenhado à
mão `examples/report-hub`, conferência dos schemas oficiais de todos os exemplos no CI.

Antes de marcar a 0.2.0:

- [ ] Abrir `Hub.pbip` e `Boreal.pbip` no Power BI Desktop e passar o checklist do
      [CONTRIBUTING](CONTRIBUTING.md#before-a-release-open-in-power-bi-desktop).
- [ ] Publicar no PyPI, para `pipx install pbi-retrofit` funcionar (hoje: instalação pelo GitHub).

## Próxima: 0.3, facilitar a primeira migração

- [ ] **Guia para Windows.** O Power BI Desktop roda no Windows: passo a passo para instalar e
      rodar lá, com organização de pastas e receitas.
- [ ] **Restilizar corpos mantidos (opcional).** Com `body: keep`, cards, botões e formas ficam com
      o visual antigo. Um `restyle: true` opcional daria a eles as fontes, cores e cantos do
      modelo, mantendo as posições.
- [ ] **Rascunho de layout melhor.**
  - sugerir `lastUpdate` quando o cabeçalho antigo tem um card ou texto de "atualizado em";
  - reconhecer páginas que são traduções umas das outras (mesmos visuais, outro idioma) e
    sugerir `navigation: two-level` com um grupo por idioma;
  - explicar cada decisão do rascunho (por que um visual saiu, por que a página foi mantida como
    desenhada).
- [ ] **`convert` de uma vez só** para relatórios simples: rascunha o layout, migra e só para
      pedindo revisão quando o rascunho estiver em dúvida.
- [ ] **Calibrar tamanhos de texto** do `core/fit.py` com mais exportações do Power BI Desktop.

## Depois: 0.4 em diante

- [ ] **`theme-swap`**: trocar só o tema de um relatório (cores e padrões de conteúdo congelados
      antes), sem layout de modelo.
- [ ] **Servidor MCP local**, para um assistente de IA chamar `audit`, `inventory` e `migrate`
      como ferramentas, ainda sem nenhum acesso à rede.
- [ ] **Mais checagens no `audit`**: páginas ocultas que ninguém alcança, botões sem ação, visuais
      sem texto alternativo, texto com pouco contraste com o fundo, slicers sincronizados em umas
      páginas e não em outras.
- [ ] **Relatório de auditoria em HTML** para compartilhar com o time.
- [ ] **Modelos com vários layouts de página** (por exemplo um para painéis, outro para tabelas de
      detalhe), escolhidos por página no arquivo de layout.
- [ ] **Visuais personalizados**: converter a formatação dos mais comuns.
- [ ] **Relatórios no formato antigo** (um `report.json` só): guia ou conversor para PBIR.

## Boas primeiras contribuições

- Uma nova checagem do `audit`, com teste numa cópia de um exemplo ([auditoria](docs/pt-BR/auditoria.md)
  lista as atuais; `tests/test_audit.py` mostra como testar).
- Um terceiro modelo de exemplo com outra estrutura (por exemplo, abas à esquerda).
- Mensagens e docs em outro idioma (`src/pbi_retrofit/i18n/`, `docs/`).
- Uma estrutura de relatório real que a ferramenta trata mal, recriada com dados fictícios em
  `examples/report-hub` (veja o [CONTRIBUTING](CONTRIBUTING.md)). Nunca o relatório em si.

## O que não vamos fazer

- Ler ou enviar dados. A ferramenta trabalha só com metadados e nunca se conecta à rede.
- Publicar no serviço do Power BI. A saída é uma pasta PBIP que você abre e publica.
- Exigir IA. Assistentes podem ajudar a escrever o layout; a ferramenta roda sem eles.
