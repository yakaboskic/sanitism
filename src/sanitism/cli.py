"""`sanitism`: set up one repository for a paper, its talks and what they share."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from . import project as pj


def _ask(prompt: str, default: str | None) -> str | None:
    shown = f" [{default}]" if default else ""
    try:
        answer = input(f"  {prompt}{shown}: ").strip()
    except EOFError:
        answer = ""
    return answer or default


def cmd_init(args: argparse.Namespace) -> int:
    dest = Path(args.dir).resolve()
    interactive = not args.yes and sys.stdin.isatty()
    slug = args.name or pj.slugify(dest.name)
    title = args.title or (
        _ask("Title", slug.replace("-", " ").title()) if interactive
        else slug.replace("-", " ").title()
    )
    author = args.author or pj.git_config("user.name")
    email = args.email or pj.git_config("user.email")
    if interactive:
        author = args.author or _ask("Author", author)
        email = args.email or _ask("Email", email)
    answers = pj.Answers(slug, title or slug, author, email, args.description)

    starters = [s for group in (args.starter or []) for s in group.split(",") if s]
    try:
        result = pj.create_project(
            dest, answers,
            starters=starters or None, first=args.first,
            skills=not args.no_skills, force=args.force, git=args.git,
        )
    except pj.InitError as e:
        print(f"  error: {e}", file=sys.stderr)
        return 1

    here = Path.cwd().resolve()
    shown = dest.relative_to(here) if dest.is_relative_to(here) else dest
    tools = ", ".join(f"{name} {version}" for name, version in result.tools.items())
    print(f"  → {shown}  ({answers.slug}, {tools})")
    print(f"    docs/      {', '.join('src/' + d + '/' for d in result.documents)}")
    print(f"    present/   {', '.join('presentations/' + p + '/' for p in result.presentations)}")
    print("    shared/    manifest.yaml, imported by every manifest above")
    if result.git:
        print(f"    git: {result.git}")
    first_doc = "manuscript" if "manuscript" in result.documents else result.documents[0]
    first_talk = result.presentations[0] if result.presentations else "kickoff"
    print("\n  next:")
    if dest != here:
        print(f"    cd {shown}")
    print("    make install                       # uv sync (one .venv), npm install in present/")
    print("                                       #   manim needs ffmpeg, cairo, pango, LaTeX;")
    print("                                       #   `uv sync --no-default-groups` skips it")
    print(f"    make docs-html VERSION={first_doc}   # → docs/out/{first_doc}/html/index.html")
    print(f"    make dev TARGET={first_talk}:slides      # the deck, with live reload")
    print("    make check                         # both sides, before you share")
    return 0


def cmd_pages_init(args: argparse.Namespace) -> int:
    root = pj.find_root(Path(args.root))
    if root is None:
        print(
            f"  error: no sanitism project at or above {Path(args.root).resolve()} "
            f"(a folder with {pj.DOCS}/, {pj.PRESENT}/ and a Makefile)",
            file=sys.stderr,
        )
        return 1
    try:
        path, notes = pj.pages_init(
            root, branch=args.branch, pdf=not args.no_pdf, force=args.force
        )
    except pj.InitError as e:
        print(f"  error: {e}", file=sys.stderr)
        return 1
    print(f"  → {path.relative_to(root)}")
    print("    A Pages site is PUBLIC, even when the repository is private: every")
    print("    document under docs/ and every presentation under present/ is published.")
    print("    One-time setup: Settings → Pages → Build and deployment → Source: GitHub Actions.")
    for note in notes:
        print(f"    note: {note}")
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    root = pj.find_root(Path(args.root))
    if root is None:
        print(
            f"  error: no sanitism project at or above {Path(args.root).resolve()} "
            f"(a folder with {pj.DOCS}/, {pj.PRESENT}/ and a Makefile)",
            file=sys.stderr,
        )
        return 1
    if args.dry_run:
        print("  (dry run: nothing is written)")
    return pj.update_project(
        root, shared=args.shared, lock=not args.no_lock, dry_run=args.dry_run
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sanitism",
        description="One repository for a paper, its talks and what they share.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_init = sub.add_parser(
        "init",
        help="Set up DIR with docs/ (document-sanity), present/ (presentation-sanity) and shared/",
        description=(
            "Run each tool's own `init` into DIR/docs and DIR/present, then add what "
            "makes them one repository: shared/manifest.yaml (imported by every starter "
            "manifest), a uv workspace so there is one environment, a Makefile, README, "
            "AGENTS.md and both agent skills. Existing files are never overwritten "
            "without --force."
        ),
    )
    p_init.add_argument("dir", nargs="?", default=".", metavar="DIR", help="Default: the current folder")
    p_init.add_argument("--name", help="Project name (kebab-case; default: DIR's name)")
    p_init.add_argument("--title", help="Title of the work (documents and the presentation project)")
    p_init.add_argument("--author", help="Author name (default: git config user.name)")
    p_init.add_argument("--email", help="Author email (default: git config user.email)")
    p_init.add_argument("--description", help="One-line description")
    p_init.add_argument("--starter", action="append", metavar="NAME",
                        help="Starter documents to keep in docs/: manuscript, proposal, or both "
                             "(default: both; repeat or comma-separate)")
    p_init.add_argument("--first", metavar="FOLDER",
                        help="First presentation's folder under present/presentations/ (default: kickoff)")
    p_init.add_argument("-y", "--yes", action="store_true", help="Don't prompt; use defaults")
    p_init.add_argument("--git", action="store_true", help="git init and make a first commit")
    p_init.add_argument("--force", action="store_true", help="Overwrite files that already exist")
    p_init.add_argument("--no-skills", action="store_true", help="Don't install the agent skills")
    p_init.set_defaults(func=cmd_init)

    p_update = sub.add_parser(
        "update",
        help="Bring docs/ and present/ up to the current releases of both tools",
        description=(
            "Run `document-sanity update` in docs/ and `presentation-sanity update` in "
            "present/, with the tools installed next to this package: each moves its "
            "version pin, refreshes its agent skill at the repository root, and "
            "present/ gets the files its shared/ Vue layer lacks. Then re-resolve "
            "the one uv.lock. Run the newest release to update to it: "
            "`uvx sanitism@latest update`."
        ),
    )
    p_update.add_argument("--root", "-r", default=".", help="Where to start (the root is found by walking up)")
    p_update.add_argument("--shared", action="store_true",
                          help="Also take the template's version of present/shared/ files that differ")
    p_update.add_argument("--no-lock", action="store_true", help="Don't run `uv lock`")
    p_update.add_argument("--dry-run", action="store_true", help="Say what would change; write nothing")
    p_update.set_defaults(func=cmd_update)

    p_pages = sub.add_parser("pages", help="Publish on GitHub Pages")
    pages_sub = p_pages.add_subparsers(dest="pages_command")
    p_pages_init = pages_sub.add_parser(
        "init",
        help="Write the one workflow that builds docs/ and present/ into a single site",
        description=(
            "Write .github/workflows/pages.yml at the repository root. It runs "
            "`make site` and deploys site/: docs/ under /docs/, present/ under "
            "/present/. A Pages site is public, even from a private repository."
        ),
    )
    p_pages_init.add_argument("--root", "-r", default=".", help="Where to start (the root is found by walking up)")
    p_pages_init.add_argument("--branch", default="main", help="Branch that deploys (default: main)")
    p_pages_init.add_argument("--no-pdf", action="store_true", help="Publish HTML and Word only (no TeX on the runner)")
    p_pages_init.add_argument("--force", action="store_true", help="Replace an existing workflow")
    p_pages_init.set_defaults(func=cmd_pages_init)
    p_pages.set_defaults(func=lambda args: (p_pages.print_help(), 0)[1])
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
