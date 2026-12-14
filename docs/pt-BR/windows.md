# pbi-retrofit no Windows

[English](../en/windows.md)

O Power BI Desktop roda no Windows, então é lá que a maioria das pessoas usa o pbi-retrofit. Esta
página leva você de um computador sem Python até um relatório migrado, no PowerShell. Não precisa de
permissão de administrador. Todos os comandos desta página rodam no CI numa máquina Windows, a partir
de uma pasta com espaço e acento no nome.

## 1. Instale o Python (uma vez)

1. Baixe o instalador em [python.org/downloads](https://www.python.org/downloads/windows/)
   (3.10 ou mais novo).
2. Na primeira tela, marque **Add python.exe to PATH** e escolha **Install Now**. Ele instala só
   para o seu usuário, sem permissão de administrador.
3. Abra o **PowerShell** (menu Iniciar, digite *PowerShell*) e confira:

```powershell
py --version
```

Prefira o instalador do python.org à versão da Microsoft Store: com a da Store, os programas
instalados pelo `pip` muitas vezes não são encontrados. Se a empresa bloqueia o instalador, peça o
Python 3.10+ à TI; `winget install Python.Python.3.12` também funciona onde o `winget` é liberado.

## 2. Instale o pbi-retrofit (uma vez)

```powershell
py -m pip install --user pipx
py -m pipx ensurepath
```

**Feche o PowerShell e abra de novo** (para ele enxergar o novo PATH) e então:

```powershell
pipx install pbi-retrofit
pbi-retrofit --version
```

Para atualizar depois: `pipx upgrade pbi-retrofit`. Para checar também o layout e os schemas
oficiais do PBIR: `pipx install "pbi-retrofit[validate]"`.

**"pbi-retrofit não é reconhecido"?** Abra uma nova janela do PowerShell. Se ainda falhar, todos os
comandos desta página também funcionam como `py -m pbi_retrofit ...` depois de
`py -m pip install --user pbi-retrofit`.

As mensagens seguem o idioma do Windows. Para escolher: `pbi-retrofit --lang pt ...` ou `--lang en`.

## 3. Teste com os exemplos (5 minutos)

Os exemplos não vêm no pacote: baixe-os do GitHub. Na
[página do repositório](https://github.com/edneyroberto/pbi-retrofit), clique em **Code > Download
ZIP** e extraia, por exemplo, em `C:\pbi`. Depois:

```powershell
cd C:\pbi\pbi-retrofit-main\examples
pbi-retrofit inspect-template template-aurora
pbi-retrofit inventory report-sales --layout my-layout.yaml
pbi-retrofit migrate --template template-aurora --report report-sales `
    --layout sales-layout.yaml --out out\sales
pbi-retrofit preview out\sales
start out\sales\preview.html
```

A crase `` ` `` no fim da linha continua o comando na linha de baixo (nos terminais do Linux e do
macOS é a `\`). Agora abra `out\sales\Sales.pbip` no Power BI Desktop; o `out\sales\RETROFIT-REPORT.md`
lista cada mudança. Troque `template-aurora` por `template-boreal` para ver o outro design.

## 4. Com os seus relatórios

Uma organização de pastas que separa cada coisa (caminho curto, fora do OneDrive, veja abaixo):

```text
C:\pbi\
  modelos\Aurora\            o template do designer (Aurora.pbip e as pastas dele)
  relatorios\Vendas\         o relatório original: nunca é alterado
  trabalho\Vendas\           layout.yaml, recipe.yaml, inventory.json
  saida\Vendas-aurora\       o resultado, que você abre no Power BI Desktop
```

1. Salve o template e o relatório como **PBIP no formato PBIR** (Power BI Desktop: *Arquivo >
   Salvar como > Projeto do Power BI*, com o recurso em versão prévia PBIR ligado) nessas pastas.
2. Descreva o relatório e gere o rascunho do layout:

```powershell
cd C:\pbi\trabalho\Vendas
pbi-retrofit inventory C:\pbi\relatorios\Vendas --layout layout.yaml
```

3. Revise o `layout.yaml` (veja [o arquivo de layout](layout.md)) e escreva um `recipe.yaml` ao lado
   dele. Os caminhos são relativos à receita; use `/` ou aspas simples no YAML (uma `\` entre aspas
   duplas é um escape):

```yaml
template: ../../modelos/Aurora
report: ../../relatorios/Vendas
out: ../../saida/Vendas-aurora
steps:
  - clean-orphan-bookmarks
  - layout-migration: { layout: layout.yaml }
  - ascii-file-names
```

4. Rode, ajuste o `layout.yaml`, rode de novo (o `--force` substitui o resultado anterior):

```powershell
pbi-retrofit run C:\pbi\trabalho\Vendas\recipe.yaml --force
```

Antes de migrar, `pbi-retrofit audit C:\pbi\relatorios\Vendas` aponta problemas no original sem
alterar nada.

## Armadilhas do Windows

- **Caminhos longos.** O Windows limita um caminho a 260 caracteres, e um projeto PBIR já usa cerca
  de 115 dentro da própria pasta (`Vendas.Report\definition\pages\...\visuals\...\visual.json`).
  Mantenha a pasta base curta, como `C:\pbi`, e nomes de relatório razoáveis. Erros como *No such
  file or directory* num arquivo que existe costumam ser caminho longo demais. Com permissão de
  administrador dá para tirar o limite: procure *Habilitar caminhos longos do Win32* no Editor de
  Política de Grupo, ou a página da Microsoft sobre *Maximum Path Length Limitation*.
- **OneDrive.** Uma pasta sincronizada pelo OneDrive pode travar ou renomear arquivos enquanto o
  pbi-retrofit grava. Trabalhe numa pasta local e copie o resultado depois.
- **Feche o resultado no Power BI Desktop antes de rodar de novo.** O Desktop mantém os arquivos
  abertos, e o `--force` não consegue substituir uma pasta de saída em uso.
- **Acentos nos nomes.** A etapa `ascii-file-names` (e o `migrate`, por padrão) grava nomes de
  arquivos e pastas sem acento, o que evita problemas com outras ferramentas; os nomes exibidos
  dentro do relatório mantêm os acentos. Use `--keep-accents` no `migrate` para mantê-los também
  nos nomes de arquivo.
