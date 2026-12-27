"""Build Kindle EPUBs of the topic summaries (step 7b): reflowable text, simple
inline math as text, TikZ drawings compiled with pdflatex (as in the PDFs) and
slide crops as grey PNGs sized in em, harder math as images, boxes as bordered
blocks, pseudocode as monospace text, a table of contents and, optionally, a
cover. Made for black-and-white e-ink readers sent the file by Send to Kindle.

Usage: python kindle.py <subject> [ID ...] [--cover] [--book] [--keep]

- No IDs: every in-scope summary of kind "topic" in study.json. Labs, problem
  sets and the mega exam are not converted (their wide tables and long
  solutions read badly reflowed).
- Output: <subject>/pdf/kindle/<name>.epub. The sources, the PDFs and
  .study/pages are never touched; the work happens in .study/kindle/<name>/
  and is deleted on success (--keep keeps it; it is always kept on failure).
- --book: also join the topics given into one EPUB, pdf/kindle/book_<first>-<last>.epub, with one
  table of contents (topics as chapters) and each topic's cover as a part page; topics whose EPUB is
  newer than their summary and this script are not rebuilt.
- --cover: also draw a plain typographic cover (for the book: the subject's short name big,
  "kindle": {"short": ...} in study.json or its initials, and the topics small) (subject, number, title, exam)
  and set it as the book cover.
- Needs pdflatex, tex4ebook and dvisvgm (TeX Live has them; MiKTeX: install
  tex4ebook) and rsvg-convert (macOS: brew install librsvg; Debian/Ubuntu: apt
  install librsvg2-bin; Windows: the librsvg binaries on PATH).
- Report per file: OK with size and image count, or FAILED with the first
  TeX errors.
"""
import collections
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

# ---------------------------------------------------------------- prepare the copy

KW = ['function', 'returns', 'return', 'persistent', 'if', 'then', 'else', 'for', 'each', 'do', 'while', 'loop',
      'until', 'end']
TT_ESC = {'\\': r'\textbackslash{}', '{': r'\{', '}': r'\}', '%': r'\%', '#': r'\#', '&': r'\&', '$': r'\$',
          '^': r'\^{}', '_': r'\_', '~': r'\~{}'}


def _group(s, i):
    """s[i] is '{' or '['; return (content, index after the closing bracket), braces balanced."""
    op, cl = s[i], '}' if s[i] == '{' else ']'
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == '\\':
            j += 2
            continue
        if c == op:
            depth += 1
        elif c == cl:
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    raise ValueError('unbalanced group at %d' % i)


def _defs(src, cmd):
    """Every \\cmd{name}{body} or \\cmd{body}: list of (name or None, body)."""
    out = []
    for m in re.finditer(re.escape(cmd) + r'(?![A-Za-z])', src):
        i = m.end()
        first, i = _group(src, i)
        if cmd == '\\lstset':
            out.append((None, first))
        else:
            body, _ = _group(src, i)
            out.append((first, body))
    return out


MATHSYM = {
    'alpha': 'α', 'beta': 'β', 'gamma': 'γ', 'delta': 'δ', 'epsilon': 'ε', 'varepsilon': 'ε', 'theta': 'θ',
    'lambda': 'λ', 'mu': 'μ', 'pi': 'π', 'rho': 'ρ', 'sigma': 'σ', 'tau': 'τ', 'phi': 'φ', 'varphi': 'φ',
    'omega': 'ω', 'Gamma': 'Γ', 'Delta': 'Δ', 'Theta': 'Θ', 'Lambda': 'Λ', 'Sigma': 'Σ', 'Phi': 'Φ',
    'Omega': 'Ω', 'ell': 'ℓ', 'leftarrow': '←', 'gets': '←', 'rightarrow': '→', 'to': '→', 'Rightarrow': '⇒',
    'Leftarrow': '⇐', 'Leftrightarrow': '⇔', 'leftrightarrow': '↔', 'implies': '⇒', 'iff': '⇔', 'mapsto': '↦',
    'le': '≤', 'leq': '≤', 'ge': '≥', 'geq': '≥', 'neq': '≠', 'ne': '≠', 'approx': '≈', 'equiv': '≡',
    'infty': '∞', 'in': '∈', 'notin': '∉', 'subset': '⊂', 'subseteq': '⊆', 'supseteq': '⊇', 'cup': '∪',
    'cap': '∩', 'setminus': '∖', 'times': '×', 'cdot': '·', 'emptyset': '∅', 'varnothing': '∅', 'land': '∧',
    'wedge': '∧', 'lor': '∨', 'vee': '∨', 'neg': '¬', 'lnot': '¬', 'models': '⊨', 'vdash': '⊢',
    'forall': '∀', 'exists': '∃', 'ldots': '…', 'dots': '…', 'cdots': '⋯', 'sum': 'Σ', 'prod': 'Π',
    'langle': '⟨', 'rangle': '⟩', 'pm': '±', 'top': '⊤', 'bot': '⊥', 'lceil': '⌈', 'rceil': '⌉',
    'lfloor': '⌊', 'rfloor': '⌋', 'mid': '|', 'vert': '|', 'star': '⋆', 'circ': '∘', 'prime': '′',
    'checkmark': '✓',
    'max': 'max', 'min': 'min', 'arg': 'arg', 'log': 'log', 'exp': 'exp',
    'quad': '  ', 'qquad': '    ', ',': ' ', ';': ' ', ':': ' ', '!': '', ' ': ' ',
    'left': '', 'right': '', 'big': '', 'Big': '', 'bigl': '', 'bigr': '', 'Bigl': '', 'Bigr': '',
    '{': '\\{', '}': '\\}', '_': '\\_', '%': '\\%', '#': '\\#', '&': '\\&', '|': '‖',
}
SYM = {'\\' + k: v for k, v in MATHSYM.items() if len(v) == 1 and ord(v) > 0xff}
SYM['minus'] = '\u2212'


def _mathtext(t):
    """Math inside pseudocode as text (tex4ebook's picture math breaks inside alltt):
    known commands to Unicode, _ and ^ to sub/superscripts, font commands kept as text."""
    def script(m):
        cmd = '\\textsubscript' if m.group(1) == '_' else '\\textsuperscript'
        return '%s{%s}' % (cmd, m.group(2) if m.group(2) is not None else m.group(3))
    t = re.sub(r'\\(?:mathit|textit|mathcal)\{((?:[^{}]|\{[^{}]*\})*)\}', r'\\textit{\1}', t)
    t = re.sub(r'\\(?:mathbf|textbf|boldsymbol)\{((?:[^{}]|\{[^{}]*\})*)\}', r'\\textbf{\1}', t)
    t = re.sub(r'\\(?:mathrm|text|textrm|mathsf|textsf|mathtt|texttt|textnormal|operatorname|mbox)\{((?:[^{}]|\{[^{}]*\})*)\}',
               r'\1', t)
    t = re.sub(r'\\([A-Za-z]+|.)', lambda m: MATHSYM.get(m.group(1), '\\' + m.group(1)
               if m.group(1) in ('textit', 'textbf', 'textsubscript', 'textsuperscript') else m.group(1)), t)
    t = re.sub(r'([_^])(?:\{((?:[^{}]|\{[^{}]*\})*)\}|(\\?.))', script, t)
    return t


HARD_MATH = re.compile(r'\\(frac|dfrac|tfrac|sqrt|sum|prod|int|binom|over|begin|hat|bar|overline|underline|vec|tilde|'
                       r'mathbb|underbrace|overbrace|stackrel|overset|underset|limits|not|substack|xrightarrow|color|'
                       r'arg\s*max|arg\s*min|cases|array|phantom|hline|mathop|widehat|dot|ddot)(?![A-Za-z])')
MATH_FONTS = {'mathit', 'textit', 'mathcal', 'mathbf', 'textbf', 'boldsymbol'}
TEXT_OK = re.compile(r'\\(?!(textit|textbf|textsubscript|textsuperscript)\{|[{}_%#&])')


def inline_math_text(t):
    """Simple inline math as text (it then scales with the reader's font size); None if it needs a picture."""
    if HARD_MATH.search(t) or re.search(r'\\(mathrm|text|operatorname|mbox|textrm)\b', t):
        return None
    # a user macro (\vn, \given...) or a $ pair that is not math (>{$\displaystyle}l<{$} in a column spec)
    # would lose its meaning as text
    if t.count('{') != t.count('}') or any(c not in MATHSYM and c not in MATH_FONTS
                                           for c in re.findall(r'\\([A-Za-z]+)', t)):
        return None
    t2 = re.sub(r'(?<![\\A-Za-z])([A-Za-z]+)', r'\\textit{\1}', t)
    t2 = re.sub(r'(?<![\\{])-', '\u2212', t2)
    r = _mathtext(t2)
    if TEXT_OK.search(r) or re.search(r'(?<!\\)[\^_]', r) or r.count('{') != r.count('}'):
        return None
    r = re.sub(r'\s*([=≤≥≠<>←→⇒⇔∈∉⊆⊂∪∩≈≡⊨])\s*', r' \1 ', r)          # spaced like math relations
    r = re.sub(r'(?<=[\w)}])\s*([+−])\s*(?=[\w(\\])', r' \1 ', r)   # binary + and −, not unary
    return re.sub(r'\s+', ' ', r).strip()


def _simplify_macro_math(pre):
    """simplify_inline_math inside the body of every \\newcommand of the preamble."""
    out, last = [], 0
    for m in re.finditer(r'\\(?:re)?newcommand\*?\{\\[A-Za-z]+\}(?:\[\d\](?:\[[^\]]*\])?)?(?=\{)', pre):
        if m.start() < last:
            continue
        try:
            body, end = _group(pre, m.end())
        except ValueError:
            continue
        out.append(pre[last:m.end()] + '{' + simplify_inline_math(body) + '}')
        last = end
    return ''.join(out) + pre[last:]


def simplify_inline_math(body):
    """Apply inline_math_text to $...$ outside pictures, display math and verbatim-like blocks."""
    keep = re.compile(r'(\\begin\{(tikzpicture|alltt|align\*?|equation\*?|gather\*?|multline\*?|lstlisting|verbatim)\}'
                      r'.*?\\end\{\2\}|\\\[.*?\\\]|\$\$.*?\$\$)', re.S)
    def conv(m):
        r = inline_math_text(m.group(1))
        return m.group(0) if r is None else '{' + r + '}'
    parts = keep.split(body)
    out = []
    i = 0
    while i < len(parts):
        out.append(re.sub(r'(?<![\\$])\$([^$]+?)(?<!\\)\$(?!\$)', conv, parts[i]))
        if i + 1 < len(parts):
            out.append(parts[i + 1])   # the kept block; parts[i + 2] is the env-name group
        i += 3
    return ''.join(out)


class Listings:
    """lstlisting/lstinline -> alltt/texttt: tex4ebook's picture math breaks listings with mathescape."""

    def __init__(self, src):
        sets = _defs(src, '\\lstset')
        named = _defs(src, '\\lstdefinestyle') + _defs(src, '\\lstdefinelanguage')
        allopts = ' '.join(b for _, b in sets + named)
        def has_math(b):
            return re.search(r'mathescape(?!\s*=\s*false)', b) is not None
        self.global_math = any(has_math(b) for _, b in sets)
        self.named_math = {n: has_math(b) for n, b in named}
        self.bold = any('keywordstyle' in b for _, b in sets)
        self.lit = {}
        for k, v in re.findall(r'\{([^{}]+)\}\{\{(.*?)\}\}\d', allopts):
            m = re.fullmatch(r'\$(.*)\$', v)
            self.lit[k] = _mathtext(m.group(1)) if m else v
        m = re.search(r'escapechar\s*=\s*(.)', allopts)
        self.escchar = m.group(1) if m else None
        m = re.search(r'escapeinside\s*=\s*\{\{(.*?)\}\{(.*?)\}\}', allopts)
        self.escin = (m.group(1), m.group(2)) if m else None
        m = re.search(r'moredelim\s*=\s*\*\*?\[is\]\[[^\]]*\]\{(.)\}\{(.)\}', allopts)
        self.delim = (m.group(1), m.group(2)) if m else None
        kws = set(KW)
        for grp in re.findall(r'morekeywords\s*=\s*\{([^{}]*)\}', allopts):
            kws.update(w.strip() for w in grp.split(',') if w.strip())
        self.kw = re.compile(r'(?<![\w\\])(%s)(?!\w)' % '|'.join(sorted(map(re.escape, kws), key=len, reverse=True)))

    def _plain(self, t, bold):
        keys = sorted(self.lit, key=len, reverse=True)
        pieces = re.split('(%s)' % '|'.join(map(re.escape, keys)), t) if keys else [t]
        out = []
        for p in pieces:
            if p in self.lit:
                out.append(self.lit[p])
                continue
            p = ''.join(TT_ESC.get(c, c) for c in p)
            if bold:
                p = self.kw.sub(r'\\textbf{\1}', p)
            out.append(p)
        return ''.join(out)

    def code(self, text, math, bold):
        out, plain, i = [], [], 0
        def flush():
            if plain:
                out.append(self._plain(''.join(plain), bold))
                plain.clear()
        while i < len(text):
            c = text[i]
            if self.escin and text.startswith(self.escin[0], i):
                j = text.find(self.escin[1], i + len(self.escin[0]))
                if j > 0:
                    flush(); out.append(text[i + len(self.escin[0]):j]); i = j + len(self.escin[1]); continue
            if self.escchar and c == self.escchar:
                j = text.find(c, i + 1)
                if j > 0:
                    flush(); out.append(text[i + 1:j]); i = j + 1; continue
            if math and c == '$':
                j = text.find('$', i + 1)
                if j > 0:
                    flush(); out.append(_mathtext(text[i + 1:j])); i = j + 1; continue
            if self.delim and c == self.delim[0]:
                j = text.find(self.delim[1], i + 1)
                if j > 0:
                    flush(); out.append('\\textbf{%s}' % self._plain(text[i + 1:j], False)); i = j + 1; continue
            plain.append(c)
            i += 1
        flush()
        return ''.join(out)

    def block(self, m):
        opts = m.group(1) or ''
        names = re.findall(r'(?:style|language)\s*=\s*([\w-]+)', opts)
        math = self.global_math or any(self.named_math.get(n) for n in names)
        if re.search(r'mathescape\s*=\s*false', opts):
            math = False
        elif re.search(r'mathescape(?!\s*=\s*false)', opts):
            math = True
        bold = math or self.bold or bool(names)
        return '\\begin{alltt}' + self.code(m.group(2), math, bold) + '\\end{alltt}'

    def inline(self, m):
        return '\\texttt{%s}' % self._plain(m.group(2), False)

    def convert(self, body):
        body = re.sub(r'\\begin\{lstlisting\}(?:\[([^\]]*)\])?[ \t]*\n(.*?)\\end\{lstlisting\}', self.block, body, flags=re.S)
        body = re.sub(r'\\lstinline(?:\[[^\]]*\])?([|!+])(.*?)\1', self.inline, body)
        return body


def _boxes(pre):
    """Every \\newtcolorbox -> a plain environment with the same arguments and its title in bold."""
    names, out, pos = [], [], 0
    for m in re.finditer(r'\\newtcolorbox\{(\w+)\}', pre):
        i = m.end()
        spec = ''
        while i < len(pre) and pre[i] == '[':
            g, i = _group(pre, i)
            spec += '[%s]' % g
        opts, i = _group(pre, i)
        t = re.search(r'(?<![\w])title\s*=\s*', opts)
        title = _group(opts, t.end())[0] if t and t.end() < len(opts) and opts[t.end()] == '{' else ''
        out.append(pre[pos:m.start()])
        out.append('\\newenvironment{%s}%s{\\par\\boxtitle{%s}}{\\par}' % (m.group(1), spec, title))
        names.append(m.group(1))
        pos = i
    out.append(pre[pos:])
    return ''.join(out), names


def _crop(pages_dir, path, page, trim, figdir, sizes, n):
    d = os.path.basename(os.path.dirname(path))
    from PIL import Image
    pngs = [f for f in glob.glob(os.path.join(pages_dir, d, 'p-*.png'))
            if re.fullmatch(r'p-0*%d\.png' % int(page), os.path.basename(f))]
    if not pngs:
        raise RuntimeError('no page image for %s p%s' % (path, page))
    im = Image.open(pngs[0]).convert('L')
    fr = [float(x) for x in re.findall(r'([\d.]+)\s*\\(?:width|height)', trim)]
    if len(fr) == 4:
        w, h = im.size
        l, bo, r, t = fr
        im = im.crop((round(l * w), round(t * h), round(w - r * w), round(h - bo * h)))
    name = 'slidefig%03d.png' % n
    im.save(os.path.join(figdir, name), optimize=True)
    sizes[name] = 30.0   # a slide crop spans the screen width (max-width caps it)
    return name


def _slide_macros(pre, body):
    r"""Macros (of the preamble or the body) that name a slides PDF or draw one of its pages, so _slidefigs
    sees literal paths and pages in the body:
    \newcommand{\sd}{../../pages/<dir>/slides.pdf} -> every {\sd} argument becomes the path;
    \newcommand{\rg}[1]{\adjincludegraphics[page=#1,...]{\sd}} -> every call is expanded (a definition in the
    body is dropped)."""
    defn = r'\\(?:newcommand|renewcommand|providecommand)\*?\{\\([A-Za-z]+)\}'
    paths = re.findall(defn + r'\{([^{}]*pages/[^{}]*\.pdf)\}', pre + '\n' + body)
    def subst(t):
        for name, path in paths:
            t = re.sub(r'(?<!command)(?<!command\*)\{\\%s\}' % name, lambda _: '{%s}' % path, t)
        return t
    body = subst(body)
    def figmacros(t):   # [(start, end, name, nargs, definition)]
        out = []
        for m in re.finditer(defn + r'\[(\d)\]\{', t):
            try:
                d, end = _group(t, m.end() - 1)
            except ValueError:
                continue
            d = subst(d)
            if re.search(r'\\(?:adj)?includegraphics', d) and 'pages/' in d and '#' in d:
                out.append((m.start(), end, m.group(1), int(m.group(2)), d))
        return out
    macros = [x[2:] for x in figmacros(pre)]
    for a, b, name, n, d in reversed(figmacros(body)):
        body = body[:a] + body[b:]
        macros.append((name, n, d))
    for name, n, d in macros:
        out, pos = [], 0
        for c in re.finditer(r'\\%s(?![A-Za-z])' % name, body):
            if c.start() < pos:
                continue
            i, args = c.end(), []
            try:
                for _ in range(n):
                    while body[i] in ' \t':
                        i += 1
                    a, i = _group(body, i)
                    args.append(a)
            except (ValueError, IndexError):
                continue
            out.append(body[pos:c.start()])
            out.append(re.sub(r'#(\d)', lambda k: args[int(k.group(1)) - 1], d))
            pos = i
        out.append(body[pos:])
        body = ''.join(out)
    return body


def _slidefigs(body, pages_dir, figdir, sizes):
    r"""\slidefig{../../pages/<dir>/slides.pdf}{page}{trim}{caption}, and any \(adj)includegraphics of such a PDF,
    -> a PNG cropped from pages/<dir>/p-NN.png. tex4ht would otherwise rasterise the whole slides PDF with
    Ghostscript, next to the PDF (inside .study/pages)."""
    out, pos, n = [], 0, 0
    for m in re.finditer(r'\\slidefig(?![A-Za-z])|\\(?:adj)?includegraphics(?![A-Za-z])', body):
        if m.start() < pos:
            continue
        i = m.end()
        if m.group(0) == '\\slidefig':
            if body[i] == '[':
                _, i = _group(body, i)
            path, i = _group(body, i)
            page, i = _group(body, i)
            trim, i = _group(body, i)
            caption, i = _group(body, i)
            n += 1
            name = _crop(pages_dir, path, page, trim, figdir, sizes, n)
            rep = ('\\par\\begin{center}\\includegraphics{%s}\\par{\\footnotesize\\itshape %s}\\end{center}'
                   % (name, caption))
        else:
            opts = ''
            if body[i] == '[':
                opts, i = _group(body, i)
            path, i = _group(body, i)
            if not path.endswith('.pdf') or 'pages/' not in path:
                continue
            page = re.search(r'page\s*=\s*(\d+)', opts)
            trim = re.search(r'trim\s*=\s*(\{.*?\}\s*\{.*?\}\s*\{.*?\}\s*\{.*?\})', opts)
            n += 1
            name = _crop(pages_dir, path, page.group(1) if page else 1, trim.group(1) if trim else '',
                         figdir, sizes, n)
            rep = '\\includegraphics{%s}' % name
        out.append(body[pos:m.start()])
        out.append(rep)
        pos = i
    out.append(body[pos:])
    return ''.join(out)


FIG_SCALE = 4.5    # px per pt when rasterising TikZ: ~50 px per em of 11pt text, crisp at 300 ppi


def _drawing_defs(pre):
    """Macros and environments of the preamble that draw TikZ, directly or through another one:
    {name: (kind 'cmd'|'env', number of args, first arg optional)}."""
    defs = {}
    for m in re.finditer(r'\\(newcommand|renewcommand|providecommand|DeclareRobustCommand|newenvironment|renewenvironment)\*?', pre):
        i = m.end()
        try:
            if pre[i] == '{':
                name, i = _group(pre, i)
            else:
                nm = re.match(r'\\[A-Za-z]+', pre[i:])
                name, i = nm.group(0), i + nm.end()
            name = name.lstrip('\\')
            nargs, opt = 0, False
            if pre[i] == '[':
                g, i = _group(pre, i)
                nargs = int(g)
            if pre[i] == '[':
                _, i = _group(pre, i)
                opt = True
            body, i = _group(pre, i)
            if 'environment' in m.group(1):
                end, i = _group(pre, i)
                body += end
        except (ValueError, IndexError, AttributeError):
            continue
        defs[name] = ('env' if 'environment' in m.group(1) else 'cmd', nargs, opt, body)
    draw = {n for n, d in defs.items() if re.search(r'tikzpicture|\\tikz(?![A-Za-z])', d[3])}
    while True:   # commands that call a drawing command (\flow -> \flowchain)
        more = {n for n, d in defs.items() if n not in draw
                and any(re.search(r'\\%s(?![A-Za-z])|\{%s\}' % (re.escape(x), re.escape(x)), d[3]) for x in draw)}
        if not more:
            break
        draw |= more
    return {n: defs[n][:3] for n in draw}


def _picture_spans(body, drawing):
    """Outermost spans that make a picture: tikzpicture environments, drawing environments and
    drawing-command calls with all their arguments."""
    spans = []
    envs = ['tikzpicture'] + [n for n, d in drawing.items() if d[0] == 'env']
    for env in envs:
        depth = 0
        for m in re.finditer(r'\\(begin|end)\{%s\}' % re.escape(env), body):
            if m.group(1) == 'begin':
                if depth == 0:
                    start = m.start()
                depth += 1
            elif depth:
                depth -= 1
                if depth == 0:
                    spans.append((start, m.end()))
    # tables with math columns (>{$...}l<{$}): tex4ht's picture math cannot split $ across cells
    for m in re.finditer(r'\\begin\{tabular\}', body):
        try:
            spec, _ = _group(body, m.end())
        except (ValueError, IndexError):
            continue
        if re.search(r'[<>]\{\s*\$', spec):
            depth = 0
            for e in re.finditer(r'\\(begin|end)\{tabular\}', body[m.start():]):
                depth += 1 if e.group(1) == 'begin' else -1
                if depth == 0:
                    spans.append((m.start(), m.start() + e.end()))
                    break
    cmds = [n for n, d in drawing.items() if d[0] == 'cmd']
    if cmds:
        for m in re.finditer(r'\\(%s)(?![A-Za-z])' % '|'.join(map(re.escape, cmds)), body):
            _, nargs, opt = drawing[m.group(1)]
            i = m.end()
            try:
                if opt:
                    nargs -= 1
                    j = i
                    while body[j] in ' \t':
                        j += 1
                    if body[j] == '[':
                        _, i = _group(body, j)
                for _ in range(nargs):
                    while body[i] in ' \t\n':
                        i += 1
                    if body[i] != '{':
                        raise ValueError
                    _, i = _group(body, i)
            except (ValueError, IndexError):
                continue
            spans.append((m.start(), i))
    spans.sort()
    out = []
    for a, b in spans:
        if out and a < out[-1][1]:
            continue   # nested in a picture already taken
        out.append((a, b))
    return out


DEF_ARGS = {'tikzset': 1, 'definecolor': 3, 'colorlet': 2, 'setlength': 2, 'newlength': 1, 'pgfmathsetmacro': 2,
            'newcounter': 1}


def _body_defs(body):
    r"""Spans of the definitions made in the document body (\newcommand, \tikzset, \definecolor...)."""
    out = []
    for m in re.finditer(r'\\(newcommand|renewcommand|providecommand|%s|def)\*?(?![A-Za-z])' % '|'.join(DEF_ARGS), body):
        i, kind = m.end(), m.group(1)
        try:
            def arg(i):   # one argument: a group or a control sequence
                while body[i] in ' \t':
                    i += 1
                if body[i] == '\\':
                    return i + re.match(r'\\([A-Za-z]+|.)', body[i:]).end()
                if body[i] != '{':
                    raise ValueError
                return _group(body, i)[1]
            if kind == 'def':
                i = _group(body, body.index('{', i))[1]
            elif kind in DEF_ARGS:
                for _ in range(DEF_ARGS[kind]):
                    i = arg(i)
            else:
                i = arg(i)
                for _ in range(2):
                    if body[i] == '[':
                        i = _group(body, i)[1]
                i = arg(i)
        except (ValueError, AttributeError, IndexError):
            continue
        out.append((m.start(), i))
    return out


def _prerender_tikz(pre, body, work, sizes):
    """Compile every TikZ picture with pdflatex (as the PDF summaries are built), one cropped page each
    (preview package), and put a grey PNG in its place. dvisvgm is then left with the math only: it breaks
    on several TikZ constructs (colour in font keys, scaling boxes, plots...)."""
    dspans = _body_defs(body)
    defs = '\n'.join(body[a:b] for a, b in dspans)
    spans = [(a, b) for a, b in _picture_spans(body, _drawing_defs(pre))
             if not any(da <= a < db for da, db in dspans)]   # a drawing inside a definition is not one
    if not spans:
        return body
    pics = [body[a:b] if not body.startswith('\\begin{tabular}', a)
            else '\\begin{preview}' + body[a:b] + '\\end{preview}' for a, b in spans]
    mark = '\n\\begin{preview}\\rule{1pt}{1pt}\\end{preview}\n'   # a tiny page between pictures
    doc = (pre + '\n\\usepackage[active,tightpage]{preview}\\PreviewEnvironment{tikzpicture}'
           '\\setlength\\PreviewBorder{3pt}\n\\begin{document}\n'
           '\\renewcommand{\\adjustbox}[2]{#2}\\makeatletter\\renewcommand{\\resizebox}{\\@ifstar\\@gobbletwo\\@gobbletwo}\\makeatother\n'
           + defs + '\n' + mark + mark.join(pics) + mark + '\\end{document}\n')
    open(os.path.join(work, 'figs.tex'), 'w', encoding='utf8').write(doc)
    subprocess.run(['pdflatex', '-interaction=nonstopmode', 'figs.tex'], cwd=work, capture_output=True,
                   stdin=subprocess.DEVNULL)
    pdf = os.path.join(work, 'figs.pdf')
    import pypdfium2 as pdfium
    from PIL import Image
    if not os.path.exists(pdf):
        print('  (TikZ pre-rendering failed, see figs.log: pictures left to dvisvgm)', flush=True)
        return body
    doc = pdfium.PdfDocument(pdf)
    groups, cur = [], None
    for k in range(len(doc)):
        if doc[k].get_width() < 12:          # marker page
            if cur is not None:
                groups.append(cur)
            cur = []
        elif cur is not None:
            cur.append(k)
    if len(groups) != len(pics):
        print('  (TikZ pre-rendering: %d pictures found for %d: left to dvisvgm)' % (len(groups), len(pics)),
              flush=True)
        return body
    out, pos, left = [], 0, 0
    for k, ((a, b), pages) in enumerate(zip(spans, groups)):
        if not pages:                         # nothing drawn (e.g. an error in this picture): keep the source
            left += 1
            continue
        ims = [doc[p].render(scale=FIG_SCALE).to_pil().convert('L') for p in pages]
        im = ims[0]
        if len(ims) > 1:                      # one source span drew several pictures: stack them
            im = Image.new('L', (max(x.width for x in ims), sum(x.height for x in ims)), 255)
            y = 0
            for x in ims:
                im.paste(x, ((im.width - x.width) // 2, y))
                y += x.height
        name = 'tikz%03d.png' % (k + 1)
        im.save(os.path.join(work, name), optimize=True)
        sizes[name] = im.width / FIG_SCALE / 10.95
        out.append(body[pos:a])
        out.append('\\includegraphics{%s}' % name)   # same place as the drawing: may be in a cell or an argument
        pos = b
    out.append(body[pos:])
    if left:
        print('  (%d pictures not pre-rendered: left to dvisvgm)' % left, flush=True)
    return ''.join(out)


def prepare(src_tex, out_tex, pages_dir, title, author):
    """Write the tex4ebook-ready copy; return the names of the box environments."""
    src = open(src_tex, encoding='utf8').read()
    pre, body = src.split('\\begin{document}', 1)
    pre, boxes = _boxes(pre)
    pre = pre.replace('\\usepackage{fancyhdr}', '')
    pre = re.sub(r'\\(pagestyle\{fancy\}|fancyhf\{\}|lhead\{.*\}|rhead\{.*\}|cfoot\{.*\})\n', '', pre)
    pre = pre.replace('\\usepackage{listings}', '\\usepackage{listings}\\usepackage{alltt}')
    pre += r"""
\newcommand{\boxtitle}[1]{\if\relax\detokenize{#1}\relax\else\textbf{#1}\par\fi}
% side-by-side layouts make no sense in a reflowable book
\renewenvironment{multicols}[2][]{\par #1}{\par}
\renewcommand{\stepcols}{1}
"""
    pre += ''.join('\\DeclareUnicodeCharacter{%04X}{\\HCode{&\\#x%04X;}}\n' % (ord(c), ord(c))
                   for c in sorted(set(SYM.values())) if ord(c) > 0xff)
    pre += '\\title{%s}\\author{%s}\\date{}\n' % (title.replace('&', '\\&'), author.replace('&', '\\&'))
    work = os.path.dirname(os.path.abspath(out_tex))
    sizes = {}
    body = _prerender_tikz(src.split('\\begin{document}', 1)[0], body, work, sizes)
    body = Listings(src).convert(body)
    # \color inside a TikZ font= key leaves an unbalanced group in dvisvgm's output; colour is lost on e-ink anyway
    body = re.sub(r'(font\s*=\s*\{?[^,\]]*?)\\color\{[^{}]*\}', r'\1', body)
    body = simplify_inline_math(body)
    # the same for the simple $...$ in macros of the preamble (\newcommand{\ok}{\textcolor{..}{$\checkmark$}}):
    # as pictures, a lone symbol in a table cell becomes a tiny PNG that some Kindles blow up to the screen width
    pre = _simplify_macro_math(pre)
    body = _slidefigs(_slide_macros(pre, body), pages_dir, work, sizes)
    # contents after the title block (also feeds the EPUB nav/NCX)
    body = re.sub(r'(\\end\{center\}\n)', r'\1\\tableofcontents\n', body, count=1)
    # scaling boxes around TikZ break dvisvgm (unbalanced groups); the reader scales images with CSS instead.
    # After \begin{document}: tex4ht redefines them there.
    body = (r'''
\renewcommand{\adjustbox}[2]{#2}\renewenvironment{adjustbox}[1]{}{}
\makeatletter\renewcommand{\resizebox}{\@ifstar\@gobbletwo\@gobbletwo}\makeatother
''' + body)
    open(out_tex, 'w', encoding='utf8').write(pre + '\\begin{document}' + body)
    json.dump(sizes, open(os.path.join(work, 'figsizes.json'), 'w'))
    return boxes


# ---------------------------------------------------------------- cover

COVER_TEX = r'''\documentclass{standalone}
\usepackage[T1]{fontenc}
\usepackage{tgheros}
\renewcommand{\familydefault}{\sfdefault}
\usepackage{tikz}
\begin{document}
\begin{tikzpicture}[x=1mm,y=1mm]
\fill[white] (0,0) rectangle (107,142);
%% dot lattice, a few dots joined into a path (different for each topic)
\foreach \i in {0,...,8} \foreach \j in {0,...,4}
  \fill[black!22] (10+\i*11, 12+\j*7) circle (0.55);
\draw[black!60, line width=0.6pt] @PATH@;
@NODES@
%% text
\node[anchor=north west, inner sep=0, font=\fontsize{9}{11}\selectfont\bfseries, text=black!70]
  at (10,132) {\MakeUppercase{@SUBJECT@}};
\draw[black, line width=0.8pt] (10,126) -- (97,126);
\node[anchor=north west, inner sep=0, font=\fontsize{10}{12}\selectfont, text=black!60] at (10,119) {@KIND@};
\node[anchor=north west, inner sep=0, font=\fontsize{80}{80}\selectfont\bfseries, text=black!80] at (8,113) {@NUM@};
\node[anchor=north west, inner sep=0, text width=87mm, align=left,
      font=\fontsize{@TS@}{@TL@}\selectfont\bfseries] at (10,82) {\hyphenpenalty=10000\exhyphenpenalty=10000 @TITLE@};
\draw[black, line width=0.4pt] (10,50) -- (40,50);
\node[anchor=south west, inner sep=0, font=\fontsize{9}{11}\selectfont, text=black!70] at (10,52) {@EXAM@};
\end{tikzpicture}
\end{document}
'''


def _texesc(s):
    return re.sub(r'([&%#_$])', r'\\\1', s)


def make_cover(work, png, subject, kind_word, num, title, exam, seed, title_size=21):
    import random
    rnd = random.Random(seed)
    x, y = rnd.randint(0, 2), rnd.randint(1, 3)
    pts = [(x, y)]
    for _ in range(5):
        x = min(8, x + 1)
        y = max(0, min(4, y + rnd.choice([-1, 0, 1])))
        pts.append((x, y))
    xy = ['(%g,%g)' % (10 + a * 11, 12 + b * 7) for a, b in pts]
    path = ' -- '.join(xy)
    nodes = '\n'.join('\\fill[black!75] %s circle (1.1);' % p for p in xy)
    tex = (COVER_TEX.replace('@TS@', str(title_size)).replace('@TL@', str(round(title_size * 1.2)))
           .replace('@PATH@', path).replace('@NODES@', nodes)
           .replace('@SUBJECT@', _texesc(subject)).replace('@KIND@', _texesc(kind_word))
           .replace('@NUM@', num).replace('@TITLE@', _texesc(title)).replace('@EXAM@', _texesc(exam)))
    f = os.path.join(work, 'cover.tex')
    open(f, 'w', encoding='utf8').write(tex)
    r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', 'cover.tex'],
                       cwd=work, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise RuntimeError('cover failed:\n' + '\n'.join(l for l in r.stdout.splitlines() if l.startswith('!'))[:600])
    import pypdfium2 as pdfium
    page = pdfium.PdfDocument(os.path.join(work, 'cover.pdf'))[0]
    w_pt = page.get_width()
    img = page.render(scale=1264 / w_pt).to_pil().convert('L')   # Paperwhite 7": 1264 x 1680
    img.save(png, optimize=True)


# ---------------------------------------------------------------- post-process the EPUB

EM = 10.95 * 1.4   # one em of 11pt body text in the SVG's units (dvisvgm zoom 1.4)
ZOOM = 2.5         # rsvg zoom: ~50 px per em, crisp at 300 ppi


def _svg_to_png(d):
    info = {}
    for svg in glob.glob(os.path.join(d, '*.svg')):
        s = open(svg, encoding='utf8').read()
        m = re.search(r"viewBox=['\"]([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)['\"]", s)
        if not m:   # no viewBox: convert as is, natural size
            subprocess.run(['rsvg-convert', '-z', str(ZOOM), '-b', 'white', '-o', svg[:-4] + '.png', svg], check=True)
            os.remove(svg)
            continue
        x0, y0, w, h = map(float, m.groups())
        k = float(re.search(r"<g id='page\d+' transform='matrix\(([\d.]+)", s).group(1)) if 'matrix(' in s else 1.0
        ys = [float(v) * k for v in re.findall(r"<use x='[-\d.]+' y='([-\d.]+)'", s)]
        depth = 0.0
        if ys:   # baseline: the most common glyph row closest to where a centred formula would sit
            cnt = collections.Counter(round(v, 2) for v in ys)
            axis = y0 + h / 2 + 0.25 * EM
            top = max(cnt.values())
            base = min((v for v, c in cnt.items() if c == top), key=lambda v: abs(v - axis))
            if top < len(ys) / 2:
                base = axis
            depth = max(0.0, y0 + h - base)
        subprocess.run(['rsvg-convert', '-z', str(ZOOM), '-b', 'white', '-o', svg[:-4] + '.png', svg], check=True)
        os.remove(svg)
        info[os.path.basename(svg)] = (w / EM, h / EM, depth / EM)
    return info


def _fix_img(info, pngs):
    def fix(m):
        tag = m.group(0)
        src = re.search(r"src='([^']+)'", tag)
        if src and src.group(1) in pngs:
            tag = re.sub(r" (width|height)='[^']*'", '', tag)
            return tag.replace('<img ', "<img style='width:%.2fem;max-width:100%%;height:auto' " % pngs[src.group(1)], 1)
        if not src or src.group(1) not in info:
            return tag
        src = src.group(1)
        w, h, dp = info[src]
        tag = tag.replace(src, src[:-4] + '.png')
        cls = re.search(r"class='([^']*)'", tag)
        if cls and cls.group(1) == 'math':
            style = 'height:%.3fem;vertical-align:-%.3fem' % (h, dp)
        else:   # display math, TikZ, slide crops: natural size, never wider than the screen
            style = 'width:%.2fem;max-width:100%%;height:auto' % w
        return tag.replace('<img ', "<img style='%s' " % style, 1)
    return fix


def _fix_alltt(m):   # pseudocode lines are <br/>-separated with nbsp indentation; drop source newlines
    return re.sub(r"(<div class='obeylines-v'>)\s+", r"\1", m.group(0).replace('\n', ''))


COVER_XHTML = '''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Cover</title>
<style>body{margin:0;padding:0;text-align:center}img{height:100%;max-width:100%}</style></head>
<body epub:type="cover"><img src="cover.png" alt="Cover"/></body>
</html>
'''


def _add_cover(d, png):
    shutil.copy(png, os.path.join(d, 'cover.png'))
    open(os.path.join(d, 'cover.xhtml'), 'w', encoding='utf8').write(COVER_XHTML)
    opf = os.path.join(d, 'content.opf')
    s = open(opf, encoding='utf8').read()
    s = re.sub(r'(<manifest[^>]*>)', r'''\1
<item id="cover-image" href="cover.png" media-type="image/png" properties="cover-image"/>
<item id="cover-page" href="cover.xhtml" media-type="application/xhtml+xml"/>''', s, count=1)
    s = re.sub(r'(</metadata>)', r'<meta name="cover" content="cover-image"/>\n\1', s, count=1)
    s = re.sub(r'(<spine[^>]*>)', r'\1\n<itemref idref="cover-page" linear="yes"/>', s, count=1)
    if 'properties="cover-image"' not in s or 'idref="cover-page"' not in s:
        raise RuntimeError('could not add the cover to content.opf')
    open(opf, 'w', encoding='utf8').write(s)


def _eink_png(d):
    """Every PNG to 16 grey levels, 4 bits: what an e-ink screen shows, at about half the size."""
    import io
    from PIL import Image
    for f in glob.glob(os.path.join(d, '**', '*.png'), recursive=True):
        im = Image.open(f).convert('L').quantize(16)
        b = io.BytesIO()
        im.save(b, 'PNG', optimize=True, bits=4)
        if len(b.getvalue()) < os.path.getsize(f):
            open(f, 'wb').write(b.getvalue())


def postprocess(epubdir, out, cover_png=None, pngs=None):
    d = os.path.join(epubdir, 'OEBPS')
    info = _svg_to_png(d)
    for x in glob.glob(os.path.join(d, '*.xhtml')):
        s = open(x, encoding='utf8').read()
        s2 = re.sub(r'<img [^>]*>', _fix_img(info, pngs or {}), s)
        s2 = re.sub(r"<div class='obeylines-v'>.*?</div>", _fix_alltt, s2, flags=re.S)
        if s2 != s:
            open(x, 'w', encoding='utf8').write(s2)
    for css in glob.glob(os.path.join(d, '*.css')):   # the Kindle inverts by itself in dark mode
        t = open(css, encoding='utf8').read()
        open(css, 'w', encoding='utf8').write(re.sub(r'@media \(prefers-color-scheme: dark\)[^\n]*\n', '', t))
    opf = os.path.join(d, 'content.opf')
    s = open(opf, encoding='utf8').read()
    s = s.replace(".svg'", ".png'").replace('.svg"', '.png"').replace('image/svg+xml', 'image/png')
    open(opf, 'w', encoding='utf8').write(s)
    if '.svg' in s:
        raise RuntimeError('SVG left in content.opf')
    if cover_png:
        _add_cover(d, cover_png)
    _eink_png(d)
    # sanity: every referenced image exists
    missing = []
    for x in glob.glob(os.path.join(d, '*.xhtml')):
        for src in re.findall(r"<img [^>]*src=['\"]([^'\"]+)", open(x, encoding='utf8').read()):
            if not os.path.exists(os.path.join(d, src)):
                missing.append(src)
    if missing:
        raise RuntimeError('missing images: ' + ', '.join(sorted(set(missing))[:5]))
    if os.path.exists(out):
        os.remove(out)
    with zipfile.ZipFile(out, 'w') as z:
        z.write(os.path.join(epubdir, 'mimetype'), 'mimetype', compress_type=zipfile.ZIP_STORED)
        for root, _, files in os.walk(epubdir):
            for f in sorted(files):
                p = os.path.join(root, f)
                a = os.path.relpath(p, epubdir).replace(os.sep, '/')
                if a != 'mimetype' and not a.endswith('.epub'):
                    z.write(p, a, compress_type=zipfile.ZIP_DEFLATED)
    return len(info)


# ---------------------------------------------------------------- main

KIND_WORD = {'topic': 'Topic', 'lab': 'Lab', 'problems': 'Problems'}


def exam_line(src_tex, cfg):
    m = re.search(r'\\rhead\{\\small ([^}]*)\}', open(src_tex, encoding='utf8').read())
    if m:
        return m.group(1).strip()
    e = cfg.get('exam', {})
    return ' '.join(x for x in (e.get('name', 'Exam').split(',')[0], e.get('date', '')) if x)


BOOK_NAV = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Contents</title><style>ol{list-style:none;padding-left:1em}li{margin:.2em 0}</style></head>
<body><nav epub:type="toc" id="toc"><h1>Contents</h1>
@LIST@
</nav></body></html>
"""


def _ncx_points(xml_text):
    """[(label, src, children)] from an NCX navMap (the 'Contents' entry dropped)."""
    import xml.etree.ElementTree as ET
    ns = {'n': 'http://www.daisy.org/z3986/2005/ncx/'}
    root = ET.fromstring(xml_text)
    def walk(el):
        out = []
        for np in el.findall('n:navPoint', ns):
            label = np.find('n:navLabel/n:text', ns).text or ''
            src = np.find('n:content', ns).get('src')
            if label.strip() != 'Contents':
                out.append((label.strip(), src, walk(np)))
        return out
    return walk(root.find('n:navMap', ns))


def make_book(items, out, title, subject, cover_png, work):
    """Join topic EPUBs (made by this script) into one book: each topic in its own folder, its cover as a part
    page, one table of contents with the topics as chapters and their sections inside."""
    import html
    oebps = os.path.join(work, 'OEBPS')
    os.makedirs(os.path.join(work, 'META-INF'), exist_ok=True)
    manifest, spine, toc = [], [], []
    for t, path in items:
        pre = t['name']
        z = zipfile.ZipFile(path)
        for n in z.namelist():
            if n.startswith('OEBPS/') and not n.endswith('/'):
                dst = os.path.join(oebps, pre, n[len('OEBPS/'):])
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                open(dst, 'wb').write(z.read(n))
        opf = z.read('OEBPS/content.opf').decode('utf8')
        ids, navs = {}, set()
        for m in re.finditer(r'<item\b([^>]*)>', opf):
            a = dict(re.findall(r'([\w-]+)=[\'"]([^\'"]*)[\'"]', m.group(1)))
            if a.get('media-type') == 'application/x-dtbncx+xml':
                ncx = a['href']
                continue
            props = a.get('properties', '').split()
            if 'nav' in props:
                navs.add(a['id'])
            props = ' '.join(x for x in props if x not in ('nav', 'cover-image'))
            iid = '%s_%s' % (pre, re.sub(r'[^\w.-]', '_', a['id']))
            ids[a['id']] = (iid, pre + '/' + a['href'])
            manifest.append((iid, pre + '/' + a['href'], a['media-type'], props))
        first = None
        for m in re.finditer(r'<itemref\b[^>]*idref=[\'"]([^\'"]+)', opf):
            if m.group(1) in navs or m.group(1) not in ids:
                continue
            spine.append(ids[m.group(1)][0])
            first = first or ids[m.group(1)][1]
        def pref(points):
            return [(lab, pre + '/' + src, pref(ch)) for lab, src, ch in points]
        kind = KIND_WORD.get(t['kind'], t['kind'].capitalize())
        toc.append(('%s %s: %s' % (kind, t['n'], t['title']), first, pref(_ncx_points(z.read('OEBPS/' + ncx)))))
    # book cover, contents (EPUB 3 nav + NCX for older readers), package
    spine_head = []
    if cover_png:
        shutil.copy(cover_png, os.path.join(oebps, 'cover.png'))
        open(os.path.join(oebps, 'cover.xhtml'), 'w', encoding='utf8').write(COVER_XHTML)
        manifest[:0] = [('cover-image', 'cover.png', 'image/png', 'cover-image'),
                        ('cover-page', 'cover.xhtml', 'application/xhtml+xml', '')]
        spine_head.append('cover-page')
    def ol(points):
        return '<ol>' + ''.join('<li><a href="%s">%s</a>%s</li>' % (html.escape(src), html.escape(lab),
                                ol(ch) if ch else '') for lab, src, ch in points) + '</ol>'
    open(os.path.join(oebps, 'nav.xhtml'), 'w', encoding='utf8').write(BOOK_NAV.replace('@LIST@', ol(toc)))
    manifest.insert(len(spine_head) * 2 if cover_png else 0, ('nav', 'nav.xhtml', 'application/xhtml+xml', 'nav'))
    spine_head.append('nav')
    order = [0]
    def points(ps):
        outp = []
        for lab, src, ch in ps:
            order[0] += 1
            outp.append('<navPoint id="np%d" playOrder="%d"><navLabel><text>%s</text></navLabel><content src="%s"/>%s'
                        '</navPoint>' % (order[0], order[0], html.escape(lab), html.escape(src), points(ch)))
        return ''.join(outp)
    uid = 'urn:setup-study:' + os.path.splitext(os.path.basename(out))[0]
    open(os.path.join(oebps, 'toc.ncx'), 'w', encoding='utf8').write(
        '<?xml version="1.0" encoding="utf-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
        '<head><meta name="dtb:uid" content="%s"/></head><docTitle><text>%s</text></docTitle><navMap>%s</navMap></ncx>'
        % (uid, html.escape(title), points(toc)))
    manifest.append(('ncx', 'toc.ncx', 'application/x-dtbncx+xml', ''))
    import datetime
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    opf = ('<?xml version="1.0" encoding="utf-8"?>\n<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
           'unique-identifier="uid" xml:lang="en"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
           '<dc:identifier id="uid">%s</dc:identifier><dc:title>%s</dc:title><dc:creator>%s</dc:creator>'
           '<dc:language>%s</dc:language><meta property="dcterms:modified">%s</meta>%s</metadata><manifest>%s'
           '</manifest><spine toc="ncx">%s</spine></package>' % (
               uid, html.escape(title), html.escape(subject), 'en', now,
               '<meta name="cover" content="cover-image"/>' if cover_png else '',
               ''.join('<item id="%s" href="%s" media-type="%s"%s/>' % (i, html.escape(h), mt,
                       ' properties="%s"' % pr if pr else '') for i, h, mt, pr in manifest),
               ''.join('<itemref idref="%s"/>' % i for i in spine_head + spine)))
    open(os.path.join(oebps, 'content.opf'), 'w', encoding='utf8').write(opf)
    open(os.path.join(work, 'META-INF', 'container.xml'), 'w', encoding='utf8').write(
        '<?xml version="1.0"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
        '</rootfiles></container>')
    if os.path.exists(out):
        os.remove(out)
    with zipfile.ZipFile(out, 'w') as zo:
        zo.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        for root, _, files in os.walk(work):
            for f in sorted(files):
                p = os.path.join(root, f)
                a = os.path.relpath(p, work).replace(os.sep, '/')
                if a.startswith(('OEBPS/', 'META-INF/')):
                    zo.write(p, a, compress_type=zipfile.ZIP_DEFLATED)


def main():
    _env.ensure()
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    if not args:
        sys.exit(__doc__)
    for tool in ('pdflatex', 'tex4ebook', 'dvisvgm', 'rsvg-convert'):
        if not shutil.which(tool):
            sys.exit('kindle.py: %s not found on PATH (see the usage notes at the top of this script)' % tool)
    subject_dir = os.path.abspath(args[0])
    study = os.path.join(subject_dir, '.study')
    cfg = json.load(open(os.path.join(study, 'study.json'), encoding='utf8'))
    ids = set(args[1:])
    topics = [t for t in cfg['topics'] if (t['id'] in ids) or (not ids and t.get('in_scope') and t['kind'] == 'topic')]
    unknown = ids - {t['id'] for t in topics}
    if unknown:
        sys.exit('kindle.py: not in study.json: ' + ', '.join(sorted(unknown)))
    outdir = os.path.join(subject_dir, 'pdf', 'kindle')
    os.makedirs(outdir, exist_ok=True)
    pages_dir = os.path.join(study, 'pages')
    failed = 0
    for t in topics:
        name = t['name']
        src = os.path.join(study, 'latex', 'summaries', name + '.tex')
        if not os.path.exists(src):
            print('%s: SKIPPED (no %s)' % (t['id'], os.path.relpath(src, subject_dir)))
            continue
        out = os.path.join(outdir, name + '.epub')
        if '--book' in flags and os.path.exists(out) and \
                os.path.getmtime(out) > max(os.path.getmtime(src), os.path.getmtime(__file__)):
            print('%s: up to date  %s' % (t['id'], os.path.relpath(out, subject_dir)), flush=True)
            continue
        work = os.path.join(study, 'kindle', name)
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        kind_word = KIND_WORD.get(t['kind'], t['kind'].capitalize())
        num = '%02d' % t['n']
        title = '%s %s: %s' % (kind_word, t['n'], t['title'])
        try:
            boxes = prepare(src, os.path.join(work, name + '.tex'), pages_dir, title, cfg.get('subject', ''))
            tcfg = open(os.path.join(TEMPLATES, 'kindle.cfg'), encoding='utf8').read()
            open(os.path.join(work, 'kindle.cfg'), 'w', encoding='utf8').write(
                tcfg.replace('@BOXES@', ''.join('\\boxenv{%s}' % b for b in boxes)))
            cover = None
            if '--cover' in flags:
                cover = os.path.join(work, 'cover.png')
                make_cover(work, cover, cfg.get('subject', ''), kind_word, num, t['title'],
                           exam_line(src, cfg), seed=t['n'] * 7919 + len(t['title']))
            r = subprocess.run(['tex4ebook', '-f', 'epub3+dvisvgm_hashes', '-c', 'kindle.cfg', name + '.tex'],
                               cwd=work, capture_output=True, text=True, stdin=subprocess.DEVNULL)
            epubdir = os.path.join(work, name + '-epub3')
            if r.returncode != 0 or not os.path.isdir(epubdir):
                log = os.path.join(work, name + '.log')
                errs = []
                if os.path.exists(log):
                    lines = open(log, encoding='utf8', errors='replace').read().splitlines()
                    for i, l in enumerate(lines):
                        if l.startswith('!'):
                            errs.append(' | '.join(lines[i:i + 3]))
                raise RuntimeError('tex4ebook failed: ' + ('; '.join(errs[:3]) or (r.stdout + r.stderr)[-400:]))
            pngs = json.load(open(os.path.join(work, 'figsizes.json')))
            n_img = postprocess(epubdir, out, cover, pngs) + len(pngs)
            print('%s: OK  %s  %d KB, %d images%s' % (t['id'], os.path.relpath(out, subject_dir),
                                                       os.path.getsize(out) // 1024, n_img,
                                                       ', cover' if cover else ''), flush=True)
            if '--keep' not in flags:
                shutil.rmtree(work, ignore_errors=True)
        except Exception as e:   # one bad topic must not stop the rest
            failed += 1
            print('%s: FAILED  %s  (work kept in %s)' % (t['id'], e, os.path.relpath(work, subject_dir)), flush=True)
    if '--book' in flags and not failed:
        items = [(t, os.path.join(outdir, t['name'] + '.epub')) for t in topics
                 if os.path.exists(os.path.join(outdir, t['name'] + '.epub'))]
        a, b = items[0][0], items[-1][0]
        kind = KIND_WORD.get(a['kind'], a['kind'].capitalize())
        label = '%s %s–%s' % (kind + 's', a['n'], b['n'])
        name = 'book_%s-%s' % (a['id'], b['id'])
        work = os.path.join(study, 'kindle', name)
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        cover = None
        if '--cover' in flags:
            cover = os.path.join(work, 'bookcover.png')
            # the book: the subject's short name big (kindle.short in study.json, else its initials),
            # the range of topics small underneath
            short = cfg.get('kindle', {}).get('short') or ''.join(w[0] for w in cfg.get('subject', '').split()
                                                                     if w[:1].isupper())
            whole = len(items) == len([x for x in cfg['topics'] if x.get('in_scope') and x['kind'] == a['kind']])
            make_cover(work, cover, cfg.get('subject', ''), '', short,
                       '%s %d–%d%s' % (kind + 's', a['n'], b['n'], ' · all the summaries' if whole else ''),
                       exam_line(os.path.join(study, 'latex', 'summaries', a['name'] + '.tex'), cfg),
                       seed=a['n'] * 31 + b['n'], title_size=14)
        out = os.path.join(outdir, name + '.epub')
        make_book(items, out, '%s — %s' % (cfg.get('subject', ''), label), cfg.get('subject', ''), cover,
                  os.path.join(work, 'book'))
        print('BOOK: OK  %s  %d KB, %d topics%s' % (os.path.relpath(out, subject_dir), os.path.getsize(out) // 1024,
                                                    len(items), ', cover' if cover else ''), flush=True)
        if '--keep' not in flags:
            shutil.rmtree(work, ignore_errors=True)
    if os.path.isdir(os.path.join(study, 'kindle')) and not os.listdir(os.path.join(study, 'kindle')):
        os.rmdir(os.path.join(study, 'kindle'))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
