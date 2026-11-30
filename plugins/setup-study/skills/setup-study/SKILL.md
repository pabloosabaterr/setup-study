---
name: setup-study
description: Build study material for a university subject from PDFs. Converts topic slides with markitdown, dedups what slide transitions repeat, renders every slide and exam page to images, converts a folder of past exams, builds a question bank, and writes in LaTeX (compiled with pdflatex) one complete summary per topic (reusing the slides' own diagrams) plus a mega exam with a separate solutions file, and a STUDY.md map of everything for later agents. Incremental on re-runs. Use when the user runs /setup-study, asks to prepare an exam or study material for a subject ("prepare the exam for X", "make summaries and a mock exam", "prepara el examen de X"), or drops topic PDFs and a past-exams folder into a subject directory.
argument-hint: "[check] | scope and language in words, e.g. lectures 1-6 in Spanish"
---

# setup-study

Paths below like `<skill_dir>/scripts/…` and `templates/…` are relative to this skill's base directory (shown when the skill loads); pass absolute paths to subagents.

**Scripts (macOS, Linux, Windows).** All are Python: run them as `python <skill_dir>/scripts/<x>.py …` (on Windows `py` if `python` is not on PATH). They create their own venv on first use (markitdown, pdfminer, pypdfium2, Pillow) and switch to it, so no other tool is needed except a LaTeX distribution with `latexmk` (Perl: included in TeX Live; with MiKTeX install Strawberry Perl). Use them instead of doing the same work by hand or reading logs and files: they print short reports.

| script | does |
|---|---|
| `prepare.py <subject> <exams> [topics]` | convert, dedup, render pages (step 2) |
| `build.py <file.tex>… [--pages 3,7-9 \| --figs]` | compile into `pdf/`, clean aux files, print only errors, undefined refs, overfull boxes and pages; with `--pages`/`--figs`, PNG sheets of those pages to Read |
| `check.py <subject> [--fix-layout]` | missing summaries/key files/PDFs/bank sections, PDFs or aux files inside `latex/`, exam vs solutions mismatches per part, questions that ask to draw without a drawing in their solution |
| `bank.py stats\|move\|remove\|sort-patterns <bank.md> …` | entries per section; move entries by tag or regex (e.g. from "Out of scope" into a topic); remove a changed exam's entries; sort the Patterns tables by count |
| `pages.py figsheet\|render <pdf> <prefix> [--pages …]` | PNG sheets of pages, to check crops and drawings |
| `migrate.py <subject> <exams>` | move a folder made before 0.7 to the `.study/` layout |

The user puts the topic PDFs (slides, lab handouts) loose in the subject directory or in a folder they name, and past exams in a subfolder (optionally with per-year subfolders, photos allowed). You convert everything to text and page images, ask which topics are on the exam and which language to write in, build a question bank, produce the LaTeX, and leave a `STUDY.md` that explains the whole folder.

**Arguments.** `check` → read-only status, nothing is converted, written or compiled: run `prepare.py <subject> <exams> [topics] --dry-run` (sources new or changed since the last run), `check.py <subject>` and `bank.py stats .study/question_bank.md`, and report in a few lines: the scope in `study.json`, what is pending, the problems found, and that `/setup-study` applies the pending work. Any other text ("lectures 1 to 6, in Spanish", "I added lectures 21 and 22") is input for steps 3 and 9.

**If `.study/STUDY.md` already exists in the subject directory, read it first**: it is the map of this subject (sources, scope, where each kind of information lives, known gaps). Do not ask the user to explain the structure again.

**Output language:** asked in step 3 and stored as `output_language` in `study.json`. All generated documents (summaries, explanations, solutions, section headings, `STUDY.md`) use it. If it is not English, keep technical terms in English as the course uses them (throughput, timeout, sliding window…). Mega exam *questions* go in the language of the real exam. Talk to the user in the language they write to you in. If the user dismisses the question, use the language of the slides and say so.

## Layout

The student only sees their inputs and `pdf/`. Everything else lives in the hidden work folder `.study/` (a dot folder: hidden on macOS/Linux; `prepare.py` also sets the hidden attribute on Windows). Never create files at the top of the subject folder.

```
<subject>/
  *.pdf  or <topics_dir>/    topic slides / lab handouts (input, untouched)
  <exams>/                   past exams (input, untouched: no md/clean/pages inside)
  pdf/                       what the student opens: summaries/<name>.pdf,
                             mega_exam.pdf, mega_exam_solutions.pdf
  .study/                    work folder (hidden)
    STUDY.md                 map of the folder for agents (step 8)
    study.json               config: scope, exam info (you write it)
    question_bank.md bank/   step 4
    md/ dedup/               converted topics (raw / deduplicated text)
    pages/<topic>/           slides.pdf (link to the source) + p-NN.png per PDF page
                             + index.txt (which pages have figures)
    exams/md/ exams/clean/   converted exams
    exams/pages/<exam>/      p-NN.png per exam page (scans, colour-marked answers)
    _review.txt _changes.txt written by prepare.py
    latex/                   sources only (no PDFs, no aux files)
      summaries/<name>.tex     one per in-scope topic/lab (topic03.tex, lab02.tex…), each compiles alone
      summaries/<name>_key.md  compact key points of each, for writing the mega exam
      mega_exam.tex            only the exam (+ formula sheet at the end); each part numbered from 1
      mega_exam_solutions.tex  solutions, same parts and numbering
```

**Paths in the rest of this file** (`study.json`, `dedup/…`, `pages/…`, `latex/…`, `question_bank.md`, `exams/clean/…`) **are relative to `.study/`**; `pdf/…` is `<subject>/pdf/…`. Paths written inside `study.json` and `STUDY.md` are relative to `.study/` too.

**PDFs never go next to the sources.** Compile with `build.py`: it puts the PDF of `latex/<dir>/x.tex` in `pdf/<dir>/x.pdf` (`latexmk -outdir=… -auxdir=.` underneath) and removes the aux files. Relative paths inside the `.tex` (`\slidefig{../../pages/…}`) still resolve from the `.tex` folder. 

`<topic>` in `pages/` is the source file name with every character outside `[A-Za-z0-9._-]` replaced by `_`, so LaTeX can use the path.

Every `.tex` starts from `templates/preamble.tex`. Adapt two lines: the `babel` option (see the comment above it) to the document's language, and `\qname` ("Question", "Pregunta", "Questão"…) to the language of the questions. The preamble already loads `listings` (code), `graphicx`/`adjustbox`, TikZ/pgfplots, defines `\slidefig` (a cropped figure from the original slides, see step 5) and the `gantt` environment with `\gaxis`, `\grow`, `\gcpu`, `\gio`, `\gmark` for timelines (usage in the comment above it).

**Pictures: the slides' own first, then draw what is asked.** In summaries, the slides' figures (`\slidefig`) come first: when a slide already shows the diagram, timeline, layout or exchange, include it instead of redrawing it. Draw in TikZ only what the slides do not show and is clearly easier to see than to read, or where the original is unreadable; the agent decides when that is needed, it is not a quota. In exam solutions, a question or worked example that asks to draw or trace something specific to its data (a scheduling timeline or Gantt chart, disk-head movement, a state diagram, a directory tree, a disk or memory layout, a journal write sequence, a protocol exchange) gets that drawing in TikZ, not only a description in prose, because no slide has it with those numbers; a generic picture (the topology of a protocol, an architecture) can still be a `\slidefig`. Timelines use the `gantt` macros; the rest plain TikZ. Check every drawing by rendering its page to PNG.

Never merge everything into one `.tex` with parts (exam / per topic / solutions). Summaries are separate files and the mega exam is only an exam.

## 1. Locate inputs and config

- Topics: loose PDF/PPTX/DOCX in the working directory, unless the user names another folder (or there is one obvious folder of slides, e.g. `lectures`, `slides`, `teoria`).
- Exams: the folder the user names; otherwise a subfolder like `tests`, `examenes`, `exams`, `parciales`. Ask only if there are several candidates or none.
- If `.study/study.json` exists, this is a **re-run**: load it (and `.study/STUDY.md`) and follow the incremental rules in step 9. If `study.json` is at the top of the subject folder instead, it was made by a version before 0.7: migrate it first (step 9).

## 2. Convert, dedup and render pages

```bash
python <skill_dir>/scripts/prepare.py <subject_dir> <exams_dir> [topics_dir]
```

The first run creates the venv (`~/.local/share/markitdown-venv`, on Windows `%LOCALAPPDATA%\setup-study\venv`) with Python 3.12–3.14 (3.15 lacks onnxruntime). It only converts or renders sources that are new or newer than their output, lists conversions in `_changes.txt` and prints a short report (changes, files to read by hand).
- `dedup/<topic>.txt`: no blank lines, bullets, page numbers, table separators or repeated lines, so the copies left by slide transitions disappear. A line `=== p N ===` marks where PDF page N starts (pages that only repeat earlier text have no marker), so the text tells you which page each thing is on.
- `pages/<topic>/index.txt`: one line per page with its words, images and vector shapes, and `FIG` on the pages that have more images or drawing than the slide template, i.e. probably a diagram, table or figure. Its second line lists the FIG pages. Look at the page images of those pages (and of pages whose text looks garbled), not of every page: each image costs far more than the text of the same slide.
- `pages/<topic>/p-NN.png` (80 dpi) and `exams/pages/<exam>/p-NN.png` (100 dpi): one image per PDF page (rendered with pypdfium2). Use these with the Read tool to look at pages: the Read tool cannot always open PDFs, but it always reads PNGs. Read only the pages you need. `pages/<topic>/slides.pdf` is a link to the source (a copy on Windows without symlink rights).
- `exams/clean/`: path flattened (`201415/teste01.pdf` → `201415_teste01.md`), without blank lines, name/student-number headers, runs of whitespace, or header lines that repeat in most exams.
- `_review.txt`: photos and text-less (scanned) PDFs. Read their page images and transcribe what matters. Do not skip them.

markitdown 0.1.x extracts by columns: diagram labels get glued to neighbouring lines or scattered as loose words (e.g. "Session Layer a medium, which might…"). They are not real text: look at the page image instead. If dedup ate something meaningful (table rows or formulas that repeat on purpose), check the raw `md/` file.

## 3. Ask scope and language

List the detected sources with the title taken from the first lines of each `dedup/` file, grouped by **kind**, and never number different kinds in one sequence:

| kind | what | id | file name |
|------|------|----|-----------|
| `topic` | lectures, theory slides (the default) | `T03` | `topic03` |
| `lab` | lab / practical handouts | `L02` | `lab02` |
| `problems` | problem sets, exercise sheets | `P01` | `problems01` |

Tell the kind from the file name and the first page (`Lab-02.pdf`, "Practical 2", "Problem set 1", "Folha de exercícios"…). Within a kind, use the number the source itself has (`Lab-00.pdf` → `L00`, "Lecture 7" → `T07`); if it has none, number in `sort -V` order from 01. The id names the bank section, the mega exam tags and the summary files, so a lab is never "topic 19". Also look in the slides (usually the first and last topics) for the exam date, format, duration and scope, and note which language the slides and exams use.

Then ask the user, in a single AskUserQuestion call with two questions (skip any they already answered in the invocation, e.g. "topics 1 to 6, in English", or a pasted announcement with the syllabus). Phrase the questions and options in the user's language:
1. **Which topics are in scope.** Options like "All (T01–T12, L00–L05)" and the scope the slides announce if there is one (e.g. "T01–T06 and labs 0–3, as stated in lecture 11"). They can type a range in Other. Partial topics ("first 8 slides of lecture 13") are allowed: cut the dedup file to that part (e.g. `dedup/<topic>_partial.txt`) and point `file` to it.
2. **Which language for the documents.** Options: the course language, the user's own language if different (with technical terms kept in English), and English if neither is. Put the course language first and mark it (Recommended).

Write `study.json`:
```json
{
  "subject": "Computer Networks",
  "topics_dir": ".",
  "exams_dir": "tests",
  "output_language": "en",
  "topics": [
    {"id": "T01", "kind": "topic", "n": 1, "name": "topic01",
     "file": "dedup/Computer Networks - Lecture 1 (EN).txt", "pages": "pages/Computer_Networks_-_Lecture_1__EN_",
     "title": "Introduction to computer networks", "in_scope": true},
    {"id": "L00", "kind": "lab", "n": 0, "name": "lab00",
     "file": "dedup/Lab-00.txt", "pages": "pages/Lab-00", "title": "Lab 0: Wireshark basics", "in_scope": true}
  ],
  "books": "chapters/sections in scope, if the announcement lists them",
  "exam": {"date": "2026-10-29 18:30", "format": "2 h, closed book, open questions", "language": "en"},
  "code": {"platform": "Linux, gcc, POSIX threads", "note": "write code as in the exam, never platform workarounds"}
}
```
`code` is **optional**: add it only when the subject has code (programming, OS, networks…), with the platform the exam assumes if the slides or exams show it (or ask). When present, every code example and solution is written for that platform exactly as the exam expects, even if the machine you run on differs (e.g. Linux `sem_init` while working on macOS, which lacks it): compile it where you can, run it only if the platform matches (or in a container/VM if available), and say "compiled, not run" otherwise. Never replace the expected API by a workaround for your own machine. Subjects without code have no `code` field and none of this applies.
`name` is the base name of the summary files (`latex/summaries/<name>.tex`, `<name>_key.md`, `pdf/summaries/<name>.pdf`); `id` is the section of the question bank and the tag in the mega exam. List the kinds in that order (topics, labs, problems).

## 4. Question bank (`question_bank.md`)

Extract every question from every clean exam (plus the transcribed scans and images) and file it under the topic or lab it belongs to (sections named by `id`, kinds in the order of `study.json`):

```markdown
## T06 — Sliding window
- [201718_teste01_dez2017 Q2b] (calc) Minimum window for 100% utilization with RTT=… → pattern: BW×RTT/frame → answer: 7 frames
- [201516_exame_jan2016 Q1] (T/F) …

## Out of scope
- [200506_exame_fev2006 Q4] (theory) … (topic no longer taught)

## Patterns
- Table: pattern → topics → years → number of appearances, sorted by frequency, weighting recent years more.
```

After writing or changing the Patterns tables, run `python <skill_dir>/scripts/bank.py sort-patterns question_bank.md` instead of reordering them by hand (rows numbered `—`, such as "not in the slides", stay last).

- Each entry starts with the `[source Qn]` tag, so a changed exam can have its entries replaced.
- One line per (sub)question: a short paraphrase in `output_language`, the type, the key data/pattern, and the official answer if a solved version exists (`→ answer:`). Mark answers that are not official (`→ key (not official):`). Do not copy whole statements.
- Solved versions (`…r`, `…sol`, `resolucao`…) are not separate exams: attach their answers to the unsolved question's tag.
- **Answers marked only visually** (circled or coloured options in multiple choice, highlighted text) are lost in the text conversion. Look at `exams/pages/<exam>/` for those pages before writing "likely": never leave a guessed key when the page image can confirm it.
- Questions on topics that are out of scope go under "Out of scope", not under a topic.
- **Parallelise when big:** if there are more than ~12 exams, split them into batches of ~8–10 (keep each school year and its solved versions in the same batch) and spawn one subagent per batch (all in one message). Each one reads its batch (in `.study/exams/clean/`) and writes `.study/bank/part_K.md` in the format above, using the topic list from `study.json`, and reports what it could not read. You then merge the parts into `question_bank.md` and write the "Patterns" section yourself. With fewer exams, do it directly.

## 5. Summaries: one subagent per topic

Spawn one subagent per in-scope topic, **all in the same message** so they run in parallel (general-purpose type). Give each this prompt, filled in ({work} is the absolute path of `<subject>/.study`, {subject} of the subject folder):

> Write a LaTeX summary in {output_language} of {kind word in output_language, e.g. "topic"/"lab"} {n} "{title}" of {subject}. {If not English: Keep technical terms in English as the course uses them.} All headings and prose in {output_language}; set the babel language accordingly in the preamble.
> - Sources: read {work}/dedup/<file> entirely; `=== p N ===` marks where PDF page N starts. The page images of the original are in {work}/pages/<topic>/ (p-01.png, p-02.png…, one per PDF page; slides.pdf is the PDF itself). Read {work}/pages/<topic>/index.txt first: look at the images of the pages it marks FIG, and of any other page whose text is garbled or clearly lost a layout (scattered labels, a table or code that makes no sense). Do not look at the other pages: images cost far more than text. The raw text is {work}/md/<file>.md if the dedup removed something. {If partial: only pages/slides X–Y are in scope.}
> - Past exam questions for it: the "## {id}" section of {work}/question_bank.md. Use it only to check that every concept those questions ask about is explained in the summary; do not add a section about past questions or what comes up most (the student studies the theory and then the mega exam).
> - Start from the preamble {abs path to templates/preamble.tex}; set the header to "{subject} --- {kind word in output_language, capitalised} {n}" / "{exam date}" (e.g. "Lab 2", not "Topic 20"). The environments `key`, `sol`, `info`, the macros `\Q`, `\D`, `\slidefig` and `listings` are already defined there.
> - {If kind is lab or problems: This is a lab/exercise handout, not lecture slides: the summary covers what it teaches and asks for: the tools and commands, the APIs, each task or exercise with the approach and the key code or steps to solve it, and the expected output. Mark solutions you work out yourself "(not in the handout)".}
> - **Completeness over brevity.** This summary replaces the slides for studying: every slide's content must be in it, in slide order, explained (not just listed). Do not drop examples, code, tables, definitions or caveats from the slides to save space. There is no page limit: length follows the material (as a rough guide, one page per 4–6 content slides). Concise wording is welcome; omitting content is not.
> - **Reuse the slides' own diagrams.** When a slide has a diagram, schema, timeline, table or figure that explains better than prose (state diagrams, memory layouts, protocol exchanges, architecture pictures), include it from the original PDF with `\slidefig{<rel path to slides.pdf from latex/summaries>}{<pdf page>}{<trim l b r t as fractions>}{<caption naming the slide>}`. The page number is the `=== p N ===` marker before that content; find the crop from the page image. Check the crops once, after the summary compiles: `python {abs path to scripts/build.py} {name}.tex --figs` (or `--pages N,M` for TikZ drawings) prints PNG sheets of the pages with figures, four per PNG, and which pages each holds; Read the sheets, fix the bad crops, and re-check only the pages you changed. Redraw in TikZ only if the original is unreadable or a cleaner version is clearly better. Then explain the figure in the text.
> - Structure: (1) title with the slide range covered; (2) content, slide by slide or grouped by the slides' own sections, with their figures; (3) formulas, definitions and APIs to memorise, with every variable, unit, prototype and return value as the slides give them; (4) worked examples for every kind of calculation or code the topic has (verify numbers with Python, compile code if you can); when the slides already show that example or its kind of picture, reuse their figure; draw a trace, timeline or layout yourself (`gantt` macros, TikZ) only where no slide shows it and prose alone would be hard to follow; (5) typical mistakes and confusions, if the slides or the bank show any.
> - Every fact must come from the slides; follow their conventions (units, notation). When you add something the slides do not say (from the bank answers or general knowledge), mark it "(not in the slides)". If something is unclear, say so instead of inventing.
> - Write {work}/latex/summaries/{name}.tex and compile it with `python {abs path to scripts/build.py} {work}/latex/summaries/{name}.tex`: the PDF goes to {subject}/pdf/summaries/{name}.pdf, the aux files are removed, and it prints only errors (with source line), undefined references and overfull boxes over 10pt. Fix them all and rebuild. Compile only your own file: other agents compile in the same folder at the same time.{If the study.json has `code`: Code is written for {code.platform}, as the exam expects; compile it, and do not replace APIs by workarounds for the machine you run on.}
> - Also write {work}/latex/summaries/{name}_key.md, starting with a `# {id} — {title}` line, in {output_language}, at most ~60 lines: the concepts, definitions, formulas, APIs, numeric conventions and calculation/code patterns of the topic, as compact bullets with the slide page for each (e.g. `- wait() blocks the parent until a child ends; returns its pid; status via WEXITSTATUS (p7)`). It is what the mega exam is written from, so include everything a question could be asked about, and nothing else (no prose, no examples).
> - Reply with only: the path to the PDF, the page count, which slides you included as figures, and anything in the slides you could not interpret.

When they finish, run `python <skill_dir>/scripts/check.py <subject>`: it lists missing PDFs or key files and stray files in `latex/` (`--fix-layout` moves/deletes them). Rerun or fix the ones that failed. Keep the "could not interpret" notes: they go into `STUDY.md`.

## 6. Mega exam (main session)

Write it yourself, because it needs the whole picture. Read `question_bank.md` (especially "Patterns") and every in-scope `latex/summaries/<name>_key.md`. Do not read the full summaries: the key files exist so this context stays small. Open a summary `.tex`, a `dedup/` file or a page image only for the specific detail a question or solution needs (exact numbers, a figure, a convention).

`latex/mega_exam.tex`, using the same preamble (babel set to `output_language`; title page, instructions and formula sheet in `output_language`, questions in the real exam's language):
- Title page with an `info` box: date and format of the real exam, scope (in-scope topics), where the questions come from (how many exams, which years, the patterns that repeat most), and how to use it.
- The exam: `\Q{...}` questions covering **every** in-scope topic, each tagged with its ids, e.g. `\Q{Sliding window (T06)}`, `\Q{Capturing a TCP handshake (L02)}`. Follow the real exam's format (e.g. a multiple-choice part and an open part if recent exams have them). **Each part is numbered from 1** (`\setcounter{q}{0}` right after each part's `\section*`), in the exam and in the solutions, so a question is "Part II, 7". When the exam is extended later, new questions go **at the end of their part**, never in the middle: numbers the student already uses must not change. Put the most frequent patterns first, as variants of recurring past questions, and include questions on topics that are new this year. Make it longer than the real exam on purpose. Use the real exam's language.
- At the end, a one-page formula sheet (`multicols`) if the subject has formulas or APIs to remember.

`latex/mega_exam_solutions.tex`, in `output_language`: an answer key for any multiple-choice part, then one `sol` box per question with the same numbering. Show the reasoning, not just the result, and cite the source (slide, past exam). If the question says draw/trace/sketch (timeline, diagram, tree, layout), the solution starts with that drawing in TikZ (`gantt` macros for timelines) and then explains it. Verify every numerical calculation with Python and compile/run code answers when possible (with `code` in study.json: for that platform, see step 3). Every fact must come from the slides; if the material is ambiguous, say so in the solution.

## 7. Compile

```bash
python <skill_dir>/scripts/build.py .study/latex/mega_exam.tex .study/latex/mega_exam_solutions.tex
python <skill_dir>/scripts/check.py <subject>
```
The PDFs go to `pdf/`. Fix every error, undefined reference and overfull box `build.py` prints, and every problem `check.py` lists (question counts per part, titles that differ between exam and solutions, questions that ask to draw without a drawing). Then look at the drawings: `build.py .study/latex/mega_exam_solutions.tex --pages <pages with drawings>` writes PNG sheets; Read them and fix overlapping labels, bars at the wrong time, cut-off axes.

## 8. `STUDY.md` (the map of the folder)

Write `.study/STUDY.md` in `output_language` from `templates/STUDY.md` (paths relative to `.study/`), filling every section with the real data: subject and exam, scope, the topic table (number, title, in scope, source file, text, page images, summary), the exams table (year, kind, solved or not, text or scan), where to find each kind of information, what is generated and how to regenerate it, and the known gaps (unreadable pages, garbled diagrams, missing answer keys, official answers with mistakes, from the subagents' reports and your own work). It must let a new agent work on the subject without anyone explaining the structure. Keep it factual and complete; it is a map, not a summary of the content.

## 9. Re-runs (incremental)

If `study.json` has topics without `kind`/`id` (made by an older version, where labs were numbered after the lectures as more topics), assign them as in step 3 and rename everything that uses the old numbers: summary files (`git mv` if it is a repo, else `mv`, and fix the `\lhead` and the title, e.g. "Topic 19" → "Lab 0"), the bank sections and every `[T19]`-style reference in the bank and its Patterns table, the mega exam tags, and `STUDY.md`. Recompile the renamed summaries.

**Old layout (work files at the top of the subject folder, before 0.7.0):** `python <skill_dir>/scripts/migrate.py <subject> <exams_dir>` moves them into `.study/` (also `<exams>/md|clean|pages` → `.study/exams/`, and any PDF in `latex/` → `pdf/`), and rewrites the paths in `STUDY.md`; skim `STUDY.md` afterwards for paths it missed. No recompiling is needed. `prepare.py` refuses to run on an unmigrated folder.

**Old numbering (before 0.6.0, one sequence across parts):** keep it while the student is using that mock (they track their progress by number); switch to per-part numbering only when the mock is regenerated from scratch or the user agrees.

**Old `prepare.sh`:** it is now `prepare.py`; update the regenerate command in `STUDY.md`.

When `study.json` already exists:
1. Read `STUDY.md`. Run `prepare.py` again (its report says what changed) and `check.py`.
2. A new topic file → add it to `study.json` and ask whether it is in scope (only about the new ones). If the user changes the scope, update `in_scope`. If they ask for another language, update `output_language` and regenerate all summaries, both exam files and `STUDY.md`.
3. **A topic entered the scope** → look in the bank's "Out of scope" for questions it now covers (past exams often asked about it before) and move them: `bank.py move question_bank.md --from "Out of scope" --to <id> --grep '<keywords>'` (or by tag). Add a row to Patterns if they form a pattern, then `bank.py sort-patterns`. A topic that left the scope: move its entries to "Out of scope" the same way.
4. New or changed exams → `bank.py remove question_bank.md <source>` for each changed one, extract only those exams into the bank, update the counts in Patterns and run `bank.py sort-patterns`.
5. Regenerate a summary (subagent, step 5) only if its topic file changed, its bank section changed, it just entered the scope, or the user asks (e.g. after a skill update). A summary that already reuses the slides' figures does not need regenerating just to add TikZ drawings. Leave the others untouched. If a summary exists but its `<name>_key.md` does not (made by an older version), write only the key file from the summary `.tex`, with the same rules as in step 5.
6. If anything above changed, **extend** the mega exam and its solutions: new questions at the end of each part (never renumber), the answer key and the info box (scope, counts, patterns) updated, and a short dated note at the top of the solutions saying which numbers are new. Rewrite them from scratch only if the user asks.
7. Run `build.py` and `check.py` on what you changed, and update `STUDY.md`.
8. If `prepare.py` reported no changes and the scope did not change, say there is nothing new and stop.

## 10. Final report

Briefly, in the user's language: the generated or updated PDFs with their paths, `STUDY.md`, the number of exams used, the 3–5 most frequent patterns, and anything you could not read (from `_review.txt` and the subagents' reports).
