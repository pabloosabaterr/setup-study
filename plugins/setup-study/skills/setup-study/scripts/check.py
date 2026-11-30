"""Consistency check of a subject folder, printed as a short list of problems
(nothing to read by hand). Run it after the summaries, after the mega exam
and at the start of a re-run.

Usage: python check.py <subject_dir> [--fix-layout]

Paths: config, bank and sources in <subject>/.study/, PDFs in <subject>/pdf/.
Checks:
- the folder uses the .study/ layout (else: run migrate.py);
- every in-scope topic in study.json has latex/summaries/<name>.tex,
  <name>_key.md and pdf/summaries/<name>.pdf, and the PDF is not older than
  the .tex; every in-scope id has a "## <id>" section in question_bank.md;
- .study/latex/ holds only sources (no PDFs, no aux files); --fix-layout
  moves PDFs to the same path under pdf/ and deletes aux files;
- mega exam vs solutions, part by part: same number of questions, same
  titles in the open parts, one key item per multiple-choice question, and
  numbering restarting at 1 in every part (\\setcounter{q}{0});
- questions that ask to draw (draw, sketch, timeline, diagram, Gantt, and
  the Spanish/Portuguese words) whose solution has no drawing.
"""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout  # noqa: E402

AUX = (".aux", ".log", ".fls", ".fdb_latexmk", ".out", ".toc", ".synctex.gz", ".bbl", ".blg")
DRAW = re.compile(r"\b(draw|sketch|timeline|diagram|gantt|dibuj\w*|esquema|diagrama|desenh\w*|cronograma)\b", re.I)
PICTURE = re.compile(r"\\begin\{(tikzpicture|gantt)\}|\\slidefig|\\includegraphics|\\adjincludegraphics")
QCMD = re.compile(r"\\(Q|MC)\{([^}]*)\}")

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


def check_layout(base, fix):
    subject = os.path.dirname(base)
    old = [x for x in ("study.json", "question_bank.md", "STUDY.md", "latex", "dedup", "md", "pages")
           if os.path.exists(os.path.join(subject, x))]
    if old:
        warn(f"old layout ({', '.join(old)} at the top): run migrate.py <subject> <exams_dir>")
    latex = os.path.join(base, "latex")
    if not os.path.isdir(latex):
        return
    for root, _, files in os.walk(latex):
        for f in files:
            p = os.path.join(root, f)
            if f.lower().endswith(".pdf"):
                dst = os.path.join(subject, "pdf", os.path.relpath(p, latex))
                if fix:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.move(p, dst)
                    print(f"moved {os.path.relpath(p, subject)} -> {os.path.relpath(dst, subject)}")
                else:
                    warn(f"PDF inside latex/: {os.path.relpath(p, base)} (run with --fix-layout)")
            elif f.endswith(AUX) or f == ".DS_Store":
                if fix:
                    os.remove(p)
                else:
                    warn(f"aux file in latex/: {os.path.relpath(p, base)} (run with --fix-layout)")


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
    check_layout(base, "--fix-layout" in sys.argv)
    check_topics(base)
    check_exam(base)
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems:
            print("  - " + p)
        sys.exit(1)
    print("check: all consistent")


if __name__ == "__main__":
    main()
