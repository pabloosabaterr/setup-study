"""Convert topic slides and past exams to text with markitdown, dedup the
slides, clean the exams and render every page to PNG. Incremental: only
(re)converts sources that are new or newer than their output. Works on macOS,
Linux and Windows (no bash, no external PDF tools).

Usage: python prepare.py <subject_dir> <exams_dir> [topics_dir] [--dry-run]
  topics_dir: defaults to the loose PDF/PPTX/DOCX files in <subject_dir>.
  --dry-run: only list the sources that are new or changed; write nothing.

Output: everything goes to the hidden work folder <subject_dir>/.study/
(the inputs are never touched; see layout.py):
  md/<topic>.md         raw markitdown of each topic
  dedup/<topic>.txt     no blank lines, bullets, page numbers or repeated
                        lines, with "=== p N ===" before each PDF page
  exams/md/             raw markitdown of each exam (path flattened with _)
  exams/clean/          exams without blank lines, name/student-no. headers,
                        repeated whitespace or headers common to most exams
  pages/<topic>/        slides.pdf (link or copy of the source PDF), p-NN.png
                        (one image per page, 80 dpi) and index.txt (per page
                        words, images, shapes, FIG = probably a figure)
  exams/pages/<exam>/p-NN.png   every exam page (100 dpi)
  (<topic> in pages/ is the file name with every byte outside [A-Za-z0-9._-]
  replaced by _, so LaTeX can use the path)
  _review.txt           sources with no text (scans, photos) to read by hand
  _changes.txt          what was new or changed in this run (empty = nothing)

It prints a short report: what changed, what to read by hand, and totals.
"""
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402

_env.ensure()

import layout  # noqa: E402
import pages  # noqa: E402

PAGES_PY = os.path.abspath(pages.__file__)
DOCS = (".pdf", ".pptx", ".docx")
IMAGES = (".jpg", ".jpeg", ".png", ".heic")
HEADER = re.compile(r"^(NOME|NOMBRE|NAME)\b|^N(º|\.|o)? *(Aluno|Alumno|Student)|^_+$", re.I)


def status(out, src):
    """'new' or 'changed' if out must be (re)built from src, else None."""
    if not os.path.exists(out):
        return "new"
    if os.path.getmtime(src) > os.path.getmtime(out):
        return "changed"
    return None


def safe(name):
    # Byte-wise, like `tr -c` in earlier versions: keeps existing folder names.
    ok = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")
    return "".join(chr(b) if b in ok else "_" for b in name.encode("utf-8"))


def natural(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


_md = None


def markitdown(src):
    global _md
    if _md is None:
        from markitdown import MarkItDown
        _md = MarkItDown()
    return _md.convert(src).text_content


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def link_or_copy(src, dst):
    if os.path.lexists(dst):
        try:
            if os.path.samefile(src, dst):
                return
        except OSError:
            pass
        os.remove(dst)
    for make in (os.symlink, os.link):  # symlinks need privileges on Windows
        try:
            make(src, dst)
            return
        except (OSError, NotImplementedError):
            pass
    shutil.copy2(src, dst)


def render_all(pdf, out, dpi):
    first = os.path.join(out, "p-01.png")
    if not status(first, pdf):
        return
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    pages.render_pages(pdf, dpi, os.path.join(out, "p-{:02d}.png"))


def words(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return len(f.read().split())


def dry_run(subject, exams, slides):
    work = layout.work_dir(subject)
    pending = []
    for f in sorted(os.listdir(slides), key=natural):
        if f.lower().endswith(DOCS) and not f.lower().startswith(("mega_exam", "topic")):
            s = status(os.path.join(work, "dedup", os.path.splitext(f)[0] + ".txt"), os.path.join(slides, f))
            if s:
                pending.append(f"TOPIC {s}: {f}")
    skip = {os.path.join(exams, d) for d in ("md", "clean", "pages")}
    for root, dirs, files in os.walk(exams):
        dirs[:] = [d for d in dirs if os.path.join(root, d) not in skip]
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), exams)
            n = os.path.splitext(rel.replace(os.sep, "_").replace("/", "_"))[0]
            if f.lower().endswith(DOCS):
                s = status(os.path.join(work, "exams", "clean", n + ".md"), os.path.join(root, f))
                if s:
                    pending.append(f"EXAM {s}: {rel}")
    print("== New or changed sources:" + ("" if pending else " none"))
    for p in pending:
        print("  " + p)


def main():
    dry = "--dry-run" in sys.argv
    if dry:
        sys.argv.remove("--dry-run")
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    subject = os.path.abspath(sys.argv[1])
    exams = os.path.abspath(sys.argv[2])
    slides = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else subject
    if os.path.exists(os.path.join(subject, "study.json")) and \
            not os.path.exists(os.path.join(layout.work_dir(subject), "study.json")):
        sys.exit("old layout (study.json at the top): run migrate.py <subject> <exams_dir> first")
    if dry:
        return dry_run(subject, exams, slides)
    base = layout.make_work(subject)          # .study/
    exams_out = os.path.join(base, "exams")   # .study/exams/
    review_path = os.path.join(base, "_review.txt")
    review = open(review_path, encoding="utf-8").read().splitlines() if os.path.exists(review_path) else []
    changes = []

    def flag(line):
        if line not in review:
            review.append(line)

    # --- Topics ---------------------------------------------------------------
    for d in ("md", "dedup", "pages"):
        os.makedirs(os.path.join(base, d), exist_ok=True)
    sources = sorted((f for f in os.listdir(slides)
                      if f.lower().endswith(DOCS) and not f.lower().startswith(("mega_exam", "topic"))
                      and os.path.isfile(os.path.join(slides, f))), key=natural)
    for f in sources:
        src = os.path.join(slides, f)
        n = os.path.splitext(f)[0]
        md = os.path.join(base, "md", n + ".md")
        dd = os.path.join(base, "dedup", n + ".txt")
        s = status(dd, src)
        if not s:
            # Source unchanged but pages.py updated: redo only the dedup.
            if status(dd, PAGES_PY) and os.path.exists(md):
                pages.dedup(md, dd)
        else:
            try:
                write(md, markitdown(src))
            except Exception as e:  # noqa: BLE001
                flag(f"FAILED topic: {src} ({type(e).__name__})")
                continue
            pages.dedup(md, dd)
            changes.append(f"TOPIC {s}: {dd}")
            if words(dd) < 50:
                flag(f"NO TEXT topic ({words(dd)} words): {src}")
        if f.lower().endswith(".pdf"):
            pd = os.path.join(base, "pages", safe(n))
            render_all(src, pd, 80)
            link_or_copy(src, os.path.join(pd, "slides.pdf"))
            idx = os.path.join(pd, "index.txt")
            if status(idx, src) or status(idx, PAGES_PY):
                try:
                    pages.index(src, idx)
                except Exception:  # noqa: BLE001
                    write(idx, "# index failed: look at every page\n")

    # --- Exams ----------------------------------------------------------------
    for d in ("md", "clean", "pages"):
        os.makedirs(os.path.join(exams_out, d), exist_ok=True)
    # md/clean/pages inside the exams folder: outputs of versions before 0.7
    skip = {os.path.join(exams, d) for d in ("md", "clean", "pages")}
    found = []
    for root, dirs, files in os.walk(exams):
        dirs[:] = [d for d in dirs if os.path.join(root, d) not in skip]
        for f in files:
            found.append(os.path.relpath(os.path.join(root, f), exams))
    for rel in sorted(found, key=lambda r: r.replace(os.sep, "/")):
        src = os.path.join(exams, rel)
        n = os.path.splitext(rel.replace(os.sep, "_").replace("/", "_"))[0]
        low = rel.lower()
        if low.endswith(DOCS):
            clean = os.path.join(exams_out, "clean", n + ".md")
            s = status(clean, src)
            if s:
                try:
                    text = markitdown(src)
                except Exception as e:  # noqa: BLE001
                    flag(f"FAILED exam: {src} ({type(e).__name__})")
                    continue
                write(os.path.join(exams_out, "md", n + ".md"), text)
                kept = [l for l in text.replace("​", "").split("\n")
                        if l.strip() and not HEADER.search(l.strip())]
                write(clean, "\n".join(kept) + "\n")
                changes.append(f"EXAM {s}: {clean}")
                if words(clean) < 50:
                    flag(f"NO TEXT exam ({words(clean)} words): {src} -> read {os.path.join(exams_out, 'pages', n)}")
            if low.endswith(".pdf"):
                render_all(src, os.path.join(exams_out, "pages", n), 100)
        elif low.endswith(IMAGES):
            line = f"IMAGE exam: {src}"
            if line not in review:
                flag(line)
                changes.append(f"EXAM new (image): {src}")

    # Collapse whitespace and drop headers repeated across exams (whole set).
    pages.exams(os.path.join(exams_out, "clean"))

    write(os.path.join(base, "_changes.txt"), "".join(c + "\n" for c in changes))
    write(review_path, "".join(r + "\n" for r in review))

    n_topics = len(os.listdir(os.path.join(base, "dedup")))
    clean_dir = os.path.join(exams_out, "clean")
    n_exams = len([f for f in os.listdir(clean_dir) if f.endswith(".md")])
    print(f"== {n_topics} topic texts in dedup/, {n_exams} clean exams in {os.path.relpath(clean_dir, base)}/")
    print("== Changes in this run:" + ("" if changes else " none"))
    for c in changes:
        print("  " + c)
    print("== To read by hand:" + ("" if review else " none"))
    for r in review:
        print("  " + r)


if __name__ == "__main__":
    main()
