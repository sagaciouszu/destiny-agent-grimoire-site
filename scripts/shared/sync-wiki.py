#!/usr/bin/env python3
"""Copy the grimoire wiki into the site and keep its navigation in step.

The authored source is `$GRIMOIRE/docs/wiki/*.md`. This script writes those
files into `wiki-src/` **byte-for-byte** (no frontmatter, no link rewriting)
and emits the render-time metadata beside them:

- `wiki-src/<File>.11tydata.json` — one Eleventy data-cascade file per page:
  layout, section, title, description, permalink.
- `_data/wiki-nav.json` — the sidebar and prev/next order: slug, title, file,
  permalink.

Because the markdown copies never change, `--check` is a plain byte compare
against the source, plus a compare of the generated data. When the sibling
grimoire checkout is absent (the Pages workflow checks out the site repo
alone) `--check` SKIPs — the same shape as `sync-agents.py`.

Usage:
    python3 scripts/sync-wiki.py [--check]

Environment:
    GRIMOIRE   path to the grimoire checkout (default: ../destiny-agent-grimoire)
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GRIMOIRE = os.environ.get("GRIMOIRE") or os.path.join(
    os.path.dirname(ROOT), "destiny-agent-grimoire"
)
SOURCE_DIR = os.path.join(GRIMOIRE, "docs", "wiki")
WIKI_DIR = os.path.join(ROOT, "wiki-src")
NAV_DATA = os.path.join(ROOT, "_data", "wiki-nav.json")

# Book order for the sidebar and prev/next (design §1, with Quick-Start added
# right after Getting Started). Quick-Start is deliberately absent from the
# GitHub wiki's own _Sidebar; the site's book order is the one that matters
# here. Any source page not listed below is appended, in filename order, so a
# new page is never silently dropped from the book.
NAV_ORDER = [
    "Home",
    "Getting-Started",
    "Quick-Start",
    "Everyday-Queries",
    "Query-CLI",
    "Reference-Commands",
    "Skills",
    "Easy",
    "Expert",
    "MCP-Server",
    "Agent-Series",
    "Agent-Setup",
    "Platforms",
    "Troubleshooting",
]

WIKI_LABEL = "Wiki"


def source_pages():
    """Every authored wiki markdown file, basename without .md."""
    if not os.path.isdir(SOURCE_DIR):
        return []
    return sorted(
        name[: -len(".md")]
        for name in os.listdir(SOURCE_DIR)
        if name.endswith(".md") and not name.startswith("_")
    )


def ordered_pages():
    """Source pages in book order; unlisted ones appended in filename order."""
    present = source_pages()
    known = [name for name in NAV_ORDER if name in present]
    extra = [name for name in present if name not in NAV_ORDER]
    return known + extra


def slug_for(name):
    """Reference-Commands -> reference-commands; Home -> home."""
    return name.lower()


def permalink_for(slug):
    """Home renders at the section root; every other page gets a directory."""
    return "/wiki/" if slug == "home" else f"/wiki/{slug}/"


def read_source(name):
    with open(os.path.join(SOURCE_DIR, f"{name}.md"), encoding="utf-8") as handle:
        return handle.read()


def title_for(name):
    """First ATX level-1 heading outside fenced code blocks."""
    fenced = False
    for line in read_source(name).splitlines():
        if line.startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        match = re.match(r"^# (.+?)\s*$", line)
        if match:
            return match.group(1).strip()
    return name


def description_for(name):
    """A page summary built from the grimoire's own opening prose.

    check-links.py requires a unique meta description per page, so every wiki
    page gets one qualified with " — Wiki": it never collides with the site's
    own docs pages (the wiki has a Troubleshooting page, so does the site) and
    it names the section in search results. The prose is the source's first
    real paragraph — headings, tables, rules, list items, fenced blocks and
    label lines that only introduce something else ("OpenCode:") are skipped.
    """
    fallback = f"{title_for(name)} — a page of the Destiny Agent Grimoire wiki."
    paragraph = []
    fenced = False
    for line in read_source(name).splitlines():
        if line.startswith("```"):
            fenced = not fenced
            continue
        text = line.strip()
        if fenced or not text:
            if paragraph:
                candidate = re.sub(r"\s+", " ", " ".join(paragraph)).strip()
                # A paragraph that ends a sentence and carries real content is
                # a summary; one that ends in a colon only introduces what
                # follows, so keep looking.
                if len(candidate.split()) >= 6 and candidate.endswith("."):
                    return finish_description(candidate)
                paragraph = []
            continue
        if text.startswith(("#", "|", "---", "-", "*", "+")) or re.match(
            r"^\d+\.", text
        ):
            if paragraph:
                continue
            continue
        paragraph.append(text)
    return finish_description(fallback)


def finish_description(summary):
    """Trim to a meta description length, keeping the " — Wiki" qualifier."""
    # check-links.py rejects a literal backtick anywhere in a built page, and
    # the grimoire writes commands as code spans; keep the words, drop the ticks.
    summary = summary.replace("`", "")
    budget = 200 - len(f" — {WIKI_LABEL}")
    if len(summary) > budget:
        head = summary[:budget]
        boundary = max(head.rfind(". "), head.rfind("; "), head.rfind(": "))
        summary = (
            head[: boundary + 1] if boundary > 60 else head[: head.rfind(" ")] + "…"
        )
    return f"{summary} — {WIKI_LABEL}"


def build_nav():
    """Nav entries in book order, titled from each page's own H1."""
    return [
        {
            "slug": slug_for(name),
            "title": title_for(name),
            "file": f"{name}.md",
            "permalink": permalink_for(slug_for(name)),
        }
        for name in ordered_pages()
    ]


def build_page_data(nav):
    """The data-cascade payload for one page, keyed by markdown basename."""
    return {
        entry["file"][: -len(".md")]: {
            "layout": "wiki",
            "section": "wiki",
            "title": entry["title"],
            "description": description_for(entry["file"][: -len(".md")]),
            "permalink": entry["permalink"],
        }
        for entry in nav
    }


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, payload):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")


def sync(nav):
    os.makedirs(WIKI_DIR, exist_ok=True)
    for name in ordered_pages():
        shutil.copy2(
            os.path.join(SOURCE_DIR, f"{name}.md"),
            os.path.join(WIKI_DIR, f"{name}.md"),
        )
    for basename, data in build_page_data(nav).items():
        write_json(os.path.join(WIKI_DIR, f"{basename}.11tydata.json"), data)
    write_json(NAV_DATA, nav)


def check(nav):
    """Return the drift problems between the committed copies and the source."""
    issues = []
    expected_data = build_page_data(nav)

    for entry in nav:
        name = entry["file"][: -len(".md")]
        src = os.path.join(SOURCE_DIR, f"{name}.md")
        dst = os.path.join(WIKI_DIR, f"{name}.md")
        if not os.path.isfile(dst):
            issues.append(f"wiki-src/{name}.md: missing")
        elif sha256(src) != sha256(dst):
            issues.append(f"wiki-src/{name}.md: differs from docs/wiki/{name}.md")

        data_path = os.path.join(WIKI_DIR, f"{name}.11tydata.json")
        if not os.path.isfile(data_path):
            issues.append(f"wiki-src/{name}.11tydata.json: missing")
        else:
            with open(data_path, encoding="utf-8") as handle:
                stored = json.load(handle)
            if stored != expected_data[name]:
                issues.append(f"wiki-src/{name}.11tydata.json: stale")

    for name in sorted(os.listdir(WIKI_DIR)) if os.path.isdir(WIKI_DIR) else []:
        if name.endswith(".md") and name not in {entry["file"] for entry in nav}:
            issues.append(f"wiki-src/{name}: not in docs/wiki (stray copy)")

    if not os.path.isfile(NAV_DATA):
        issues.append("_data/wiki-nav.json: missing")
    else:
        with open(NAV_DATA, encoding="utf-8") as handle:
            if json.load(handle) != nav:
                issues.append("_data/wiki-nav.json: stale")

    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the committed copies instead of writing them",
    )
    args = parser.parse_args()

    if not os.path.isdir(SOURCE_DIR):
        if args.check:
            print("SKIP: no grimoire checkout at ../destiny-agent-grimoire")
            return 0
        print(f"FAIL: wiki source not found at {SOURCE_DIR}")
        return 1

    nav = build_nav()
    if not nav:
        print(f"FAIL: no wiki pages found in {SOURCE_DIR}")
        return 1

    unlisted = [
        entry["file"] for entry in nav if entry["file"][: -len(".md")] not in NAV_ORDER
    ]
    if unlisted:
        print(f"NOTE: pages outside NAV_ORDER, appended: {', '.join(unlisted)}")

    if args.check:
        issues = check(nav)
        if issues:
            print(f"FAIL: {len(issues)} wiki sync problem(s)")
            for issue in issues:
                print(f"  - {issue}")
            print("  run scripts/sync-wiki.py to refresh wiki-src/")
            return 1
        print(f"OK: wiki sync current ({len(nav)} pages)")
        return 0

    sync(nav)
    print(f"wiki: {len(nav)} pages copied to wiki-src/ with per-page data files")
    print(f"wiki: nav written to _data/wiki-nav.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
