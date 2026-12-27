# Contributing to setup-study

setup-study gets better because the people who use it fix what they run into. If a summary, a mock exam or a Kindle book comes out wrong for your subject, the fix very likely helps everyone else too. Please send it back.

## Send changes as pull requests

Every fix, however small, comes in as a pull request (PR), so it is reviewed before it ships and the history explains why each line exists.

1. **Open an issue first** if the problem is not obvious or the fix is not small. Say what you saw and where: the script or step, the kind of content (for example "a ✓ alone in a table cell inside a `steps` figure"), the device or viewer if it is about rendering, and a screenshot if it helps.
2. **Fork** the repo (or create a branch if you have write access). Name the branch after the change: `fix/kindle-lone-symbols`, `feat/bank-merge`, `docs/faq-scans`.
3. **Make one change per PR.** A bug fix and a refactor are two PRs. Small PRs get reviewed quickly; large ones sit.
4. **Reproduce, fix, then check for regressions** (see below).
5. **Open the PR** against `main` using the template. Link the issue (`Fixes #12`).
6. **Review.** A maintainer reviews it; answer the comments by pushing fixes to the same branch. PRs are squash-merged, so `main` keeps one commit per change.

### Never put course material in an issue or a PR

Slides, exams and solutions belong to their authors, and they often contain names. Describe the construct that breaks, not the course: reduce it to a minimal `.tex` snippet or to synthetic data you wrote yourself. The same goes for screenshots: crop them to the broken element. No student or teacher names, emails or university identifiers.

## How to test a change

There is no automated test suite yet (adding one is welcome; see *Quality cycles*). Until then, a PR shows evidence that it works and that it breaks nothing else:

- **Run the script on a real subject folder** of yours, before and after the change, and compare the outputs. Do not commit that folder.
- **Scripts that produce files** (`build.py`, `kindle.py`): compare the outputs before and after on every topic, not only the one you fixed. For `kindle.py`, for example, count the images in each EPUB and look for LaTeX leaking into the text:

  ```sh
  for f in old/*.epub; do n=$(basename "$f"); a=$(unzip -l "$f" | grep -c '\.png'); b=$(unzip -l "new/$n" | grep -c '\.png'); [ "$a" != "$b" ] && echo "$n $a -> $b"; done
  unzip -p new/topic01.epub '*.xhtml' | sed 's/<[^>]*>//g' | grep -c '\\[a-zA-Z]\|\$'   # must not grow
  ```

  Then explain every topic whose numbers changed in the PR description.
- **Rendering fixes:** check on the real device or viewer if you can (Kindle, PDF viewer), and say in the PR whether you did.
- **Changes to `SKILL.md`** (the agent's instructions): run the affected step on a subject and say what changed in the result. Instructions cost tokens on every run: remove at least as much as you add whenever you can.
- **All three platforms.** The scripts run on macOS, Linux and Windows. Use `os.path` and `subprocess` with argument lists, never shell strings, and say in the PR which platforms you tested.

## Style

- Scripts print **short reports**, never logs: the agent reads their output, and every line costs tokens.
- Python 3.10+, standard library plus what `_env.py` installs. A new dependency needs a reason in the PR.
- Comments say *why*, not *what*. If a workaround exists because of a tool (tex4ebook, dvisvgm, a Kindle), say which one and what breaks without it.
- Commit messages: `<file or area>: <what changes>` in the present tense, with a body that explains the problem when it is not obvious (`kindle.py: simple math inside preamble macros as text`).
- A change in behaviour bumps `version` in `plugins/setup-study/.claude-plugin/plugin.json` (minor for new features or rules, patch for fixes). Pure docs changes do not.

## Quality cycles

Fixes that arrive one at a time leave gaps. So every **two months**, and before each exam season (December and May), there is a quality cycle. Open an issue titled `Quality cycle YYYY-MM` with this checklist, and do the work through ordinary PRs that link to it:

- [ ] **Run the whole pipeline** on at least two subjects of different kinds (one with code, one with formulas or diagrams), from scratch and as an incremental re-run. Note the time, the tokens if you can, and anything that went wrong.
- [ ] **Triage the open issues:** close the fixed ones, label the rest, pick the ones that hurt most.
- [ ] **Look for patterns:** a bug that came back, a workaround that is now copied in three places, a rule in `SKILL.md` that agents keep ignoring. Each is a PR candidate.
- [ ] **Cut what is not needed:** dead code, rules nobody relies on, instructions that say the same thing twice.
- [ ] **Measure performance** (next section) and compare it with the last cycle.
- [ ] **Update the dependencies** (TeX Live, tex4ebook, markitdown, Pillow) and check that nothing broke.
- [ ] **Write down the outcome** in the issue: what changed, what was measured, what is left for the next cycle.

## Performance, and whether to rewrite the scripts in Rust

Rust is faster than Python at running code. The question is whether *our* code is what we wait for. Measure before rewriting anything:

```sh
# The scripts re-run themselves inside a venv (_env.py): profile the venv's Python directly
~/.local/share/markitdown-venv/bin/python -m cProfile -o k.prof scripts/kindle.py <subject> T09
python -c "import pstats; pstats.Stats('k.prof').sort_stats('tottime').print_stats(10)"
```

On Windows the venv lives in `%LOCALAPPDATA%\setup-study\venv`.

**First measurement (December 2026, `kindle.py`, one 24-page topic, macOS):** 15.1 s in total.

| Where the time goes | Time | Share |
|---|---|---|
| waiting for pdflatex, tex4ebook, dvisvgm and rsvg-convert | ~13.5 s | ~90 % |
| Pillow encoding and quantizing PNGs (already C code) | ~1.2 s | ~8 % |
| our own Python (regexes, parsing, file handling) | < 0.3 s | < 2 % |

Rewriting `kindle.py` in Rust would save at most the last row: under 0.3 s out of 15 s. In exchange, contributors would need a Rust toolchain, the cross-platform bootstrap of `_env.py` would have to be rebuilt, and we would have to ship a binary for each platform. **Decision for now: stay in Python.** Look for the speed where the time actually goes:

- **Run topics in parallel.** Topics are independent, so a process pool over the external tools would scale with the CPU cores.
- **Skip unchanged work.** Cache by the hash of each topic's `.tex`, as `prepare.py` already does with its sources.
- **Call the external tools less often.** One topic starts about 110 subprocesses: check which of them could be batched into one run.

Revisit the decision in each quality cycle. Rust (or another compiled language) is worth a PR when a profile shows **our own code above ~30 % of a script's time** on a realistic subject. The PR must include the profile, a before/after benchmark, and a plan for building on macOS, Linux and Windows.

## Questions

Open an issue or a draft PR. A half-finished PR with a clear description is better than a perfect fix nobody hears about.
