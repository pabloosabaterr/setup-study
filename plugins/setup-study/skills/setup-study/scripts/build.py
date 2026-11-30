"""Compile .tex files with latexmk and print only what matters, so nobody has
to read the .log. Works on macOS, Linux and Windows (latexmk needs Perl:
included in TeX Live; with MiKTeX install Strawberry Perl).

Usage: python build.py <file.tex> [<file.tex> ...] [--figs | --pages 3,7-9] [--keep]

- A .tex under <subject>/.study/latex/<dir>/ is compiled into
  <subject>/pdf/<dir>/ (PDFs never go next to the sources); anywhere else,
  next to the .tex.
- Afterwards the aux files are removed (latexmk -c), unless --keep.
- Report per file: OK/FAILED, pages, errors with their source line,
  undefined references/citations, overfull boxes over 10pt with their lines.
- --figs: also write PNG sheets (2x2) of the pages with included figures;
  --pages SPEC: sheets of those pages (use it for TikZ drawings). The sheet
  paths are printed: Read them to check the drawings.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

OVERFULL = re.compile(r"^Overfull \\hbox \(([\d.]+)pt too wide\).*lines? (\d+)")
UNDEF = re.compile(r"LaTeX Warning: (Reference|Citation) `([^']+)' .*undefined")
OUTPUT = re.compile(r"Output written on .*\((\d+) pages?")


def outdir_for(tex):
    """<subject>/.study/latex/<dir>/x.tex -> <subject>/pdf/<dir>/ (also the
    pre-0.7 layout <subject>/latex/<dir>/ -> <subject>/pdf/<dir>/)."""
    d = os.path.dirname(os.path.abspath(tex))
    parts = d.split(os.sep)
    if "latex" in parts:
        k = len(parts) - 1 - parts[::-1].index("latex")
        root = parts[:k - 1] if k > 0 and parts[k - 1] == ".study" else parts[:k]
        target = os.sep.join(root + ["pdf"] + parts[k + 1:])
        return os.path.relpath(target, d)
    return "."


def latexmk(args, cwd):
    return subprocess.run(["latexmk"] + args, cwd=cwd, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          encoding="utf-8", errors="replace", timeout=900)


def report(log_path):
    if not os.path.exists(log_path):
        return None, ["no .log produced"], [], []
    lines = open(log_path, encoding="utf-8", errors="replace").read().split("\n")
    pages, errors, undef, over = None, [], set(), []
    for i, l in enumerate(lines):
        m = OUTPUT.search(l)
        if m:
            pages = int(m.group(1))
        if l.startswith("!"):
            where = next((x.strip() for x in lines[i + 1:i + 8] if re.match(r"^l\.\d+", x)), "")
            errors.append(f"{l[2:].strip()}  [{where[:70]}]")
        m = UNDEF.search(l)
        if m:
            undef.add(f"{m.group(1).lower()} {m.group(2)}")
        m = OVERFULL.search(l)
        if m and float(m.group(1)) > 10:
            over.append(f"{float(m.group(1)):.0f}pt at line {m.group(2)}")
    return pages, errors, sorted(undef), over


def main():
    argv = sys.argv[1:]
    keep = "--keep" in argv
    figs = "--figs" in argv
    pages_spec = None
    if "--pages" in argv:
        pages_spec = argv[argv.index("--pages") + 1]
    texs = [a for a in argv if a.endswith(".tex")]
    if not texs:
        sys.exit(__doc__)
    failed = 0
    for tex in texs:
        tex = os.path.abspath(tex)
        cwd, name = os.path.dirname(tex), os.path.basename(tex)
        out = outdir_for(tex)
        os.makedirs(os.path.join(cwd, out), exist_ok=True)
        opts = [f"-outdir={out}", "-auxdir=."]
        try:
            r = latexmk(["-pdf", "-interaction=nonstopmode", "-silent"] + opts + [name], cwd)
            code = r.returncode
        except FileNotFoundError:
            sys.exit("latexmk not found: install TeX Live / MacTeX / MiKTeX (+ Perl)")
        except subprocess.TimeoutExpired:
            code = -1
        base = os.path.splitext(name)[0]
        pages, errors, undef, over = report(os.path.join(cwd, base + ".log"))
        pdf = os.path.normpath(os.path.join(cwd, out, base + ".pdf"))
        ok = code == 0 and not errors
        failed += not ok
        print(f"{'OK' if ok else 'FAILED'} {name} -> {os.path.relpath(pdf)}" + (f" ({pages} p.)" if pages else ""))
        for e in errors[:10]:
            print("  error: " + e)
        for u in undef[:10]:
            print("  undefined " + u)
        for o in over[:10]:
            print("  overfull " + o)
        if len(over) > 10:
            print(f"  ... {len(over) - 10} more overfull boxes")
        if ok and not keep:
            latexmk(["-c"] + opts + [name], cwd)
        if ok and (figs or pages_spec):
            import pages as pg
            prefix = os.path.join(_tmpdir(), base + "_figs")
            cmd = [sys.executable, pg.__file__, "figsheet", pdf, prefix]
            if pages_spec:
                cmd += ["--pages", pages_spec]
            subprocess.run(cmd)
    sys.exit(1 if failed else 0)


def _tmpdir():
    import tempfile
    d = os.path.join(tempfile.gettempdir(), "setup-study")
    os.makedirs(d, exist_ok=True)
    return d


if __name__ == "__main__":
    main()
