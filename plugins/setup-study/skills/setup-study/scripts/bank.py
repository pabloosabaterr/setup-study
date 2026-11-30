"""Mechanical edits of question_bank.md, so they cost no reading.

Sections are the "## " headings ("## T06 — Sliding window", "## Out of
scope"); a section is named by its id or by the start of its title. Entries
are the "- [tag] ..." lines. Subsections ("### ") belong to their section.

  python bank.py stats <bank.md>
      Entries per section (and per subsection).

  python bank.py move <bank.md> --to <ID> [--from <section>] (--grep REGEX | TAG ...)
      Move entries to the end of section <ID>. Select them by tag prefix
      ("201314_exame_jan2014 Q5" matches Q5a and Q5b) or by a regex on the
      whole line (case-insensitive), optionally only inside --from.
      Prints what moved. Creates "## <ID>" before "## Out of scope" if missing.

  python bank.py remove <bank.md> <source> [...]
      Remove every entry whose tag starts with <source> (an exam that
      changed: re-extract it afterwards).

  python bank.py sort-patterns <bank.md> [--no-renumber]
      Sort every table under "## Patterns" by its count column (the last
      numeric one, "~12" counts as 12), highest first, and renumber the
      first column if it is "#". Rows whose first cell is "—" (notes) stay last.
"""
import re
import sys

ENTRY = re.compile(r"^- \[([^\]]+)\]")


def load(path):
    return open(path, encoding="utf-8").read().split("\n")


def save(path, lines):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def sections(lines):
    """[(name, start, end)] for each '## ' heading; end is exclusive."""
    heads = [i for i, l in enumerate(lines) if l.startswith("## ")]
    out = []
    for k, i in enumerate(heads):
        end = heads[k + 1] if k + 1 < len(heads) else len(lines)
        out.append((lines[i][3:].strip(), i, end))
    return out


def find(lines, name):
    secs = sections(lines)
    for title, s, e in secs:  # exact id or title first ("T2" must not hit "T20")
        if title == name or title.split(" ")[0] == name:
            return s, e
    for title, s, e in secs:
        if title.lower().startswith(name.lower()):
            return s, e
    return None


def stats(path):
    lines = load(path)
    for title, s, e in sections(lines):
        n = sum(1 for l in lines[s:e] if ENTRY.match(l))
        print(f"{n:4d}  {title[:70]}")
        for i in range(s + 1, e):
            if lines[i].startswith("### "):
                j = next((k for k in range(i + 1, e) if lines[k].startswith("### ")), e)
                print(f"      {sum(1 for l in lines[i:j] if ENTRY.match(l)):4d}  {lines[i][4:70]}")


def select(lines, rng, tags, rx):
    s, e = rng
    picked = []
    for i in range(s, e):
        m = ENTRY.match(lines[i])
        if not m:
            continue
        if (rx and rx.search(lines[i])) or any(m.group(1).startswith(t) for t in tags):
            picked.append(i)
    return picked


def move(path, to, frm, tags, rx):
    lines = load(path)
    rng = find(lines, frm) if frm else (0, len(lines))
    if rng is None:
        sys.exit(f"section not found: {frm}")
    target = find(lines, to)
    picked = select(lines, rng, tags, rx)
    if target:
        picked = [i for i in picked if not (target[0] <= i < target[1])]
    if not picked:
        print("nothing matched")
        return
    moved = [lines[i] for i in picked]
    for i in reversed(picked):
        del lines[i]
    target = find(lines, to)
    if target is None:
        at = find(lines, "Out of scope") or find(lines, "Patterns") or (len(lines), len(lines))
        lines[at[0]:at[0]] = [f"## {to}", ""]
        target = find(lines, to)
    s, e = target
    last = max((i for i in range(s, e) if lines[i].strip()), default=s)
    lines[last + 1:last + 1] = moved
    save(path, lines)
    print(f"moved {len(moved)} entries to {lines[s][3:].strip()}:")
    for l in moved:
        print("  " + l[:110])


def remove(path, sources):
    lines = load(path)
    keep, gone = [], 0
    for l in lines:
        m = ENTRY.match(l)
        if m and any(m.group(1).startswith(s) for s in sources):
            gone += 1
            continue
        keep.append(l)
    save(path, keep)
    print(f"removed {gone} entries")


def count_of(row):
    cells = [c.strip() for c in row.strip().strip("|").split("|")]
    for c in reversed(cells):
        m = re.match(r"^~?\s*(\d+(?:\.\d+)?)", c)
        if m:
            return float(m.group(1))
    return -1


def sort_patterns(path, renumber=True):
    lines = load(path)
    rng = find(lines, "Patterns")
    if rng is None:
        sys.exit("no '## Patterns' section")
    s, e = rng
    i = s
    tables = 0
    while i < e:
        if lines[i].startswith("|") and i + 1 < e and re.match(r"^\|[\s:|-]+\|$", lines[i + 1]):
            head, j = i, i + 2
            while j < e and lines[j].startswith("|"):
                j += 1
            body = lines[head + 2:j]
            # rows numbered "—"/"-" (notes such as "not in the slides") stay last, unnumbered
            note = [r for r in body if r.strip("| ").split("|")[0].strip() in ("—", "-", "–")]
            rows = sorted([r for r in body if r not in note], key=count_of, reverse=True)
            first = lines[head].strip("|").split("|")[0].strip()
            if renumber and first == "#":
                rows = ["| " + str(k + 1) + " |" + r.strip().strip("|").split("|", 1)[1] + "|"
                        for k, r in enumerate(rows)]
            lines[head + 2:j] = rows + note
            tables += 1
            i = j
        else:
            i += 1
    save(path, lines)
    print(f"sorted {tables} pattern table(s)")


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    cmd, path, rest = a[0], a[1], a[2:]
    if cmd == "stats":
        stats(path)
    elif cmd == "move":
        def opt(name):
            if name in rest:
                k = rest.index(name)
                v = rest[k + 1]
                del rest[k:k + 2]
                return v
            return None
        to, frm, grep = opt("--to"), opt("--from"), opt("--grep")
        if not to or not (grep or rest):
            sys.exit(__doc__)
        move(path, to, frm, rest, re.compile(grep, re.I) if grep else None)
    elif cmd == "remove":
        remove(path, rest)
    elif cmd == "sort-patterns":
        sort_patterns(path, "--no-renumber" not in rest)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
