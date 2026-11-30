"""Move a subject folder made by setup-study < 0.7 to the current layout: the
student sees only the inputs and pdf/; everything else goes to the hidden
work folder .study/ (see layout.py). Safe to run twice.

Usage: python migrate.py <subject_dir> <exams_dir>

- study.json, STUDY.md, question_bank.md, bank/, md/, dedup/, pages/,
  latex/, _review.txt, _changes.txt  ->  .study/
- <exams_dir>/md, clean, pages      ->  .study/exams/
- PDFs inside latex/                ->  pdf/ (same relative path); aux files deleted
- STUDY.md: paths rewritten to be relative to .study/ (pdf/ -> ../pdf/,
  <exams>/clean -> exams/clean, inputs -> ../<input>/); review it afterwards.
Paths inside study.json (dedup/..., pages/...) stay valid: they are relative
to .study/. LaTeX paths (../../pages/...) stay valid too.
"""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout  # noqa: E402

TOP = ["study.json", "STUDY.md", "question_bank.md", "bank", "md", "dedup", "pages", "latex",
       "_review.txt", "_changes.txt"]
AUX = (".aux", ".log", ".fls", ".fdb_latexmk", ".out", ".toc", ".synctex.gz")


def move(src, dst):
    if not os.path.exists(src):
        return False
    if os.path.exists(dst):
        if os.path.isdir(src) and os.path.isdir(dst):   # merge
            for f in os.listdir(src):
                move(os.path.join(src, f), os.path.join(dst, f))
            os.rmdir(src)
            return True
        sys.exit(f"both exist, resolve by hand: {src} and {dst}")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.move(src, dst)
    return True


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    subject = os.path.abspath(sys.argv[1])
    exams = os.path.abspath(sys.argv[2])
    work = layout.make_work(subject)
    moved = []
    for name in TOP:
        if move(os.path.join(subject, name), os.path.join(work, name)):
            moved.append(name)
    for d in ("md", "clean", "pages"):
        if move(os.path.join(exams, d), os.path.join(work, "exams", d)):
            moved.append(f"{os.path.basename(exams)}/{d}")
    latex = os.path.join(work, "latex")
    pdfs = 0
    for root, _, files in os.walk(latex):
        for f in files:
            p = os.path.join(root, f)
            if f.lower().endswith(".pdf"):
                move(p, os.path.join(subject, "pdf", os.path.relpath(p, latex)))
                pdfs += 1
            elif f.endswith(AUX) or f == ".DS_Store":
                os.remove(p)

    study = os.path.join(work, "STUDY.md")
    marker = "Paths in this file are relative to `.study/`"
    if os.path.exists(study) and marker not in open(study, encoding="utf-8").read():
        t = open(study, encoding="utf-8").read()
        ex = os.path.relpath(exams, subject).replace(os.sep, "/")
        cfg = {}
        sj = os.path.join(work, "study.json")
        if os.path.exists(sj):
            cfg = json.load(open(sj, encoding="utf-8"))
        topics = (cfg.get("topics_dir") or ".").rstrip("/")
        t = re.sub(rf"`{re.escape(ex)}/(md|clean|pages)", r"`exams/\1", t)
        t = t.replace("`pdf/", "`../pdf/")
        t = t.replace("`clean/", "`exams/clean/")                 # exam tables wrote bare clean/...
        t = re.sub(r"`pages/(\d{6}_)", r"`exams/pages/\1", t)    # ...and pages/<year>_<exam>/
        t = re.sub(rf"`{re.escape(ex)}/", f"`../{ex}/", t)
        if topics != ".":
            t = re.sub(rf"`{re.escape(topics)}/", f"`../{topics}/", t)
        note = (f"> {marker} (where it lives); the PDFs are in `../pdf/`, "
                "the inputs in the subject folder (`../`).\n\n")
        lines = t.split("\n", 1)
        t = lines[0] + "\n\n" + note + (lines[1].lstrip("\n") if len(lines) > 1 else "")
        with open(study, "w", encoding="utf-8", newline="\n") as f:
            f.write(t)
        moved.append("STUDY.md paths rewritten")

    print(f"moved to .study/: {', '.join(moved) or 'nothing (already migrated)'}")
    if pdfs:
        print(f"moved {pdfs} PDFs from .study/latex/ to pdf/")
    print("visible now:", ", ".join(sorted(f for f in os.listdir(subject) if not f.startswith("."))))


if __name__ == "__main__":
    main()
