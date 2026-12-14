# Roadmap

[English](ROADMAP.md)

Para onde o pbi-retrofit vai e onde ajuda é bem-vinda. Os itens mudam conforme relatórios reais
ensinam algo; dentro de cada seção, a ordem é a ordem em que faríamos. Cada item tem a sua issue:
comente nela antes de começar, para duas pessoas não construírem a mesma coisa. Ideias que não estão
aqui são bem-vindas como [novas issues](https://github.com/edneyroberto/pbi-retrofit/issues/new/choose).

## Feito: 0.2.0 (no PyPI desde 08/12/2026)

Nela: `audit`, `body: keep` para páginas desenhadas à mão, o modelo Boreal, o exemplo desenhado à
mão `examples/report-hub`, conferência dos schemas oficiais de todos os exemplos no CI.

Checagens da versão:

- [x] Abrir `Hub.pbip` e `Boreal.pbip` no Power BI Desktop e passar o checklist do
      [CONTRIBUTING](CONTRIBUTING.md#before-a-release-open-in-power-bi-desktop) ([#1](https://github.com/edneyroberto/pbi-retrofit/issues/1)).
      O Desktop recusou o modelo do exemplo duas vezes (medida com o nome de uma coluna; nome de
      tabela sem aspas que o DAX lê como palavra reservada); o `validate` e os testes agora pegam os dois.
- [x] Publicar no PyPI, para `pipx install pbi-retrofit` funcionar ([#2](https://github.com/edneyroberto/pbi-retrofit/issues/2)).

## Próxima: 0.3, facilitar a primeira migração

- [x] **Guia para Windows.** O Power BI Desktop roda no Windows: passo a passo para instalar e
      rodar lá, com organização de pastas e receitas ([#3](https://github.com/edneyroberto/pbi-retrofit/issues/3)).
      [docs/pt-BR/windows.md](docs/pt-BR/windows.md); um job do CI roda os comandos dele no Windows.
      Ainda bem-vindo: alguém seguir o guia num Windows do zero, instalador incluído.
- [ ] **Restilizar corpos mantidos (opcional).** Com `body: keep`, cards, botões e formas ficam com
      o visual antigo. Um `restyle: true` opcional daria a eles as fontes, cores e cantos do
      modelo, mantendo as posições ([#4](https://github.com/edneyroberto/pbi-retrofit/issues/4)).
- [ ] **Rascunho de layout melhor.**
  - sugerir `lastUpdate` quando o cabeçalho antigo tem um card ou texto de "atualizado em" ([#5](https://github.com/edneyroberto/pbi-retrofit/issues/5));
  - reconhecer páginas que são traduções umas das outras (mesmos visuais, outro idioma) e
    sugerir `navigation: two-level` com um grupo por idioma ([#6](https://github.com/edneyroberto/pbi-retrofit/issues/6));
  - explicar cada decisão do rascunho (por que um visual saiu, por que a página foi mantida como
    desenhada) ([#7](https://github.com/edneyroberto/pbi-retrofit/issues/7)).
- [ ] **`convert` de uma vez só** para relatórios simples: rascunha o layout, migra e só para
      pedindo revisão quando o rascunho estiver em dúvida ([#8](https://github.com/edneyroberto/pbi-retrofit/issues/8)).
- [ ] **Calibrar tamanhos de texto** do `core/fit.py` com mais exportações do Power BI Desktop ([#9](https://github.com/edneyroberto/pbi-retrofit/issues/9)).

## Depois: 0.4 em diante

- [ ] **`theme-swap`**: trocar só o tema de um relatório (cores e padrões de conteúdo congelados
      antes), sem layout de modelo ([#10](https://github.com/edneyroberto/pbi-retrofit/issues/10)).
- [ ] **Servidor MCP local**, para um assistente de IA chamar `audit`, `inventory` e `migrate`
      como ferramentas, ainda sem nenhum acesso à rede ([#11](https://github.com/edneyroberto/pbi-retrofit/issues/11)).
- [ ] **Mais checagens no `audit`**: páginas ocultas que ninguém alcança, botões sem ação, visuais
      sem texto alternativo, texto com pouco contraste com o fundo, slicers sincronizados em umas
      páginas e não em outras ([#12](https://github.com/edneyroberto/pbi-retrofit/issues/12), [#13](https://github.com/edneyroberto/pbi-retrofit/issues/13), [#14](https://github.com/edneyroberto/pbi-retrofit/issues/14), [#15](https://github.com/edneyroberto/pbi-retrofit/issues/15), [#16](https://github.com/edneyroberto/pbi-retrofit/issues/16)).
- [ ] **Relatório de auditoria em HTML** para compartilhar com o time ([#17](https://github.com/edneyroberto/pbi-retrofit/issues/17)).
- [ ] **Modelos com vários layouts de página** (por exemplo um para painéis, outro para tabelas de
      detalhe), escolhidos por página no arquivo de layout ([#18](https://github.com/edneyroberto/pbi-retrofit/issues/18)).
- [ ] **Visuais personalizados**: converter a formatação dos mais comuns ([#19](https://github.com/edneyroberto/pbi-retrofit/issues/19)).
- [ ] **Relatórios no formato antigo** (um `report.json` só): guia ou conversor para PBIR ([#20](https://github.com/edneyroberto/pbi-retrofit/issues/20)).

## Boas primeiras contribuições

- Uma nova checagem do `audit`, com teste numa cópia de um exemplo ([auditoria](docs/pt-BR/auditoria.md)
  lista as atuais; `tests/test_audit.py` mostra como testar): [#12](https://github.com/edneyroberto/pbi-retrofit/issues/12), [#13](https://github.com/edneyroberto/pbi-retrofit/issues/13), [#14](https://github.com/edneyroberto/pbi-retrofit/issues/14), [#16](https://github.com/edneyroberto/pbi-retrofit/issues/16).
- Um terceiro modelo de exemplo com outra estrutura (por exemplo, abas à esquerda) ([#21](https://github.com/edneyroberto/pbi-retrofit/issues/21)).
- Mensagens e docs em outro idioma (`src/pbi_retrofit/i18n/`, `docs/`) ([#22](https://github.com/edneyroberto/pbi-retrofit/issues/22)).
- Uma estrutura de relatório real que a ferramenta trata mal, recriada com dados fictícios em
  `examples/report-hub` (veja o [CONTRIBUTING](CONTRIBUTING.md)). Nunca o relatório em si.

## O que não vamos fazer

- Ler ou enviar dados. A ferramenta trabalha só com metadados e nunca se conecta à rede.
- Publicar no serviço do Power BI. A saída é uma pasta PBIP que você abre e publica.
- Exigir IA. Assistentes podem ajudar a escrever o layout; a ferramenta roda sem eles.
