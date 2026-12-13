#!/usr/bin/env python3
"""Generate the Assignments part of the docs site.

Reads every section table: weeks/*/README.md (GAs), roe/README.md and projects/*/README.md.
For each section it
  1. copies the section's committed files into docs/sections/<section path>/, so final.md, prompts.md,
     approaches.md ... render as pages on the site, and
  2. writes docs/assignments.md with one table per section linking to those pages.

Sections merged into the built branch come from its working tree. Section branches not merged yet
(ga<n>, project-p<n>, roe) are read straight from git (origin/<branch>, else the local branch) and listed
under "In progress", so readers can follow unfinished work without it being merged early.

Relative links in copied markdown that point outside the copied files are rewritten to the file on
GitHub (on the right branch), so `mkdocs build --strict` keeps passing.

Runs at build time (.github/workflows/pages.yml, which checks out every branch), so init never stores
section content. Output is git-ignored.

Usage: python3 scripts/docs-assignments.py
"""
import re
import shutil
import subprocess
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = DOCS / "sections"
REPO = "https://github.com/christiano-developer/t326tdsiitmbs"
ROW = re.compile(r"^\|\s*\[(?P<q>q-[^\]]+)\]")
DONE = re.compile(r"^(solved|done)\b")  # "solved (1.98)" and "done" (score pending) count
LINK = re.compile(r"(\]\()([^)\s]+)(\))")
BRANCH = re.compile(r"^(ga\d+|project-p\d+|roe)$")


def git(*args, binary=False):
    res = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True)
    return res.stdout if binary else res.stdout.decode()


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


class Source:
    """Files of one section, from the working tree (ref=None) or from a branch."""

    def __init__(self, rel, ref=None, branch="main"):
        self.rel, self.ref, self.branch = rel, ref, branch
        self.blob = f"{REPO}/blob/{branch}"
        self.tree = f"{REPO}/tree/{branch}"
        if ref:
            listing = git("ls-tree", "-r", "-z", "--name-only", ref, "--", rel)
        else:
            listing = git("ls-files", "-z", "--", rel)
        self.files = {p for p in listing.split("\0") if p}

    def read(self, path):
        if self.ref:
            return git("show", f"{self.ref}:{path}", binary=True)
        return (ROOT / path).read_bytes()


def section_path(branch):
    if branch.startswith("ga"):
        return f"weeks/{branch}"
    if branch.startswith("project-"):
        return f"projects/{branch[len('project-'):]}"
    return "roe"


def unmerged_sections():
    """(rel, ref, branch) for section branches whose folder is not in the built tree."""
    remote = {r.split("/", 1)[1]: r for r in git("for-each-ref", "--format=%(refname:short)", "refs/remotes/origin").split()
              if "/" in r}
    local = {r: r for r in git("for-each-ref", "--format=%(refname:short)", "refs/heads").split()}
    found = []
    for branch in sorted(set(remote) | set(local)):
        if not BRANCH.match(branch):
            continue
        ref, rel = remote.get(branch) or local[branch], section_path(branch)
        if (ROOT / rel / "README.md").exists():
            continue  # merged (or present) in the built tree
        try:
            git("cat-file", "-e", f"{ref}:{rel}/README.md")
        except subprocess.CalledProcessError:
            continue  # branch has no section table yet
        found.append((rel, ref, branch))
    return found


def fix_links(md_rel, text, src):
    """Point links that leave the copied tree at GitHub instead."""
    base = PurePosixPath(md_rel).parent
    files = src.files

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
            return m.group(1) + f"{src.tree}/{resolved}" + m.group(3)
        url = f"{src.blob}/{resolved}" + (f"#{frag}" if frag else "")
        return m.group(1) + url + m.group(3)

    # leave fenced code blocks alone
    chunks = re.split(r"(^```.*?^```)", text, flags=re.M | re.S)
    return "".join(c if c.startswith("```") else LINK.sub(sub, c) for c in chunks)


def render(src, title, in_progress):
    """Copy the section's files and return its table lines."""
    files = src.files
    for f in files:
        d = f.rsplit("/", 1)[0]
        if f.endswith("/index.html") and (f"{d}/README.md" in files or f"{d}/index.md" in files):
            continue  # MkDocs would drop the README page in favour of this file
        dst = OUT / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        data = src.read(f)
        if f.endswith(".md"):
            dst.write_text(fix_links(f, data.decode("utf-8", errors="replace"), src), encoding="utf-8")
        else:
            dst.write_bytes(data)
    index = src.read(f"{src.rel}/README.md").decode("utf-8", errors="replace")
    rows = [cells(l) for l in index.splitlines() if ROW.match(l)]
    if not rows:
        return [], len(files)
    # Columns: Question | Marks | Deploy | Status | Answer
    solved = sum(bool(DONE.match(r[3])) for r in rows)
    lines = [f"## {title}", ""]
    if in_progress:
        lines += [f"Work in progress on branch [`{src.branch}`]({src.tree}/{src.rel}); not merged into `main` yet.", ""]
    lines += [f"{solved} of {len(rows)} solved.", "",
              "| Question | Marks | Deploy | Status | Approach |", "|---|---|---|---|---|"]
    for r in rows:
        q = ROW.match("| " + r[0]).group("q")
        page = f"{src.rel}/{q}/final.md"
        if (DONE.match(r[3]) or in_progress) and page in files:
            link = f"[{q}](sections/{page})"
        elif DONE.match(r[3]):
            link = f"[{q}]({src.blob}/{page})"
        else:
            link = q
        lines.append(f"| {link} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |")
    return lines + [""], len(files)


shutil.rmtree(OUT, ignore_errors=True)
out = ["# Assignments", "",
       "Each question links to its `final.md`: a teammate how-to plus the steps that reproduce the answer.", ""]
merged = (sorted(ROOT.glob("weeks/*/README.md"), key=lambda p: p.parent.name)
          + sorted(ROOT.glob("roe/README.md"))
          + sorted(ROOT.glob("projects/*/README.md"), key=lambda p: p.parent.name))
copied = shown = 0
for index in merged:
    src = Source(index.parent.relative_to(ROOT).as_posix())
    lines, n = render(src, index.parent.name.upper(), False)
    out += lines; copied += n; shown += bool(lines)
pending = unmerged_sections()
if pending:
    out += ["---", "", "## In progress", "",
            "Sections still being worked on. They live on their own branches until complete.", ""]
    for rel, ref, branch in pending:
        lines, n = render(Source(rel, ref, branch), f"{branch.upper()} (in progress)", True)
        out += [l.replace("## ", "### ", 1) if l.startswith("## ") else l for l in lines]
        copied += n; shown += bool(lines)
if shown == 0:
    out.append("No sections on this branch yet.")

(DOCS / "assignments.md").write_text("\n".join(out) + "\n")
print(f"wrote docs/assignments.md ({len(merged)} merged + {len(pending)} in-progress sections) "
      f"and {copied} files under docs/sections/")
