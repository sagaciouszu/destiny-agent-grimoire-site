#!/usr/bin/env python3
"""The wiki book is complete, in order, and its links go somewhere real.

The site's /wiki/ pages are byte-identical copies of the grimoire's
docs/wiki/ (scripts/sync-wiki.py). This gate reads only the committed copies,
the generated nav data and the built HTML, so it runs in CI with no grimoire
checkout present. It enforces:

- _data/wiki-nav.json lists every wiki-src/*.md exactly once, in the settled
  book order, each with the settled permalink
- every nav entry has a built page, and no built page under /wiki/ sits outside
  the book
- every wiki page's sidebar is the whole book, in order, with exactly one
  aria-current="page", on the entry for that page
- each page's own <h1> matches its sidebar title
- prev/next point at the book's neighbours: no prev on the first page, no next
  on the last
- every /wiki/ link anywhere in the built site (header, body, pager) resolves
  to a nav permalink

Read-only.
"""

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SITE = sys.argv[1] if len(sys.argv) > 1 else "_site"
WIKI_SRC = os.path.join(ROOT, "wiki-src")
NAV_FILE = os.path.join(ROOT, "_data", "wiki-nav.json")

# Built hrefs carry the site's path prefix (Eleventy's `url` filter). Every
# comparison here normalises them back to the nav file's root-relative form.
PREFIX = "/destiny-agent-grimoire-site"

# The book order settled in docs/superpowers/specs/
# 2026-12-01-centralized-wiki-design.md, with Quick-Start right after Getting
# Started. Spelled out here rather than derived from sync-wiki.py on purpose:
# a new upstream page has no place in the book until a person gives it one, so
# any reordering must fail this gate.
BOOK_ORDER = [
    "Home.md",
    "Getting-Started.md",
    "Quick-Start.md",
    "Everyday-Queries.md",
    "Query-CLI.md",
    "Reference-Commands.md",
    "Skills.md",
    "Easy.md",
    "Expert.md",
    "MCP-Server.md",
    "Agent-Series.md",
    "Agent-Setup.md",
    "Platforms.md",
    "Troubleshooting.md",
]

errors = []


def fail(message):
    errors.append(message)


def as_permalink(href):
    """A built href -> the nav file's permalink form, fragment dropped."""
    path = (href or "").split("#")[0]
    if path.startswith(PREFIX):
        path = path[len(PREFIX) :]
    return path if path.endswith("/") else path + "/"


def nav_entries():
    if not os.path.isfile(NAV_FILE):
        fail("_data/wiki-nav.json: missing; run scripts/sync-wiki.py")
        return []
    with open(NAV_FILE, encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list) or not data:
        fail("_data/wiki-nav.json: expected a non-empty list of nav entries")
        return []
    return data


def check_book(nav):
    """Nav contents, order and permalinks against the settled book."""
    files = [entry.get("file") for entry in nav]

    for name in sorted(
        os.path.basename(path) for path in glob.glob(os.path.join(WIKI_SRC, "*.md"))
    ):
        if name not in files:
            fail(f"wiki-src/{name}: has no entry in _data/wiki-nav.json")

    for name in files:
        if not os.path.isfile(os.path.join(WIKI_SRC, name)):
            fail(f"_data/wiki-nav.json: {name} has no copy in wiki-src/")

    if files != BOOK_ORDER:
        fail(
            "nav order is not the settled book order\n"
            f"    nav: {', '.join(str(name) for name in files)}\n"
            f"    expected: {', '.join(BOOK_ORDER)}"
        )

    if len({entry.get("slug") for entry in nav}) != len(nav):
        fail("nav slugs are not unique")

    for entry in nav:
        slug = entry.get("slug")
        expected = "/wiki/" if slug == "home" else f"/wiki/{slug}/"
        if entry.get("permalink") != expected:
            fail(
                f"{entry.get('file')}: permalink {entry.get('permalink')!r}, "
                f"expected {expected!r}"
            )
        if not entry.get("title"):
            fail(f"{entry.get('file')}: nav entry has no title")


def read_page(permalink):
    path = os.path.join(SITE, permalink.strip("/"), "index.html")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def nav_block(html, opening):
    """One nav element, from its opening tag to its own closing tag."""
    start = html.find(opening)
    if start == -1:
        return None
    end = html.find("</nav>", start)
    return html[start : end + len("</nav>")] if end != -1 else html[start:]


def nav_links(block):
    """(permalink, is_current, text) for every link inside a nav block."""
    links = []
    for tag in re.findall(r"<a\b[^>]*>.*?</a>", block, re.S):
        href = re.search(r'href="([^"]*)"', tag)
        links.append(
            (
                as_permalink(href.group(1) if href else ""),
                'aria-current="page"' in tag,
                text_of(tag),
            )
        )
    return links


def text_of(fragment):
    """Visible text of a fragment, ignoring the heading permalink anchors that
    markdown-it-anchor adds inside the headings."""
    fragment = re.sub(r'<a class="heading-anchor".*?</a>', "", fragment, flags=re.S)
    return re.sub(r"<[^>]+>", "", fragment).strip()


def rel_links(block):
    """rel=prev / rel=next, whichever attribute order the markup used."""
    rels = {}
    for tag in re.findall(r"<a\b[^>]*>.*?</a>", block, re.S):
        rel = re.search(r'rel="(prev|next)"', tag)
        href = re.search(r'href="([^"]*)"', tag)
        if rel and href:
            rels[rel.group(1)] = as_permalink(href.group(1))
    return rels


def check_page(entry, nav):
    slug, permalink, title = entry["slug"], entry["permalink"], entry["title"]
    page_name = f"_site/{permalink.strip('/')}/index.html"
    html = read_page(permalink)
    if html is None:
        fail(f"{permalink}: nav entry has no built page")
        return

    sidebar = nav_block(html, '<nav class="wiki-index"')
    if sidebar is None:
        fail(f"{page_name}: no wiki sidebar")
        return

    links = nav_links(sidebar)
    expected_hrefs = [n["permalink"] for n in nav]
    expected_titles = [n["title"] for n in nav]
    got_hrefs = [href for href, _, _ in links]
    got_titles = [text for _, _, text in links]

    if got_hrefs != expected_hrefs:
        fail(
            f"{page_name}: sidebar is not the whole book in order\n    got {got_hrefs}"
        )
    if got_titles != expected_titles:
        fail(
            f"{page_name}: sidebar titles drift from the nav data\n"
            f"    got {got_titles}\n    expected {expected_titles}"
        )

    current = [i for i, (_, is_current, _) in enumerate(links) if is_current]
    if len(current) != 1:
        fail(
            f"{page_name}: sidebar has {len(current)} aria-current entries, expected 1"
        )
    elif got_hrefs[current[0]] != permalink:
        fail(
            f"{page_name}: aria-current marks {got_hrefs[current[0]]}, not {permalink}"
        )

    heading = re.search(r"<h1\b[^>]*>(.*?)</h1>", html, re.S)
    if heading is None:
        fail(f"{page_name}: no <h1>")
    else:
        text = text_of(heading.group(1))
        if text != title:
            fail(f"{page_name}: <h1> is {text!r}, the sidebar says {title!r}")

    breadcrumb = nav_block(html, '<nav class="kicker breadcrumbs"')
    if breadcrumb is None:
        fail(f"{page_name}: no breadcrumb nav")
    elif 'aria-label="Breadcrumb"' not in breadcrumb:
        fail(f"{page_name}: breadcrumb nav is unlabeled")

    index = next(i for i, n in enumerate(nav) if n["slug"] == slug)
    pager = nav_block(html, '<nav class="wiki-pager"')
    if pager is None:
        fail(f"{page_name}: no prev/next pager")
        return

    rels = rel_links(pager)
    neighbours = (
        ("prev", nav[index - 1] if index > 0 else None),
        ("next", nav[index + 1] if index + 1 < len(nav) else None),
    )
    for rel, neighbour in neighbours:
        href = rels.get(rel)
        if neighbour is None:
            if href:
                fail(
                    f"{page_name}: {rel} points at {href}, but this page is at the "
                    "edge of the book"
                )
            continue
        if href is None:
            fail(f"{page_name}: missing {rel} link to {neighbour['permalink']}")
        elif href != neighbour["permalink"]:
            fail(
                f"{page_name}: {rel} points at {href}, expected {neighbour['permalink']}"
            )


def check_built_wiki(nav):
    """Nothing may live under /wiki/ outside the book."""
    allowed = {entry["permalink"].strip("/") for entry in nav}
    for path in glob.glob(
        os.path.join(SITE, "wiki", "**", "index.html"), recursive=True
    ):
        rel = os.path.relpath(path, SITE).replace(os.sep, "/")
        directory = rel[: -len("index.html")].strip("/")
        if directory not in allowed:
            fail(f"_site/{rel}: built page that the wiki nav does not list")


def check_wiki_links_resolve(nav):
    """Any /wiki/ href in the built site — header, body, pager — is in the book."""
    allowed = {entry["permalink"] for entry in nav}
    for path in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True):
        with open(path, encoding="utf-8") as handle:
            html = handle.read()
        rel = os.path.relpath(path, SITE)
        for href in re.findall(rf'href="({PREFIX}/wiki/[^"]*)"', html):
            target = as_permalink(href)
            if target not in allowed:
                fail(f"{rel}: links to {href}, which is not a page in the wiki book")


def main():
    nav = nav_entries()
    if nav:
        check_book(nav)
        check_built_wiki(nav)
        for entry in nav:
            check_page(entry, nav)
        check_wiki_links_resolve(nav)

    if errors:
        print(f"FAIL: {len(errors)} wiki navigation problem(s)")
        for error in errors:
            print(f"  - {error}")
        return 1

    print(
        f"OK: wiki book renders {len(nav)} pages in order, "
        "sidebar and prev/next consistent"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
