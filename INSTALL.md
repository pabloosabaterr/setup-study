# Installing setup-study

Only install it from [github.com/pabloosabaterr/setup-study](https://github.com/pabloosabaterr/setup-study). It is plain Markdown and Python scripts: it never ships binaries.

## 1. The skill

In Claude Code, as **two separate prompts**:

```
/plugin marketplace add pabloosabaterr/setup-study
```
```
/plugin install setup-study@setup-study
```

Manual alternative: copy `plugins/setup-study/skills/setup-study/` to `~/.claude/skills/setup-study/` (Windows: `%USERPROFILE%\.claude\skills\setup-study\`).

## 2. What it needs on your machine

| | macOS | Linux | Windows |
|---|---|---|---|
| LaTeX with `latexmk` | [MacTeX](https://tug.org/mactex/) | TeX Live (`texlive-full`, or `texlive-latex-extra` + `texlive-pictures` + `latexmk`) | [TeX Live](https://tug.org/texlive/windows.html), or MiKTeX + [Strawberry Perl](https://strawberryperl.com/) |
| Python 3.12–3.14 | `brew install python@3.13` | your package manager | [python.org](https://www.python.org/downloads/windows/) (it installs the `py` launcher) |

Everything else (markitdown, pdfminer, pypdfium2, Pillow) is installed by the scripts on the first run, in their own virtual environment:

- macOS / Linux: `~/.local/share/markitdown-venv`
- Windows: `%LOCALAPPDATA%\setup-study\venv`

## Other agents (untested)

1. Clone the repo: `git clone https://github.com/pabloosabaterr/setup-study`.
2. Point your agent at it: add one line to its instructions file (`AGENTS.md`, `GEMINI.md`, rules…, global or in the subject folder) saying "to prepare an exam, follow `<clone>/plugins/setup-study/skills/setup-study/SKILL.md`", or open the repo and it reads `AGENTS.md`.
3. The agent must be able to run shell commands; scanned exams and diagrams need a model with vision.
4. The requirements in section 2 still apply. Summary quality depends on the model.

## 3. Check it works

In a subject folder with a few slide PDFs and an `exams/` folder, run `/setup-study check`. It creates the venv, converts the files and reports what is pending, without writing summaries or exams. Then run `/setup-study`.

## Known problems

| Symptom | Cause and fix |
|---|---|
| `setup-study needs Python 3.12-3.14` | Only Python 3.15 is installed, and onnxruntime (needed by markitdown) has no build for it yet. Install 3.13 next to it; the scripts find it. |
| `latexmk not found` | No LaTeX distribution, or it is not on `PATH`. Open a new terminal after installing. |
| latexmk fails at once on Windows with MiKTeX | latexmk is a Perl script: install Strawberry Perl, or use TeX Live, which includes Perl. |
| `! LaTeX Error: File 'tcolorbox.sty' not found` (or `adjustbox`, `pgfplots`) | Minimal LaTeX install. MiKTeX installs missing packages on the fly if allowed; on Linux install `texlive-latex-extra` and `texlive-pictures`. |
| First run is slow | It is creating the venv and downloading packages (once). |

## Uninstall

`/plugin uninstall setup-study@setup-study` (or delete `~/.claude/skills/setup-study/`), then delete the venv folder above. Your subject folders keep their `pdf/`; delete their hidden `.study/` folder if you do not want to run it again.
