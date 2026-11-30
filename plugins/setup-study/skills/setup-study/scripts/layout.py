"""Where things live in a subject folder.

The student sees only the inputs (slides, exams) and pdf/. Everything else
(config, map, bank, converted text, page images, LaTeX sources) is in the
hidden work folder .study/:

  <subject>/
    <topics>/ <exams>/       inputs, untouched
    pdf/                     summaries/<name>.pdf, mega_exam*.pdf
    .study/                  study.json, STUDY.md, question_bank.md, bank/,
                             md/, dedup/, pages/, exams/{md,clean,pages}/,
                             latex/, _review.txt, _changes.txt
"""
import os
import subprocess

WORK = ".study"


def work_dir(subject):
    return os.path.join(os.path.abspath(subject), WORK)


def pdf_dir(subject):
    return os.path.join(os.path.abspath(subject), "pdf")


def subject_of(path):
    """Subject folder of any path inside it (the parent of .study), or None."""
    parts = os.path.abspath(path).split(os.sep)
    if WORK in parts:
        return os.sep.join(parts[:len(parts) - 1 - parts[::-1].index(WORK)])
    return None


def make_work(subject):
    """Create .study/ and hide it on Windows (dot folders are already hidden
    on macOS and Linux)."""
    w = work_dir(subject)
    new = not os.path.isdir(w)
    os.makedirs(w, exist_ok=True)
    if new and os.name == "nt":
        subprocess.run(["attrib", "+h", w], capture_output=True)
    return w
