# pbi-retrofit on Windows

[Português](../pt-BR/windows.md)

Power BI Desktop runs on Windows, so this is where most people use pbi-retrofit. This page takes you
from a computer without Python to a migrated report, in PowerShell. No administrator rights are
needed. Every command on this page runs in CI on a Windows machine, from a folder whose name has a
space and an accent.

## 1. Install Python (once)

1. Download the installer from [python.org/downloads](https://www.python.org/downloads/windows/)
   (3.10 or newer).
2. In the first screen, tick **Add python.exe to PATH** and choose **Install Now**. It installs for
   your user only, without administrator rights.
3. Open **PowerShell** (Start menu, type *PowerShell*) and check:

```powershell
py --version
```

Prefer the python.org installer to the Microsoft Store version: with the Store version, programs
installed by `pip` are often not found. If your company blocks the installer, ask IT for Python 3.10+;
`winget install Python.Python.3.12` also works where `winget` is allowed.

## 2. Install pbi-retrofit (once)

```powershell
py -m pip install --user pipx
py -m pipx ensurepath
```

**Close PowerShell and open it again** (so it sees the new PATH), then:

```powershell
pipx install pbi-retrofit
pbi-retrofit --version
```

Later, to update: `pipx upgrade pbi-retrofit`. To also check layout files and the official PBIR
schemas: `pipx install "pbi-retrofit[validate]"`.

**"pbi-retrofit is not recognized"?** Open a new PowerShell window. If it still fails, every command
on this page also works as `py -m pbi_retrofit ...` after `py -m pip install --user pbi-retrofit`.

Messages follow the language of Windows. To choose: `pbi-retrofit --lang pt ...` or `--lang en`.

## 3. Try the examples (5 minutes)

The examples are not in the package: download them from GitHub. On the
[repository page](https://github.com/edneyroberto/pbi-retrofit), click **Code > Download ZIP** and
extract it, for example to `C:\pbi`. Then:

```powershell
cd C:\pbi\pbi-retrofit-main\examples
pbi-retrofit inspect-template template-aurora
pbi-retrofit inventory report-sales --layout my-layout.yaml
pbi-retrofit migrate --template template-aurora --report report-sales `
    --layout sales-layout.yaml --out out\sales
pbi-retrofit preview out\sales
start out\sales\preview.html
```

The backtick `` ` `` at the end of a line continues the command on the next line (in Linux and macOS
shells it is `\`). Now open `out\sales\Sales.pbip` in Power BI Desktop; `out\sales\RETROFIT-REPORT.md`
lists every change. Swap `template-aurora` for `template-boreal` to see the other design.

## 4. Your own reports

A folder layout that keeps things apart (short path, outside OneDrive, see below):

```text
C:\pbi\
  templates\Aurora\          the designer's template (Aurora.pbip and its folders)
  reports\Sales\             the original report: never changed
  work\Sales\                layout.yaml, recipe.yaml, inventory.json
  out\Sales-aurora\          the result, opened in Power BI Desktop
```

1. Save the template and the report as **PBIP with the PBIR format** (Power BI Desktop: *File > Save
   as > Power BI project*, with the PBIR preview feature on) into those folders.
2. Describe the report and draft its layout:

```powershell
cd C:\pbi\work\Sales
pbi-retrofit inventory C:\pbi\reports\Sales --layout layout.yaml
```

3. Review `layout.yaml` (see [the layout file](layout.md)) and write a `recipe.yaml` next to it.
   Paths are relative to the recipe; use `/` or single quotes in YAML (a `\` inside double quotes is
   an escape):

```yaml
template: ../../templates/Aurora
report: ../../reports/Sales
out: ../../out/Sales-aurora
steps:
  - clean-orphan-bookmarks
  - layout-migration: { layout: layout.yaml }
  - ascii-file-names
```

4. Run it, change `layout.yaml`, run it again (`--force` replaces the previous result):

```powershell
pbi-retrofit run C:\pbi\work\Sales\recipe.yaml --force
```

Before migrating, `pbi-retrofit audit C:\pbi\reports\Sales` points out problems in the original
without changing anything.

## Windows pitfalls

- **Long paths.** Windows limits a path to 260 characters, and a PBIR project already uses about
  115 inside its own folder (`Sales.Report\definition\pages\...\visuals\...\visual.json`). Keep the
  base folder short, such as `C:\pbi`, and report names reasonable. Errors such as *No such file or
  directory* on a file that exists usually mean the path is too long. With administrator rights you
  can lift the limit: search for *Enable Win32 long paths* in the Group Policy editor, or see
  Microsoft's page on *Maximum Path Length Limitation*.
- **OneDrive.** A folder that OneDrive syncs may lock or rename files while pbi-retrofit writes
  them. Work in a local folder and copy the result afterwards.
- **Close the result in Power BI Desktop before running again.** Desktop keeps the files open, and
  `--force` cannot replace an output folder that is in use.
- **Accents in names.** The `ascii-file-names` step (and `migrate` by default) writes file and folder
  names without accents, which avoids trouble with other tools; display names inside the report
  keep their accents. Use `--keep-accents` with `migrate` to keep them in file names too.
