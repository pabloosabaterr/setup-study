---
name: setup-study
description: Build study material for a university subject from its slides and past exams - one complete LaTeX/PDF summary per topic, a question bank, and a mega mock exam with a separate solutions file; incremental on re-runs. Use when the user runs /setup-study, asks to prepare an exam or study material for a subject ("prepare the exam for X", "make summaries and a mock exam", "prepara el examen de X"), or drops topic PDFs and a past-exams folder into a subject directory. Also use when the user works through the mega exam (or a past exam) with you: giving questions, correcting answers and keeping the error list (step 11).
argument-hint: "[check] | scope and language in words, e.g. lectures 1-6 in Spanish"
---

# setup-study

Paths below like `<skill_dir>/scripts/…` and `templates/…` are relative to the folder that holds this SKILL.md; pass absolute paths to subagents.

**Scripts.** All are Python: `python <skill_dir>/scripts/<x>.py …` (Windows: `py` if `python` is not on PATH). They set up their own environment on first use. Use them instead of doing the same work by hand or reading logs: they print short reports.

**Other agents.** Written for Claude Code; any agent that runs shell commands can follow it. No subagents: do the topics (step 5) and bank batches (step 4) one by one with the same prompt, each from a clean context if you can. No question tool: ask in chat and wait for the answer. No vision: never guess what an image shows; list the unchecked FIG pages, scans and hand-marked answers under Known gaps in `STUDY.md`.

| script | does |
|---|---|
| `prepare.py <subject> <exams> [topics]` | convert, dedup, render pages; only what is new or changed (step 2) |
| `build.py <file.tex>… [--pages 3,7-9 \| --figs]` | compile into `pdf/`, print only what must be fixed; with `--pages`/`--figs`, PNG sheets of those pages to view |
| `check.py <subject>` | missing summaries/key files/PDFs/bank sections, stray files in `latex/`, exam vs solutions mismatches per part, questions that ask to draw without a drawing in their solution, lines with several arrows left in prose |
| `bank.py stats\|move\|remove\|sort-patterns <bank.md> …` | entries per section; move entries by tag or regex; remove a changed exam's entries; sort the Patterns tables by count |
| `kindle.py <subject> [ID …] [--cover] [--book]` | EPUBs of the topic summaries for a Kindle in `pdf/kindle/`, optional cover, optionally joined into one book (step 7b) |

**Arguments.** `check` → status only: run `prepare.py` (incremental, cheap), `check.py <subject>` and `bank.py stats .study/question_bank.md`, report in a few lines (scope in `study.json`, new or changed sources, problems found, what `/setup-study` would do) and **stop**: no subagents, summaries, mega exam or compiling. Any other text ("lectures 1 to 6, in Spanish", "I added lectures 21 and 22") is input for steps 3 and 9.

**Output language:** asked in step 3 and stored as `output_language` in `study.json`. All generated documents (summaries, explanations, solutions, section headings, `STUDY.md`) use it. If it is not English, keep technical terms in English as the course uses them (throughput, timeout, sliding window…). Mega exam *questions* go in the language of the real exam. If the user dismisses the question, use the language of the slides and say so.

## Layout

The student only sees their inputs and `pdf/`. Everything else lives in the hidden work folder `.study/`. Never create files at the top of the subject folder.

```
<subject>/
  *.pdf  or <topics_dir>/    topic slides / lab handouts (input, untouched)
  <exams>/                   past exams (input, untouched)
  pdf/                       what the student opens: summaries/<name>.pdf,
                             mega_exam.pdf, mega_exam_solutions.pdf,
                             kindle/<name>.epub (only if asked, step 7b)
  .study/                    work folder (hidden)
    STUDY.md                 map of the folder for agents (step 8)
    study.json               config: scope, exam info (you write it)
    question_bank.md bank/   step 4
    md/ dedup/               converted topics (raw / deduplicated text)
    pages/<topic>/           slides.pdf + p-NN.png per PDF page + index.txt
    exams/md/ exams/clean/   converted exams
    exams/pages/<exam>/      p-NN.png per exam page
    _review.txt _changes.txt written by prepare.py
    latex/                   sources only (build.py puts the PDFs in pdf/)
      summaries/<name>.tex     one per in-scope topic/lab (topic03.tex, lab02.tex…), each compiles alone
      summaries/<name>_key.md  compact key points of each, for writing the mega exam
      mega_exam.tex            only the exam (+ formula sheet at the end); each part numbered from 1
      mega_exam_solutions.tex  solutions, same parts and numbering
```

**Paths in the rest of this file** (`study.json`, `dedup/…`, `pages/…`, `latex/…`, `question_bank.md`, `exams/clean/…`) **are relative to `.study/`**; `pdf/…` is `<subject>/pdf/…`. Paths written inside `study.json` and `STUDY.md` are relative to `.study/` too. The `<topic>` folder names in `pages/` are LaTeX-safe versions of the file names: take them from `ls .study/pages`.

Every `.tex` starts from `templates/preamble.tex`. Adapt three lines: the `babel` option (see the comment above it) and `\stepname` ("Step", "Paso", "Passo"…) to the document's language, and `\qname` ("Question", "Pregunta", "Questão"…) to the language of the questions. Its comments document `\slidefig`, `steps`, `\flow`, `seq`, `pkt` and the `gantt` timeline macros.

Never merge everything into one `.tex` with parts (exam / per topic / solutions). Summaries are separate files and the mega exam is only an exam.

## 1. Locate inputs and config

- Topics: loose PDF/PPTX/DOCX in the working directory, unless the user names another folder (or there is one obvious folder of slides, e.g. `lectures`, `slides`, `teoria`).
- Exams: the folder the user names; otherwise a subfolder like `tests`, `examenes`, `exams`, `parciales`. Ask only if there are several candidates or none.
- If `.study/study.json` exists, this is a **re-run**: read `.study/STUDY.md` first (the map of this subject: sources, scope, where everything lives, known gaps; do not ask the user to explain the structure again), load `study.json`, and follow step 9.

## 2. Convert, dedup and render pages

```bash
python <skill_dir>/scripts/prepare.py <subject_dir> <exams_dir> [topics_dir]
```

- `dedup/<topic>.txt`: slide text without what slide transitions repeat. A line `=== p N ===` marks where PDF page N starts.
- `pages/<topic>/index.txt`: marks `FIG` on the pages that probably hold a diagram, table or figure (its second line lists them). Look at the images of those pages, and of pages whose text looks garbled, not of every page: each image costs far more than the text of the same slide.
- `pages/<topic>/p-NN.png`, `exams/pages/<exam>/p-NN.png`: one image per PDF page. Open/view these PNGs rather than the PDFs (not every agent can open PDFs).
- `_review.txt`: photos and scanned PDFs with no text. Read their page images and transcribe what matters. Do not skip them.

markitdown 0.1.x extracts by columns: diagram labels get glued to neighbouring lines or scattered as loose words (e.g. "Session Layer a medium, which might…"). They are not real text: look at the page image instead. If dedup ate something meaningful (table rows or formulas that repeat on purpose), check the raw `md/` file.

## 3. Ask scope and language

List the detected sources with the title taken from the first lines of each `dedup/` file, grouped by **kind**, and never number different kinds in one sequence:

| kind | what | id | file name |
|------|------|----|-----------|
| `topic` | lectures, theory slides (the default) | `T03` | `topic03` |
| `lab` | lab / practical handouts | `L02` | `lab02` |
| `problems` | problem sets, exercise sheets | `P01` | `problems01` |

Tell the kind from the file name and the first page (`Lab-02.pdf`, "Practical 2", "Problem set 1", "Folha de exercícios"…). Within a kind, use the number the source itself has (`Lab-00.pdf` → `L00`, "Lecture 7" → `T07`); if it has none, number in `sort -V` order from 01. The id names the bank section, the mega exam tags and the summary files, so a lab is never "topic 19". Also look in the slides (usually the first and last topics) for the exam date, format, duration and scope, and note which language the slides and exams use.

Then ask the user two questions at once (with your question tool if you have one, else in chat) (skip any they already answered in the invocation, e.g. "topics 1 to 6, in English", or a pasted announcement with the syllabus):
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
  "exam": {"date": "2026-10-29 18:30", "format": "2 h, closed book, open questions", "language": "en"},
  "code": {"platform": "Linux, gcc, POSIX threads", "note": "write code as in the exam, never platform workarounds"},
  "preferences": {"answer_code_language": "C", "error_log": "../error_log.md", "progress_log": null}
}
```
`preferences` is **optional** and holds the student's own choices for study sessions (step 11); never hard-code them in this file. `answer_code_language`: the language the student writes code answers in (ask the first time it is needed). `error_log`: the error log file (default `../error_log.md`; set it to the file the student already keeps, if any). `progress_log`: a study-plan file where each session gets a line (default none). Add a key when the student states a lasting preference; ask before overwriting one.
`code` is **optional**: add it only when the subject has code, with the platform the exam assumes (from the slides or exams, or ask). When present, every code example and solution is written for that platform exactly as the exam expects, even if the machine you run on differs (e.g. Linux `sem_init` while working on macOS, which lacks it): compile it where you can, run it only if the platform matches, and say "compiled, not run" otherwise. Never replace the expected API by a workaround for your own machine.
`name` is the base name of the summary files (`latex/summaries/<name>.tex`, `<name>_key.md`, `pdf/summaries/<name>.pdf`); `id` is the section of the question bank and the tag in the mega exam.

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

Spawn one subagent per in-scope topic, **all in the same message** so they run in parallel. Give each this prompt, filled in ({work} is the absolute path of `<subject>/.study`, {subject} of the subject folder):

> Write a LaTeX summary in {output_language} of {kind word in output_language, e.g. "topic"/"lab"} {n} "{title}" of {subject}. {If not English: Keep technical terms in English as the course uses them.} All headings and prose in {output_language}; set the babel language accordingly in the preamble.
> - Sources: read {work}/dedup/<file> entirely; `=== p N ===` marks where PDF page N starts. The page images of the original are in {work}/pages/<topic>/ (p-01.png, p-02.png…, one per PDF page; slides.pdf is the PDF itself). Read {work}/pages/<topic>/index.txt first: look at the images of the pages it marks FIG, and of any other page whose text is garbled or clearly lost a layout (scattered labels, a table or code that makes no sense). Do not look at the other pages: images cost far more than text. The raw text is {work}/md/<file>.md if the dedup removed something. {If partial: only pages/slides X–Y are in scope.}
> - Past exam questions for it: the "## {id}" section of {work}/question_bank.md. Use it only to check that every concept those questions ask about is explained in the summary; do not add a section about past questions or what comes up most (the student studies the theory and then the mega exam).
> - Start from the preamble {abs path to templates/preamble.tex}; set the header to "{subject} --- {kind word in output_language, capitalised} {n}" / "{exam date}" (e.g. "Lab 2", not "Topic 20"). The environments `key`, `sol`, `info`, `steps`, `seq`, `pkt`, the macros `\Q`, `\D`, `\slidefig`, `\flow`, the `gantt` timeline macros and `listings` are already defined there (usage in its comments).
> - {If kind is lab or problems: This is a lab/exercise handout, not lecture slides: the summary covers what it teaches and asks for: the tools and commands, the APIs, each task or exercise with the approach and the key code or steps to solve it, and the expected output. Mark solutions you work out yourself "(not in the handout)".}
> - **Completeness over brevity.** This summary replaces the slides for studying: every slide's content must be in it, in slide order, explained (not just listed). Do not drop examples, code, tables, definitions or caveats from the slides to save space. There is no page limit: length follows the material (as a rough guide, one page per 4–6 content slides). Concise wording is welcome; omitting content is not.
> - **Pictures: the student never opens the slides.** This summary replaces them, so a slide crop is never the explanation itself. Use `\slidefig{<rel path to slides.pdf from latex/summaries>}{<pdf page>}{<trim l b r t as fractions>}{<caption naming the slide>}` (the page is the `=== p N ===` marker before that content; find the crop from the page image) for static pictures: a topology, an architecture, a message format, a photo, a plot. Everything with steps is drawn by you, in TikZ, and the drawing carries the content (see the next point). Also draw where the original is unreadable.
> - **Steps are schemas, one per step.** A process the slides walk through (a sequence of slides "(1/7)…(7/7)", an animation, an algorithm run on an example, a protocol exchange, tables or states that change, a failure and its recovery, a numbered rule or procedure) is never a numbered list of prose with a couple of slide crops. Give each step its own small drawing that shows the state at that step with what changed highlighted (the graph with the affected node/link marked and the tables next to it, the message on its arrow, the value that changes in colour), side by side with the `steps` environment and one or two lines of prose under each; or one diagram that holds every step numbered (`seq` for messages over time, `gantt` for timelines, a `\vflow` or a decision flowchart in TikZ for a rule with conditions, a table with one column per step for values that evolve). The student must be able to follow the process from the drawings alone. `check.py` flags numbered lists of 3+ items in a section with no drawing.
> - Check the pictures once, after the summary compiles: `python {abs path to scripts/build.py} {name}.tex --figs` (add `--pages N,M` for TikZ drawings) prints PNG sheets, four pages per PNG; view them, fix bad crops or overlapping labels, and re-check only the pages you changed.
> - **Arrows mean a drawing, not prose.** If you are about to write arrows in running text (`A → B → C`, `x → y; z → w`), the content has a structure: draw it, in any subject. A chain of steps, stages or causes, or a path through devices → `\flow{…}` / `\vflow{…}`; an exchange between parties over time (protocol messages, client/server calls, processes, threads) → a `seq` diagram; states and transitions, trees, graphs → TikZ; pairs (mappings, correspondences, cause → effect, before/after, attack → defence) → a table with one row per pair; the headers or fields of one message or record → a `pkt` box (one coloured row per layer) or a field table. Usage of every macro is in the preamble's comments. Keep the explanation in prose next to the drawing; if a drawing of it is already there, refer to it instead of drawing it twice. A single arrow inside a sentence or a formula is fine; logical implication (⇒) is not a structure. This applies even when the slide's own figure is included: the schema is what the student memorises, and the slides are never opened. `check.py` lists the lines with several arrows left in prose.
> - Structure: (1) title with the slide range covered; (2) content, slide by slide or grouped by the slides' own sections, with their figures, and the formulas, definitions and APIs where the slides give them (every variable, unit, prototype and return value). The slides' own examples and exercises go in place, with their solution (verify numbers with Python, compile code if you can). The summary ends with the slides' last content: **no closing sections** (no "to memorise" recap, no "worked examples" section, no "common/typical mistakes and confusions"); the student never reads them. `check.py` flags them.
> - Every fact must come from the slides; follow their conventions (units, notation). When you add something the slides do not say (from the bank answers or general knowledge), mark it "(not in the slides)". If something is unclear, say so instead of inventing.
> - Write {work}/latex/summaries/{name}.tex and compile it with `python {abs path to scripts/build.py} {work}/latex/summaries/{name}.tex` (never latexmk by hand); fix everything it prints and rebuild. Compile only your own file: other agents compile in the same folder at the same time.{If the study.json has `code`: Code is written for {code.platform}, as the exam expects; compile it, and do not replace APIs by workarounds for the machine you run on.}
> - Also write {work}/latex/summaries/{name}_key.md, starting with a `# {id} — {title}` line, in {output_language}, at most ~60 lines: the concepts, definitions, formulas, APIs, numeric conventions and calculation/code patterns of the topic, as compact bullets with the slide page for each (e.g. `- wait() blocks the parent until a child ends; returns its pid; status via WEXITSTATUS (p7)`). It is what the mega exam is written from, so include everything a question could be asked about, and nothing else (no prose, no examples).
> - Reply with only: the path to the PDF, the page count, which slides you included as figures, and anything in the slides you could not interpret.

When they finish, run `python <skill_dir>/scripts/check.py <subject>` and rerun or fix the ones that failed. Keep the "could not interpret" notes: they go into `STUDY.md`.

## 6. Mega exam (main session)

Write it yourself, because it needs the whole picture. Read `question_bank.md` (especially "Patterns") and every in-scope `latex/summaries/<name>_key.md`, not the full summaries. Open a summary `.tex`, a `dedup/` file or a page image only for the specific detail a question or solution needs (exact numbers, a figure, a convention).

`latex/mega_exam.tex`, using the same preamble (babel set to `output_language`; title page, instructions and formula sheet in `output_language`, questions in the real exam's language):
- Title page with an `info` box: date and format of the real exam, scope (in-scope topics), where the questions come from (how many exams, which years, the patterns that repeat most), and how to use it.
- The exam: `\Q{...}` questions covering **every** in-scope topic, each tagged with its ids, e.g. `\Q{Sliding window (T06)}`, `\Q{Capturing a TCP handshake (L02)}`. Follow the real exam's format (e.g. a multiple-choice part and an open part if recent exams have them). **Each part is numbered from 1** (`\setcounter{q}{0}` right after each part's `\section*`), in the exam and in the solutions, so a question is "Part II, 7". When the exam is extended later, new questions go **at the end of their part**, never in the middle: numbers the student already uses must not change. Put the most frequent patterns first, as variants of recurring past questions, and include questions on topics that are new this year. Make it longer than the real exam on purpose. Use the real exam's language.
- At the end, a one-page formula sheet (`multicols`) if the subject has formulas or APIs to remember.

`latex/mega_exam_solutions.tex`, in `output_language`: an answer key for any multiple-choice part, then one `sol` box per question with the same numbering. Show the reasoning, not just the result, and cite the source (slide, past exam). A question that asks to draw or trace something specific to its data (a scheduling timeline or Gantt chart, disk-head movement, a state diagram, a directory tree, a disk or memory layout, a protocol exchange) gets that drawing in TikZ (`gantt` macros for timelines) before the explanation, because no slide has it with those numbers; a generic picture (a protocol's topology, an architecture) can be a `\slidefig`. Solutions follow the same rule as the summaries: arrows in prose become a drawing or a table (a sequence of messages → `seq`, the frames a host sends → one `pkt` box each, a chain of steps → `\flow`), and a solution that walks through steps (an algorithm run, tables that change, a protocol trace) gets one schema per step (`steps`) as in the summaries. Verify every numerical calculation with Python and compile/run code answers when possible (with `code` in study.json: for that platform, see step 3). Every fact must come from the slides; if the material is ambiguous, say so in the solution.

## 7. Compile

```bash
python <skill_dir>/scripts/build.py .study/latex/mega_exam.tex .study/latex/mega_exam_solutions.tex
python <skill_dir>/scripts/check.py <subject>
```
Fix everything `build.py` and `check.py` print, then run `build.py .study/latex/mega_exam_solutions.tex --pages <pages with drawings>` and view the sheets.

## 7b. Kindle version (optional)

After the summaries compile, ask once (question tool, else chat) whether the student wants an **e-reader version** of the topic summaries, and whether each book should get a **cover**. Skip the question if `study.json` already has a `kindle` entry or the user already said. Give the cost with the question so they can decide:
- Only summaries of kind `topic` are converted, never labs, problem sets or the mega exam: their wide tables and long solutions read badly reflowed.
- Format: EPUB only (made for the Kindle via Send to Kindle; any EPUB reader works). Reflowable text; simple inline math becomes text that scales with the reader's font; TikZ drawings are compiled with pdflatex as in the PDFs and, like slide crops and harder math, become sharp grey PNGs sized to the screen; boxes become bordered blocks, pseudocode monospace text; a table of contents. Black and white.
- Cover (optional): a plain typographic page with the subject, the topic number and title, and the exam; costs nothing extra.
- Estimate: about **10–20 s of compiling per topic** and **under 1k tokens per topic** in your context when the script runs clean (one line per file), plus ~2k to look at one cover. A topic that fails needs a fix in `kindle.py` (usually 10–50k tokens, once: the fix then serves every topic and subject). Say the total for their number of topics (e.g. 19 topics ≈ 5 min and ~20k tokens if clean), and offer to do them **in batches** (e.g. the topics they study next) if they are short on usage.

Store the answer in `study.json` as `"kindle": {"epub": true, "cover": true}` (or `{"epub": false}`), then:
```bash
python <skill_dir>/scripts/kindle.py <subject> [T02 T03 …] [--cover]
```
No ids = every in-scope topic. Also offer **one book** with all of them (`--book`, with the ids in order): `pdf/kindle/book_<first>-<last>.epub`, one table of contents with the topics as chapters, each topic's cover as a part page, its own cover with `--cover`. The per-topic EPUBs stay and are what the book is joined from: fixing one topic rebuilds only that one (~15 s) and the join takes seconds, so keep both. Images are 16-level grey (what e-ink shows), so a whole course stays under Gmail's 25 MB for Send to Kindle. Look at one cover the first time (`--keep` keeps the work folder: `.study/kindle/<name>/cover.png`; delete the folder afterwards). A `FAILED` line gives the TeX error (the work folder is kept); the usual cause is a construct `kindle.py` does not rewrite yet (a new box environment, listing option, drawing macro): fix it in the script, not in the summary, and rerun only that topic. `kindle.py` never writes outside `.study/kindle/` and `pdf/kindle/`. Tell the student to send the files with Send to Kindle **as EPUB** (no conversion to PDF).

## 8. `STUDY.md` (the map of the folder)

Write `.study/STUDY.md` in `output_language` from `templates/STUDY.md`, following its comment. Known gaps come from the subagents' reports, `_review.txt` and your own work.

## 9. Re-runs (incremental)

When `study.json` already exists:
1. Run `prepare.py` again (its report says what changed) and `check.py`.
2. A new topic file → add it to `study.json` and ask whether it is in scope (only about the new ones). If the user changes the scope, update `in_scope`. If they ask for another language, update `output_language` and regenerate all summaries, both exam files and `STUDY.md`.
3. **A topic entered the scope** → look in the bank's "Out of scope" for questions it now covers (past exams often asked about it before) and move them: `bank.py move question_bank.md --from "Out of scope" --to <id> --grep '<keywords>'` (or by tag). Add a row to Patterns if they form a pattern, then `bank.py sort-patterns`. A topic that left the scope: move its entries to "Out of scope" the same way.
4. New or changed exams → `bank.py remove question_bank.md <source>` for each changed one, extract only those exams into the bank, update the counts in Patterns and run `bank.py sort-patterns`.
5. Regenerate a summary (subagent, step 5) only if its topic file changed, its bank section changed, it just entered the scope, or the user asks. Leave the others untouched.
6. If anything above changed, **extend** the mega exam and its solutions: new questions at the end of each part (never renumber), the answer key and the info box (scope, counts, patterns) updated, and a short dated note at the top of the solutions saying which numbers are new. Rewrite them from scratch only if the user asks.
7. Run `build.py` and `check.py` on what you changed, and update `STUDY.md`. If `study.json` has `"kindle": {"epub": true}`, rerun `kindle.py` for the topics whose summary changed (with `--cover` if `cover` is true).
8. If `prepare.py` reported no changes and the scope did not change, say there is nothing new and stop.

## 10. Final report

Briefly: the generated or updated PDFs (and EPUBs, if any) with their paths, `STUDY.md`, the number of exams used, the 3–5 most frequent patterns, and anything you could not read (from `_review.txt` and the subagents' reports).

## 11. Study sessions (after the setup)

When the student works through the mega exam (or a past exam) with you. File and folder names are always in English; everything written inside them and all your replies use `output_language`.

1. **Statement:** give the next question's statement **in full and verbatim, in the exam's language, untranslated** (with everything it depends on: figure, data, list of steps), **one sub-question at a time**. Never just "go on with 7".
2. **Correction** (first pass; review rounds follow rule 4): in `output_language`, short, always in this order and always all three:
   1. **Verdict:** ✅/⚠️/❌ for the sub-question, with what was missing or wrong in one line.
   2. **Exam answer:** the model answer taken from the solutions file (read it before correcting; same points, nothing added), right or wrong.
   3. **Next statement:** the next sub-question's statement, verbatim (rule 1).
   Do any tool calls (error log, progress log) **before** writing the reply, so that verdict + exam answer + next statement all sit together in the final message after the last tool call. Text written before a tool call may not be visible to the student.
3. **Error log**, student-facing at the top of the subject folder: `preferences.error_log` in `study.json`, default `error_log.md` (one per exam if the subject has several, e.g. `error_log_midterm2.md`; if the student already keeps one under another name, store it there and keep using it):
   - Heading: `### <part><n> · <topic> — <day>: a ✅ · b ⚠️ · c ❌` (e.g. `B18`: Part B, question 18).
   - Below it, one bullet per ⚠️/❌ with the correct answer (and the trap they fell into).
   - Anything they postpone: ⏳ plus where it was rescheduled (day and block).
   - **Only real content errors.** No format omissions and no details they say they already know; an answer right in essence is ✅ with no note. If they ask you not to note something, remove it. When in doubt, leave it out.
4. **Review rounds** (re-asking only the mistakes of the error log, e.g. rounds R2/R3):
   - Ask **only the part that was failed**, not the whole sub-question: a short question built from the error-log line plus the minimum context from the statement (statement text verbatim, in the exam's language).
   - Doesn't know it: give **a hint first**, not the answer.
   - **Almost right** (⚠️ by a little): no exam answer yet; give a hint about what is missing and let them complete it. Exam answer only after their second attempt.
   - Right: remove the line from the error log. Wrong again: keep it and append the round (e.g. `· R1, R2`).
5. **Graphs and figures:** open the PDF in the system viewer (`open`, `xdg-open` or `start`) instead of drawing them in ASCII.
6. **Write-the-code questions:** a student-facing `code/` folder in the subject (exception to Layout) with one file per question (`q<n>_<topic>.<ext>`) in the student's programming language (`preferences.answer_code_language` in `study.json`; ask once and store it there). Each file holds only what the statement gives: the statement verbatim as a comment, the types and the **declarations** (forward declarations / prototypes) of the API it names, and the empty function(s) to write. No mocks, no tests, no runnable examples, no hints. Check it only parses (e.g. `cc -fsyntax-only`). The student writes the function and pastes it to you for correction.
7. If `preferences.progress_log` is set, add one line there per session or change.
