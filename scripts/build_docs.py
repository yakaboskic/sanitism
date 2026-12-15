"""Build sanitism.dev: the landing page in site/ plus the documentation in docs/.

    uv run python scripts/build_docs.py            # → _site/
    uv run python scripts/build_docs.py --serve    # build, then http://127.0.0.1:8000/docs/

The Markdown files in docs/ are the only copy of the documentation. Each page
in docs/nav.yaml becomes _site/docs/<page>.html, and its Markdown is published
next to it for agents, with /llms.txt (the list) and /llms-full.txt (all of
it). A page that nav.yaml doesn't list, or a link to a page, heading or file
that isn't there, stops the build.
"""
from __future__ import annotations

import argparse
import functools
import html
import http.server
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://sanitism.dev"
SOURCE = "https://github.com/yakaboskic/sanitism/blob/main/docs"
EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)


class DocsError(Exception):
    """Something in docs/ that has to be fixed before the site can be built."""


@dataclass
class Page:
    file: str
    title: str
    about: str
    section: str
    text: str = ""
    body: str = ""
    headings: list[tuple[int, str, str]] = field(default_factory=list)  # (level, id, html)
    links: list[str] = field(default_factory=list)

    @property
    def out(self) -> str:
        return self.file[:-3] + ".html"


def slug(text: str) -> str:
    """The id GitHub gives a heading, so one anchor works in both places."""
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def fence_title(info: str) -> str | None:
    """`yaml title=pipelines/x/workflow.cwl` → the path."""
    m = re.search(r"\btitle=(\S+)", info)
    return m[1] if m else None


def titled_blocks(text: str) -> dict[str, str]:
    """The files a page shows in full, by path: the tutorial's test writes them out."""
    return {path: t.content for t in MarkdownIt().parse(text)
            if t.type == "fence" and (path := fence_title(t.info))}


def load(docs: Path) -> list[Page]:
    pages = [Page(section=s["section"], **p)
             for s in yaml.safe_load((docs / "nav.yaml").read_text("utf-8")) for p in s["pages"]]
    listed, there = [p.file for p in pages], {p.name for p in docs.glob("*.md")}
    if len(set(listed)) != len(listed):
        raise DocsError("nav.yaml lists a page twice")
    if missing := set(listed) - there:
        raise DocsError(f"nav.yaml lists {', '.join(sorted(missing))}, which docs/ doesn't have")
    if unlisted := there - set(listed):
        raise DocsError(f"nav.yaml doesn't list {', '.join(sorted(unlisted))}")
    for p in pages:
        p.text = (docs / p.file).read_text("utf-8")
    return pages


def href(target: str) -> str:
    """A link as it stands in docs/ → as it has to be under /docs/ on the site."""
    if EXTERNAL.match(target):
        return target
    path, hash_, anchor = target.partition("#")
    if path.startswith("../site/"):
        path = "../" + path[len("../site/"):]
    elif path.endswith(".md"):
        path = path[:-3] + ".html"
    return path + hash_ + anchor


def render(page: Page) -> None:
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    tokens = md.parse(page.text)
    seen: dict[str, int] = {}
    for i, t in enumerate(tokens):
        if t.type == "heading_open":
            inline = tokens[i + 1]
            plain = "".join(c.content for c in inline.children if c.type in ("text", "code_inline"))
            id_ = slug(plain)
            n = seen[id_] = seen.get(id_, -1) + 1
            id_ = f"{id_}-{n}" if n else id_
            t.attrSet("id", id_)
            page.headings.append((int(t.tag[1]), id_, md.renderer.render(inline.children, md.options, {})))
        for c in t.children or []:
            key = {"link_open": "href", "image": "src"}.get(c.type)
            if key:
                page.links.append(c.attrGet(key))
                c.attrSet(key, href(c.attrGet(key)))

    def fence(tokens, idx, options, env):
        t = tokens[idx]
        title = fence_title(t.info)
        head = f'<span class="file">{html.escape(title)}</span>' if title else ""
        return (f'<div class="code">{head}<pre tabindex="0"><code>{html.escape(t.content)}</code></pre>'
                '<button type="button" class="copy">Copy</button></div>\n')

    md.renderer.rules["fence"] = fence
    md.renderer.rules["table_open"] = lambda *a: '<div class="table"><table>\n'
    md.renderer.rules["table_close"] = lambda *a: "</table></div>\n"
    page.body = md.renderer.render(tokens, md.options, {})


def check_links(pages: list[Page], docs: Path) -> None:
    anchors = {p.file: {h[1] for h in p.headings} for p in pages}
    bad = []
    for p in pages:
        for link in p.links:
            if EXTERNAL.match(link):
                continue
            path, _, anchor = link.partition("#")
            if path.startswith("../site/"):
                ok = (docs / path).is_file()
            else:
                target = path or p.file
                ok = target in anchors and (not anchor or anchor in anchors[target])
            if not ok:
                bad.append(f"docs/{p.file}: {link}")
    if bad:
        raise DocsError("links that lead nowhere:\n  " + "\n  ".join(bad))


def sidebar(pages: list[Page], current: Page) -> str:
    out, section = [], None
    for p in pages:
        if p.section != section:
            out.append(("</ul>" if section else "") + f"<h2>{html.escape(p.section)}</h2><ul>")
            section = p.section
        here = ' aria-current="page"' if p is current else ""
        out.append(f'<li><a href="{p.out}"{here}>{html.escape(p.title)}</a></li>')
    return "\n".join(out) + "</ul>"


def page_html(template: str, pages: list[Page], i: int) -> str:
    p = pages[i]
    contents = "".join(f'<li><a href="#{id_}">{text}</a></li>' for level, id_, text in p.headings if level == 2)
    if contents:
        contents = f"<h2>On this page</h2><ul>{contents}</ul>"
    turn = ""
    if i:
        turn += f'<a rel="prev" href="{pages[i - 1].out}"><span>Previous</span>{html.escape(pages[i - 1].title)}</a>'
    if i + 1 < len(pages):
        turn += f'<a rel="next" href="{pages[i + 1].out}"><span>Next</span>{html.escape(pages[i + 1].title)}</a>'
    values = {
        "TITLE": "Sanitism documentation" if p.file == "index.md" else f"{html.escape(p.title)} · Sanitism",
        "ABOUT": html.escape(p.about, quote=True), "MARKDOWN": p.file, "SOURCE": f"{SOURCE}/{p.file}",
        "SIDEBAR": sidebar(pages, p), "CONTENTS": contents, "TURN": turn, "BODY": p.body,
    }
    return re.sub(r"@@([A-Z]+)@@", lambda m: values[m[1]], template)


def plain(page: Page) -> str:
    """The Markdown as published: only the path to the site's images differs."""
    return page.text.replace("](../site/", "](../")


def build(out: Path, docs: Path = ROOT / "docs", site: Path = ROOT / "site") -> list[Page]:
    pages = load(docs)
    for p in pages:
        render(p)
    check_links(pages, docs)
    template = (ROOT / "scripts" / "docs.html").read_text("utf-8")
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(site, out, ignore=shutil.ignore_patterns(".DS_Store"))
    (out / "docs").mkdir()
    for i, p in enumerate(pages):
        (out / "docs" / p.out).write_text(page_html(template, pages, i), "utf-8")
        (out / "docs" / p.file).write_text(plain(p), "utf-8")
    index = ["# Sanitism", "",
             "> One repository for a piece of research: pipelines, the claims made from them, and the papers "
             "and talks that print those claims, with every number traceable to the run behind it.", ""]
    section = None
    for p in pages:
        if p.section != section:
            index += ([""] if section else []) + [f"## {p.section}", ""]
            section = p.section
        index.append(f"- [{p.title}]({BASE}/docs/{p.file}): {p.about}")
    (out / "llms.txt").write_text("\n".join(index) + "\n", "utf-8")
    (out / "llms-full.txt").write_text(
        "\n\n".join(f"<!-- {BASE}/docs/{p.file} -->\n\n{plain(p).strip()}" for p in pages) + "\n", "utf-8")
    return pages


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=ROOT / "_site")
    ap.add_argument("--serve", action="store_true", help="then serve it on this machine")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    if a.out.exists() and any(a.out.iterdir()) and not (a.out / "llms.txt").is_file():
        print(f"error: {a.out} isn't a folder this script built; it would be replaced", file=sys.stderr)
        return 1
    try:
        pages = build(a.out)
    except DocsError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"  → {a.out}  ({len(pages)} pages of documentation)")
    if a.serve:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(a.out))
        with http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler) as server:
            print(f"  http://127.0.0.1:{a.port}/        the landing page")
            print(f"  http://127.0.0.1:{a.port}/docs/   the documentation (Ctrl-C stops)")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
