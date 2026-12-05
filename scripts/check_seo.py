#!/usr/bin/env python3
"""Post-build SEO gate for DesignRenderLab.

Checks every generated HTML file in the repo, whatever the build produced:

    python3 scripts/check_seo.py          # exit 0 = all pass, 1 = something failed

Rules (the three Bing Webmaster Tools complaints this was written for):
  - <title> is 60 characters or fewer
  - <meta name="description"> is 155 characters or fewer and not empty
  - every <img> carries a non-empty alt attribute

Run it after `python3 build.py` and before `git push org main`.
"""
from __future__ import annotations

import glob
import html as html_mod
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TITLE_MAX = 60
DESC_MAX = 155


def html_files() -> list[str]:
    files = [f for f in glob.glob(os.path.join(ROOT, "*.html"))]
    files += glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)
    # skip anything under VCS or browser noise
    out = []
    for f in sorted(set(files)):
        rel = os.path.relpath(f, ROOT)
        if rel.startswith((".git" + os.sep, "node_modules" + os.sep)):
            continue
        out.append(rel)
    return out


def main() -> int:
    failures = 0
    rows = []
    for rel in html_files():
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            src = fh.read()

        tm = re.search(r"<title>(.*?)</title>", src, re.S)
        title = html_mod.unescape(tm.group(1).strip()) if tm else ""
        dm = re.search(r'<meta\s+name="description"\s+content="(.*?)">', src, re.S)
        desc = html_mod.unescape(dm.group(1)) if dm else ""

        imgs = re.findall(r"<img\b[^>]*>", src)
        missing_alt = [i for i in imgs if not re.search(r'alt="[^"]+"', i)]

        problems = []
        if not title:
            problems.append("no <title>")
        elif len(title) > TITLE_MAX:
            problems.append(f"title {len(title)} > {TITLE_MAX}")
        if not desc:
            problems.append("no meta description")
        elif len(desc) > DESC_MAX:
            problems.append(f"description {len(desc)} > {DESC_MAX}")
        if missing_alt:
            problems.append(f"{len(missing_alt)} img without alt")

        failures += len(problems)
        rows.append((rel, len(title), len(desc), len(imgs), len(missing_alt), problems))

    width = max(len(r[0]) for r in rows) if rows else 10
    print(f"{'file'.ljust(width)}  {'title':>5}  {'desc':>5}  {'imgs':>4}  {'noalt':>5}  status")
    for rel, tl, dl, nimg, nalt, problems in rows:
        status = "OK" if not problems else "FAIL: " + "; ".join(problems)
        print(f"{rel.ljust(width)}  {tl:5d}  {dl:5d}  {nimg:4d}  {nalt:5d}  {status}")

    print()
    if failures:
        print(f"{failures} problem(s) found across {len(rows)} file(s).")
        return 1
    print(f"All {len(rows)} HTML file(s) pass: title <= {TITLE_MAX}, description <= {DESC_MAX}, every img has alt.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
