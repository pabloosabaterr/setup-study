"""Consistency check of a subject folder, printed as a short list of problems
(nothing to read by hand). Run it after the summaries, after the mega exam
and at the start of a re-run.

Usage: python check.py <subject_dir>

Paths: config, bank and sources in <subject>/.study/, PDFs in <subject>/pdf/.
Checks:
- every in-scope topic in study.json has latex/summaries/<name>.tex,
  <name>_key.md and pdf/summaries/<name>.pdf, and the PDF is not older than
  the .tex; every in-scope id has a "## <id>" section in question_bank.md;
- .study/latex/ holds only sources (no PDFs, no aux files: compile with
  build.py, not latexmk by hand);
- mega exam vs solutions, part by part: same number of questions, same
  titles in the open parts, one key item per multiple-choice question, and
  numbering restarting at 1 in every part (\\setcounter{q}{0});
- questions that ask to draw (draw, sketch, timeline, diagram, Gantt, and
  the Spanish/Portuguese words) whose solution has no drawing;
- lines of summaries and solutions with 3+ arrows in running text (outside
  drawings, tables, code and display math): draw them (flow, seq, table, pkt);
- summaries with a numbered list of 3+ steps in a (sub)section that has no
  drawing of its own (a slide crop does not count): draw each step;
- summaries with closing sections the student does not read ("to memorise",
  "worked examples", "common/typical mistakes"): delete them.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout  # noqa: E402

AUX = (".aux", ".log", ".fls", ".fdb_latexmk", ".out", ".toc", ".synctex.gz", ".bbl", ".blg")
DRAW = re.compile(r"\b(draw|sketch|timeline|diagram|gantt|dibuj\w*|esquema|diagrama|desenh\w*|cronograma)\b", re.I)
PICTURE = re.compile(r"\\begin\{(tikzpicture|gantt)\}|\\slidefig|\\includegraphics|\\adjincludegraphics")
QCMD = re.compile(r"\\(Q|MC)\{([^}]*)\}")
ARROW = re.compile(r"\\(?:to|rightarrow|longrightarrow|leftrightarrow|ra|mapsto)(?![A-Za-z])|→|↔|-->")
NOPROSE = re.compile(r"\\begin\{(tikzpicture|gantt|seq|pkt|tabular\*?|tabularx|longtable|lstlisting|verbatim|"
                     r"equation\*?|align\*?|gather\*?)\}.*?\\end\{\1\}|(?<!\\)\\\[.*?\\\]|(?<!\\)%[^\n]*|\\slidefig[^\n]*", re.S)

problems = []


def warn(msg):
    problems.append(msg)


def body(path):
    t = open(path, encoding="utf-8").read()
    i = t.find("\\begin{document}")
    return t[i:] if i >= 0 else t


def parts(text):
    """[(title, text)] split at \\section*{...} (text before the first one dropped)."""
    heads = list(re.finditer(r"\\section\*?\{([^}]*)\}", text))
    return [(m.group(1), text[m.end(): heads[k + 1].start() if k + 1 < len(heads) else len(text)])
            for k, m in enumerate(heads)]


def questions(text):
    """[(cmd, title, body)] of the \\Q / \\MC questions in text."""
    ms = list(QCMD.finditer(text))
    return [(m.group(1), m.group(2), text[m.end(): ms[k + 1].start() if k + 1 < len(ms) else len(text)])
            for k, m in enumerate(ms)]


def check_layout(base):
    """PDFs or aux files in latex/: someone compiled without build.py."""
    for root, _, files in os.walk(os.path.join(base, "latex")):
        for f in files:
            if f.lower().endswith(".pdf") or f.endswith(AUX):
                rel = os.path.relpath(os.path.join(root, f), base)
                warn(f"{rel} inside latex/: delete it and compile with build.py")


def check_topics(base):
    sj = os.path.join(base, "study.json")
    if not os.path.exists(sj):
        warn("no study.json")
        return
    cfg = json.load(open(sj, encoding="utf-8"))
    bank_path = os.path.join(base, "question_bank.md")
    bank = open(bank_path, encoding="utf-8").read() if os.path.exists(bank_path) else None
    if bank is None:
        warn("no question_bank.md")
    for t in cfg.get("topics", []):
        if not t.get("in_scope"):
            continue
        name, tid = t.get("name"), t.get("id")
        if not name or not tid:
            warn(f"topic without name/id in study.json: {t.get('title')}")
            continue
        tex = os.path.join(base, "latex", "summaries", name + ".tex")
        key = os.path.join(base, "latex", "summaries", name + "_key.md")
        pdf = os.path.join(os.path.dirname(base), "pdf", "summaries", name + ".pdf")
        for p, what in ((tex, ".tex"), (key, "_key.md"), (pdf, "PDF")):
            if not os.path.exists(p):
                warn(f"{tid}: missing {what} ({os.path.relpath(p, base)})")
        if os.path.exists(tex) and os.path.exists(pdf) and os.path.getmtime(tex) > os.path.getmtime(pdf) + 1:
            warn(f"{tid}: PDF older than its .tex (recompile {name}.tex)")
        src = os.path.join(base, t.get("file", ""))
        if t.get("file") and not os.path.exists(src):
            warn(f"{tid}: text file not found: {t['file']}")
        if bank is not None and not re.search(rf"^## {re.escape(tid)}\b", bank, re.M):
            warn(f"{tid}: no '## {tid}' section in question_bank.md")


def arrows_in_prose(path, label):
    """Lines with 3+ arrows outside drawings/tables/code: a structure written as prose."""
    t = open(path, encoding="utf-8").read()
    start = max(t.find("\\begin{document}"), 0)
    # blank out the preamble and non-prose regions but keep the newlines, so line numbers stay right
    t = re.sub(r"[^\n]", " ", t[:start]) + t[start:]
    t = NOPROSE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), t)
    hits = [(n, len(ARROW.findall(line))) for n, line in enumerate(t.split("\n"), 1)]
    hits = [(n, k) for n, k in hits if k >= 3]
    if hits:
        shown = ", ".join(f"{n} ({k})" for n, k in hits[:8]) + (" ..." if len(hits) > 8 else "")
        warn(f"{label}: {len(hits)} line(s) with 3+ arrows in prose, draw them (flow/seq/table/pkt): lines {shown}")


def check_arrows(base):
    sdir = os.path.join(base, "latex", "summaries")
    if os.path.isdir(sdir):
        for f in sorted(os.listdir(sdir)):
            if f.endswith(".tex"):
                arrows_in_prose(os.path.join(sdir, f), f)
    so = os.path.join(base, "latex", "mega_exam_solutions.tex")
    if os.path.exists(so):
        arrows_in_prose(so, "mega_exam_solutions.tex")


DRAWN = re.compile(r"\\begin\{(tikzpicture|gantt|seq|pkt|steps)\}|\\v?flow\{")
HEADING = re.compile(r"^\\(?:sub)?section\*?\{", re.M)


def steps_in_prose(path, label):
    """(Sub)sections with a numbered list of 3+ items and no drawing: steps told in prose."""
    t = open(path, encoding="utf-8").read()
    start = max(t.find("\\begin{document}"), 0)
    t = t[start:]
    cuts = [m.start() for m in HEADING.finditer(t)] + [len(t)]
    bad = []
    for a, b in zip(cuts, cuts[1:]):
        block = t[a:b]
        for m in re.finditer(r"\\begin\{enumerate\}(.*?)\\end\{enumerate\}", block, re.S):
            if len(re.findall(r"\\item\b", m.group(1))) >= 3 and not DRAWN.search(block):
                head = block.split("\n", 1)[0]
                title = re.sub(r"^\\(?:sub)?section\*?\{|\}\s*(\\label\{[^}]*\}\s*)?$", "", head) if HEADING.match(head) else ""
                bad.append(title or f"line {t[:a].count(chr(10)) + 1}")
                break
    if bad:
        warn(f"{label}: steps in prose with no drawing, draw each step (steps/seq/flow): " + "; ".join(bad[:6])
             + (" ..." if len(bad) > 6 else ""))


def check_steps(base):
    sdir = os.path.join(base, "latex", "summaries")
    if os.path.isdir(sdir):
        for f in sorted(os.listdir(sdir)):
            if f.endswith(".tex"):
                steps_in_prose(os.path.join(sdir, f), f)


CLOSING = re.compile(r"\\section\*?\{([^}]*(memori[sz]e|worked example|mistakes|confusions|pitfalls)[^}]*)\}", re.I)


def check_closing(base):
    sdir = os.path.join(base, "latex", "summaries")
    if os.path.isdir(sdir):
        for f in sorted(os.listdir(sdir)):
            if f.endswith(".tex"):
                heads = [m.group(1) for m in CLOSING.finditer(open(os.path.join(sdir, f), encoding="utf-8").read())]
                if heads:
                    warn(f"{f}: sections nobody reads, delete them: " + "; ".join(heads))


def check_exam(base):
    ex = os.path.join(base, "latex", "mega_exam.tex")
    so = os.path.join(base, "latex", "mega_exam_solutions.tex")
    if not (os.path.exists(ex) and os.path.exists(so)):
        return
    eparts = [(t, x) for t, x in parts(body(ex)) if QCMD.search(x)]
    sparts = parts(body(so))
    # solution parts that hold answers: \Q titles or a key list
    sparts = [(t, x) for t, x in sparts if QCMD.search(x) or re.search(r"^\\item\b", x, re.M)]
    if len(eparts) != len(sparts):
        warn(f"mega exam has {len(eparts)} question parts, solutions {len(sparts)}")
    for k, ((et, ex_t), (st, so_t)) in enumerate(zip(eparts, sparts), 1):
        qs = questions(ex_t)
        mc = all(c == "MC" for c, _, _ in qs)
        if k > 1 and "\\setcounter{q}{0}" not in ex_t[:300]:
            warn(f"exam part '{et}' does not restart numbering (\\setcounter{{q}}{{0}} after its heading)")
        if mc:
            items = len(re.findall(r"^\\item\b", so_t, re.M))
            if items != len(qs):
                warn(f"part '{et}': {len(qs)} multiple-choice questions, {items} explained answers in the solutions")
            continue
        if k > 1 and "\\setcounter{q}{0}" not in so_t[:300]:
            warn(f"solutions part '{st}' does not restart numbering")
        sq = questions(so_t)
        if len(sq) != len(qs):
            warn(f"part '{et}': {len(qs)} questions in the exam, {len(sq)} in the solutions")
        for n, ((_, title, qbody), sol) in enumerate(zip(qs, sq), 1):
            if title.strip() != sol[1].strip():
                warn(f"part '{et}' Q{n}: exam '{title}' vs solutions '{sol[1]}'")
            if DRAW.search(qbody) and not PICTURE.search(sol[2]):
                warn(f"part '{et}' Q{n} ({title}) asks to draw; its solution has no drawing")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    base = layout.work_dir(sys.argv[1])   # .study/
    check_layout(base)
    check_topics(base)
    check_exam(base)
    check_arrows(base)
    check_steps(base)
    check_closing(base)
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems:
            print("  - " + p)
        sys.exit(1)
    print("check: all consistent")


if __name__ == "__main__":
    main()
