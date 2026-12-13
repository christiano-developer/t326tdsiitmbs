#!/usr/bin/env python3
"""Generate the Assignments part of the docs site.

Reads every section table: weeks/*/README.md (GAs), roe/README.md and projects/*/README.md.
For each section it
  1. copies the section's committed files (git ls-files) into docs/sections/<section path>/,
     so final.md, prompts.md, approaches.md ... render as pages on the site, and
  2. writes docs/assignments.md with one table per section linking to those pages.

Relative links in copied markdown that point outside the copied files are rewritten to the
file on GitHub, so `mkdocs build --strict` keeps passing.

Runs at build time (.github/workflows/pages.yml), so the site lists whatever sections the
built branch holds, and init never stores section content. Output is git-ignored.

Usage: python3 scripts/docs-assignments.py
"""
import re
import shutil
import subprocess
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = DOCS / "sections"
BLOB = "https://github.com/christiano-developer/t326tdsiitmbs/blob/main"
TREE = BLOB.replace("/blob/", "/tree/")
ROW = re.compile(r"^\|\s*\[(?P<q>q-[^\]]+)\]")
DONE = re.compile(r"^(solved|done)\b")  # "solved (1.98)" and "done" (score pending) count
LINK = re.compile(r"(\]\()([^)\s]+)(\))")


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def tracked(rel):
    res = subprocess.run(["git", "ls-files", "-z", "--", rel], cwd=ROOT,
                         capture_output=True, text=True, check=True)
    return [p for p in res.stdout.split("\0") if p]


def fix_links(md_rel, text, files):
    """Point links that leave the copied tree at GitHub instead."""
    base = PurePosixPath(md_rel).parent

    def sub(m):
        target = m.group(2)
        if re.match(r"^[a-z][a-z0-9+.-]*:|^#|^/", target, re.I):
            return m.group(0)
        path, _, frag = target.partition("#")
        parts = []
        for seg in (base / path).parts:
            if seg == "..":
                if parts:
                    parts.pop()
            elif seg != ".":
                parts.append(seg)
        resolved = "/".join(parts)
        hidden = any(seg.startswith(".") for seg in parts)  # MkDocs skips dotfiles
        if resolved in files and not hidden:
            return m.group(0)
        if any(f.startswith(resolved + "/") for f in files):
            # a folder: fine on the site only if it has its own page
            if f"{resolved}/README.md" in files or f"{resolved}/index.md" in files:
                return m.group(0)
            return m.group(1) + f"{TREE}/{resolved}" + m.group(3)
        url = f"{BLOB}/{resolved}" + (f"#{frag}" if frag else "")
        return m.group(1) + url + m.group(3)

    # leave fenced code blocks alone
    chunks = re.split(r"(^```.*?^```)", text, flags=re.M | re.S)
    return "".join(c if c.startswith("```") else LINK.sub(sub, c) for c in chunks)


shutil.rmtree(OUT, ignore_errors=True)
out = ["# Assignments", "",
       "Each question links to its `final.md`: a teammate how-to plus the steps that reproduce the answer.", ""]
sections = (sorted(ROOT.glob("weeks/*/README.md"), key=lambda p: p.parent.name)
            + sorted(ROOT.glob("roe/README.md"))
            + sorted(ROOT.glob("projects/*/README.md"), key=lambda p: p.parent.name))
copied = 0
for index in sections:
    sec = index.parent.name
    rel = index.parent.relative_to(ROOT).as_posix()
    rows = [cells(l) for l in index.read_text().splitlines() if ROW.match(l)]
    if not rows:
        continue
    files = set(tracked(rel))
    for f in files:
        d = f.rsplit("/", 1)[0]
        if f.endswith("/index.html") and (f"{d}/README.md" in files or f"{d}/index.md" in files):
            continue  # MkDocs would drop the README page in favour of this file
        src, dst = ROOT / f, OUT / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        if f.endswith(".md"):
            dst.write_text(fix_links(f, src.read_text(encoding="utf-8"), files), encoding="utf-8")
        else:
            shutil.copyfile(src, dst)
        copied += 1
    # Columns: Question | Marks | Deploy | Status | Answer
    solved = sum(bool(DONE.match(r[3])) for r in rows)
    out += [f"## {sec.upper()}", "", f"{solved} of {len(rows)} solved.", "",
            "| Question | Marks | Deploy | Status | Approach |", "|---|---|---|---|---|"]
    for r in rows:
        q = ROW.match("| " + r[0]).group("q")
        page = f"{rel}/{q}/final.md"
        if DONE.match(r[3]) and page in files:
            link = f"[{q}](sections/{page})"
        elif DONE.match(r[3]):
            link = f"[{q}]({BLOB}/{page})"
        else:
            link = q
        out.append(f"| {link} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |")
    out.append("")
if len(out) == 4:
    out.append("No sections on this branch yet.")

(DOCS / "assignments.md").write_text("\n".join(out) + "\n")
print(f"wrote docs/assignments.md ({len(sections)} sections) and {copied} files under docs/sections/")
