<p align="center">
  <img src="assets/logo.svg" width="130" alt="setup-study logo: a stack of slides with a check mark">
</p>

<h1 align="center">setup-study</h1>

<p align="center"><em>Drop in your slides and past exams. Get back a study kit.</em></p>

<p align="center">
  <img src="https://img.shields.io/badge/agent-skill-1F4E79?style=flat-square" alt="Agent skill">
  <img src="https://img.shields.io/badge/macOS_·_Linux_·_Windows-supported-1F4E79?style=flat-square" alt="macOS, Linux, Windows">
  <img src="https://img.shields.io/badge/output-LaTeX_→_PDF-1F4E79?style=flat-square" alt="LaTeX to PDF">
  <img src="https://img.shields.io/badge/license-MIT-1F4E79?style=flat-square" alt="MIT license">
</p>

---

You have forty slide decks, a folder of old exams from the last ten years (half of them scanned), and two weeks. `setup-study` reads all of it and gives you:

- **one complete summary per lecture or lab**: every slide explained, in slide order, with a schema for every step of every process (the slides' own pictures cropped in only for static figures) and their examples solved (numbers checked with Python);
- **a question bank**: every past-exam question filed under its topic, with the official answer when there is one, and a table of what comes up most;
- **a mega mock exam** built from those patterns, longer than the real one on purpose, with a **separate solutions file** that shows the reasoning, cites the slide, and draws the timelines and diagrams the questions ask for.
- **optionally, an EPUB of each topic summary** for reading on a Kindle or any e-reader, and **one book with the whole course**: reflowable text that follows your font size, sharp drawings and formulas, a table of contents and a plain cover if you want one.

<p align="center">
  <img src="assets/before-after.svg" width="860" alt="Before: 22 lecture PDFs, 10 lab handouts and 34 past exams, half scanned. After: one summary PDF per lecture and lab, a mock exam and its solutions in pdf/">
</p>

<p align="center">
  <img src="assets/demo.png" width="760" alt="A solution from the mock exam: a Round-Robin timeline drawn as a Gantt chart, the READY queue at each step, the end times, and a box of formulas to memorise">
  <br><sub>A solution from a generated mock exam (example data).</sub>
</p>

## What you see

Only what you need. Everything the skill works with is kept in a hidden folder.

```
my-subject/
  Lecture 1.pdf  Lecture 2.pdf ...   your slides, untouched
  exams/                             your past exams, untouched (year folders and photos are fine)
  pdf/
    summaries/                       topic01.pdf  topic02.pdf ...  lab01.pdf ...
    mega_exam.pdf
    mega_exam_solutions.pdf
    kindle/                          topic01.epub ...  book_T01-T12.epub  (only if you ask for the e-reader version)
  .study/                            hidden: config, question bank, converted text, page images, LaTeX
```

## How it works

<p align="center">
  <img src="assets/pipeline.svg" width="860" alt="Slides and past exams are converted to text and page images, then turned into a question bank and per-topic summaries, and finally into a mock exam with solutions in pdf/">
</p>

1. **Convert.** Every PDF/PPTX/DOCX becomes text. The repeated lines left by slide transitions are removed and each line keeps its page number. Every page is also saved as an image, and the slides that have diagrams are marked, so the agent looks only at the pages that need it. Scans and photos are flagged and read from their images.
2. **Ask.** Which topics are on this exam, and which language to write in (technical terms stay as the course uses them).
3. **Bank.** Every past question goes under its topic, with official answers attached. Answers marked only by circling are read from the page image. It also counts which patterns repeat most.
4. **Summaries.** One subagent per topic, all in parallel. Each one covers every slide in order, with no page limit.
5. **Mock exam.** The most frequent patterns come first, as variants of real past questions, plus the topics that are new this year. Calculations are checked in Python and code is compiled.
6. **Map.** It writes `.study/STUDY.md`: what is where, and what could not be read. The next session starts from it.

Add a lecture or an exam later and run it again: only the new files are converted, old questions that the new topic now covers move into it, and the mock exam is extended at the end of each part, so the question numbers you already use never change.

## Install

As a Claude Code plugin, in two separate prompts:

```
/plugin marketplace add pabloosabaterr/setup-study
```
```
/plugin install setup-study@setup-study
```

You also need LaTeX with `latexmk` and Python 3.12–3.14; the first run installs everything else. The optional Kindle books also need `tex4ebook` and `dvisvgm` (included in TeX Live) and `rsvg-convert` (`brew install librsvg`, `apt install librsvg2-bin`). Per-system details, known problems and uninstalling: **[INSTALL.md](INSTALL.md)**. Codex, Cursor, Gemini CLI and other agents: [Other agents (untested)](INSTALL.md#other-agents-untested).

> Only install it from this repository. It is Markdown and Python scripts, never binaries.

## Use

Open your agent in the subject folder and run:

```
/setup-study
```

You can answer the questions up front:

```
/setup-study lectures 1 to 12 and labs 0 to 5, in Spanish
```

In agents without slash commands, or if you prefer, just ask in your own words: *"prepare the exam for Operating Systems"*, *"I added lectures 21 and 22"*.

To see what is pending before the expensive part (new slides or exams, missing PDFs, solutions without their drawing). It only converts new files and reports; it writes no summaries or exams:

```
/setup-study check
```

Then work through the mock exam with your agent: ask for the next question. It gives each statement verbatim, corrects your answer against the solutions file and keeps an `error_log.md` with only your real mistakes. Review rounds re-ask just the parts you got wrong, with a hint before the answer.

## Under the hood

The agent does the reading and writing. The mechanical work is done by small Python scripts that print short reports, so tokens go to the material, not to logs:

| Script | What it does |
|---|---|
| `prepare.py` | converts, dedups and renders pages; only touches what changed |
| `build.py` | compiles a `.tex` into `pdf/` and prints only errors, broken references and overflowing lines |
| `check.py` | finds missing summaries, exam/solution mismatches, steps told in prose instead of drawn, and questions that ask for a drawing their solution lacks |
| `bank.py` | moves, removes and counts question-bank entries; sorts the patterns table |
| `kindle.py` | turns the topic summaries into EPUBs, and optionally into one book for the whole course; simple formulas and symbols become text, so they scale with the reader's font; rebuilds only the topics that changed |

## FAQ

**Does it work for subjects without code?**
Yes. Code rules only apply if `study.json` says the subject has code (`"code": {"platform": "Linux, gcc"}`). In that case every example is written for the platform the exam assumes, not for your laptop.

**What if the slides and exams are in another language?**
You choose the language of the summaries. The mock exam questions use the language of the real exam, and technical terms stay as the course uses them.

**My old exams are scanned or photographed.**
They are rendered to images and the agent reads them (this needs a model with vision). Pages it could not read are listed in `STUDY.md`, so nothing is skipped without telling you.

**Will it invent things?**
Every fact must come from the slides. Anything added from past answers or general knowledge is marked *(not in the slides)*, and slide errors or ambiguities are flagged instead of being silently fixed.

**How do I get the summaries on my Kindle?**
Ask for the e-reader version and send the EPUBs with Send to Kindle **as EPUB** (do not convert them to PDF). Images are in 16 greys, as e-ink shows them, so a whole course fits under the 25 MB email limit. If something looks wrong on your device, [open an issue](CONTRIBUTING.md).

**Is my course material uploaded anywhere?**
No. Everything stays in your folder. The only downloads are the Python packages on the first run.

## Contributing

Found something that comes out wrong? Fix it for everyone: open an issue, or send the fix as a pull request. [CONTRIBUTING.md](CONTRIBUTING.md) explains the workflow, how to test a change, the regular quality cycles and why the scripts stay in Python.

## License

[MIT](LICENSE)
