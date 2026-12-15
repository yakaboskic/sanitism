"""`sanitism init`: a paper, its talks and what they share, in one repository.

Nothing here is a third template. `init` runs `document-sanity init` into
`docs/` and `presentation-sanity init` into `present/`, each from the snapshot
and with the version pin of the tool installed next to this package, then adds
the thin layer that makes them one repository:

- `shared/`: a manifest (with `figures/` and `tables/`) that every starter
  manifest on both sides imports from;
- a root `pyproject.toml`, a uv workspace over the two folders, so there is
  one environment and one lock;
- a `Makefile`, `README.md`, `AGENTS.md` and `.gitignore`;
- both agent skills, installed once at the root.

The repository root is deliberately not a project of either tool. Each tool
finds its own root by walking up, so commands run from inside `docs/` or
`present/`, or from the root with `--root`.
"""

from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import __version__

DOCS = "docs"
PRESENT = "present"
SHARED = "shared"
OVERLAY = Path(__file__).parent / "overlay"
SKILL = Path(__file__).parent / "skill"
# Claude Code reads .claude/skills/; Codex, Pi, Cursor and others .agents/skills/.
SKILL_DIRS = (".claude/skills", ".agents/skills")
WORKFLOW = ".github/workflows/pages.yml"
_NAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?$")

IMPORT_BLOCK = """
# What this manifest takes from the rest of the repository: every variable,
# figure and table declared in shared/manifest.yaml (written by `sanitism
# init`). Narrow it with `variables: [a, b]`, or add another `- from:` for a
# document or the presentation project.
imports:
  - from: {path}
"""


class InitError(Exception):
    """The project could not be set up as asked."""


@dataclass
class Answers:
    slug: str
    title: str
    author: str | None = None
    email: str | None = None
    description: str | None = None


@dataclass
class Result:
    dest: Path
    answers: Answers
    documents: list[str] = field(default_factory=list)
    presentations: list[str] = field(default_factory=list)
    written: list[str] = field(default_factory=list)
    tools: dict[str, str] = field(default_factory=dict)
    git: str | None = None


def slugify(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", name.strip()).strip("-._").lower()
    return slug or "project"


def git_config(key: str) -> str | None:
    try:
        out = subprocess.run(
            ["git", "config", "--get", key], capture_output=True, text=True, check=False
        ).stdout.strip()
    except OSError:
        return None
    return out or None


def tool_version(module: str) -> str:
    return __import__(module).__version__


# ── the root layer ───────────────────────────────────────────────────────────

def _render(name: str, values: dict[str, str]) -> str:
    text = (OVERLAY / name).read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace(f"@@{key}@@", value)
    left = re.findall(r"@@[A-Z_]+@@", text)
    if left:
        raise InitError(f"{name}: unfilled {', '.join(sorted(set(left)))}")
    return text


def _toml(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def index_html(title: str) -> str:
    """The landing page `make site` writes: one line, safe inside '…' in a recipe."""
    t = html.escape(title, quote=True)
    page = (
        '<!doctype html><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{t}</title>"
        "<style>:root{color-scheme:light dark}"
        "body{font:16px/1.6 ui-sans-serif,system-ui,sans-serif;max-width:34rem;"
        "margin:18vh auto;padding:0 1.5rem}"
        "h1{font-size:1.6rem;font-weight:600;margin:0 0 1.5rem}"
        "ul{list-style:none;padding:0}li{margin:.7rem 0}"
        "a{text-decoration:none;border-bottom:1px solid currentColor;font-weight:500}"
        "span{opacity:.55;font-size:.85em;margin-left:.6em}</style>"
        f"<h1>{t}</h1><ul>"
        '<li><a href="./docs/">Documents</a><span>papers and proposals: HTML, PDF, Word</span></li>'
        '<li><a href="./present/">Presentations</a><span>slide decks and posts</span></li>'
        "</ul>"
    )
    # html.escape turned every ' into &#x27;, so '…' in the recipe stays closed;
    # make reads $ as a variable.
    return page.replace("$", "$$")


def root_files(a: Answers, first_doc: str, first_presentation: str) -> dict[str, str]:
    description = a.description or f"{a.title}: the paper, the talks and what they share"
    values = {
        "SLUG": a.slug,
        "TITLE": a.title,
        "DESCRIPTION": description,
        "FIRST_DOC": first_doc,
        "FIRST_PRESENTATION": first_presentation,
    }
    return {
        "pyproject.toml": _render(
            "pyproject.toml.tmpl", {**values, "DESCRIPTION": _toml(description)}),
        "Makefile": _render("Makefile.tmpl", {"INDEX_HTML": index_html(a.title)}),
        "README.md": _render("README.md.tmpl", values),
        "AGENTS.md": _render("AGENTS.md.tmpl", {}),
        ".gitignore": _render("gitignore.tmpl", {}),
        f"{SHARED}/manifest.yaml": _render("shared/manifest.yaml.tmpl", {}),
        f"{SHARED}/README.md": _render("shared/README.md.tmpl", {}),
        f"{SHARED}/tables/example.csv": (OVERLAY / "shared/tables/example.csv").read_text(),
    }


def skill_files() -> dict[str, bytes]:
    """The three agent skills, for the root's .claude/skills and .agents/skills."""
    from document_sanity.init_project import skill_dir as document_skill
    from presentation_sanity.init_project import skill_dir as presentation_skill

    files: dict[str, bytes] = {}
    for name, source in (
        ("sanitism", SKILL),
        ("document-sanity", document_skill()),
        ("presentation-sanity", presentation_skill()),
    ):
        for path in sorted(source.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store":
                rel = path.relative_to(source).as_posix()
                for base in SKILL_DIRS:
                    files[f"{base}/{name}/{rel}"] = path.read_bytes()
    return files


# ── the two sides ────────────────────────────────────────────────────────────

def _run_tool(module: str, args: list[str]) -> None:
    proc = subprocess.run(
        [sys.executable, "-m", module, *args], capture_output=True, text=True, check=False
    )
    if proc.returncode != 0:
        detail = (proc.stderr.strip() or proc.stdout.strip() or "no output").strip()
        raise InitError(f"`{module.replace('_', '-')} {' '.join(args[:2])}` failed:\n{detail}")


def _common(a: Answers, suffix: str) -> list[str]:
    args = ["--yes", "--no-skills", "--name", f"{a.slug}-{suffix}", "--title", a.title]
    for flag, value in (("--author", a.author), ("--email", a.email)):
        if value:
            args += [flag, value]
    return args


def add_import(manifest: Path, shared: Path) -> bool:
    """Point `manifest` at `shared`; False when it already has an `imports:`."""
    text = manifest.read_text(encoding="utf-8")
    raw = yaml.safe_load(text) or {}
    if not isinstance(raw, dict) or raw.get("imports"):
        return False
    rel = Path(os.path.relpath(shared, manifest.parent)).as_posix()
    manifest.write_text(
        text.rstrip("\n") + "\n" + IMPORT_BLOCK.format(path=rel), encoding="utf-8"
    )
    yaml.safe_load(manifest.read_text(encoding="utf-8"))  # still one valid document
    return True


def documents(docs: Path) -> list[str]:
    src = docs / "src"
    if not src.is_dir():
        return []
    return sorted(d.name for d in src.iterdir() if (d / "manifest.yaml").is_file())


def presentations(present: Path) -> list[str]:
    base = present / "presentations"
    if not base.is_dir():
        return []
    return sorted(
        d.relative_to(base).as_posix()
        for d in base.rglob("*")
        if d.is_dir() and ((d / "slides.md").is_file() or (d / "blog.md").is_file())
    )


def _is_tool_project(dest: Path) -> str | None:
    if (dest / "manifest.yaml").is_file() and (dest / "presentations").is_dir():
        return "a presentation-sanity project"
    if documents(dest):
        return "a document-sanity project"
    return None


def create_project(
    dest: Path,
    answers: Answers,
    *,
    starters: list[str] | None = None,
    first: str | None = None,
    skills: bool = True,
    force: bool = False,
    git: bool = False,
) -> Result:
    """Set up `dest`: docs/, present/, shared/ and the root layer."""
    if not _NAME_RE.match(answers.slug):
        raise InitError(f"{answers.slug!r} is not a usable project name (letters, digits, - . _)")
    if dest.exists() and not dest.is_dir():
        raise InitError(f"{dest} exists and is not a directory")
    kind = _is_tool_project(dest) if dest.is_dir() else None
    if kind:
        raise InitError(
            f"{dest} is already {kind}. sanitism puts each tool's project in its own "
            f"subfolder ({DOCS}/, {PRESENT}/) and keeps the root for what they share, "
            "so it can't be set up on top of one. Start in a new folder and move "
            "the existing project into it."
        )
    taken = [d for d in (DOCS, PRESENT) if (dest / d).is_dir() and any((dest / d).iterdir())]
    if taken and not force:
        raise InitError(
            f"{dest} already has {' and '.join(t + '/' for t in taken)}; nothing was "
            "written. --force lets each tool write into what is there (existing files "
            "that differ are still refused by the tool itself)."
        )

    # Decide the root layer before touching disk, so a conflict stops everything.
    first_presentation = first or "kickoff"
    placeholder = root_files(answers, "manuscript", first_presentation)
    extra = skill_files() if skills else {}
    conflicts = sorted(rel for rel in (*placeholder, *extra) if (dest / rel).exists())
    if conflicts and not force:
        shown = "\n".join(f"    {c}" for c in conflicts[:20])
        more = f"\n    … and {len(conflicts) - 20} more" if len(conflicts) > 20 else ""
        raise InitError(
            f"{dest} already has files this would replace; nothing was written:\n"
            f"{shown}{more}\n  --force overwrites them."
        )

    dest.mkdir(parents=True, exist_ok=True)
    doc_args = ["init", str(dest / DOCS), *_common(answers, DOCS)]
    for starter in starters or []:
        doc_args += ["--starter", starter]
    pres_args = ["init", str(dest / PRESENT), *_common(answers, PRESENT)]
    if first:
        pres_args += ["--first", first]
    if force:
        doc_args.append("--force")
        pres_args.append("--force")
    _run_tool("document_sanity", doc_args)
    _run_tool("presentation_sanity", pres_args)

    docs = documents(dest / DOCS)
    talks = presentations(dest / PRESENT)
    if not docs:
        raise InitError(f"document-sanity made no document under {dest / DOCS / 'src'}")
    shared = dest / SHARED
    for doc in docs:
        add_import(dest / DOCS / "src" / doc / "manifest.yaml", shared)
    add_import(dest / PRESENT / "manifest.yaml", shared)

    first_doc = "manuscript" if "manuscript" in docs else docs[0]
    files = root_files(answers, first_doc, talks[0] if talks else first_presentation)
    written: list[str] = []
    for rel, text in files.items():
        path = dest / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(rel)
    for rel, data in extra.items():
        path = dest / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        written.append(rel)

    result = Result(
        dest, answers, docs, talks, written,
        tools={
            "document-sanity": tool_version("document_sanity"),
            "presentation-sanity": tool_version("presentation_sanity"),
        },
    )
    if git:
        result.git = git_init(
            dest,
            f"Start {answers.slug} with sanitism {__version__}\n\n"
            + "\n".join(f"{name} {version}" for name, version in result.tools.items()),
        )
    return result


def git_init(dest: Path, message: str) -> str:
    """`git init` and a first commit; says what happened.

    A folder that is already inside a repository is left alone, as both tools'
    own `init --git` do: `git add -A` there would stage the enclosing tree.
    """
    if shutil.which("git") is None:
        return "git not found: skipped"

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", *args], cwd=dest, capture_output=True, text=True)

    if run("rev-parse", "--is-inside-work-tree").stdout.strip() == "true":
        return "already inside a git repository: left it alone (commit when ready)"
    if run("init", "-q", "-b", "main").returncode != 0 and run("init", "-q").returncode != 0:
        return "git init failed"
    run("add", "-A")
    commit = run("commit", "-q", "-m", message)
    if commit.returncode != 0:
        return "git repository created; the first commit failed (set git user.name and user.email)"
    return "git repository created with a first commit"


# ── pages ────────────────────────────────────────────────────────────────────

TEX_STEP = """\
      - name: Install TeX (pdflatex, bibtex)
        run: |
          sudo apt-get update
          sudo apt-get install -y --no-install-recommends \\
            texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended lmodern
"""
TEX_NOTE = """
#
# PDFs need TeX: the build job installs a TeX Live subset from Ubuntu's
# packages (about a minute or two per run). If a template \\usepackage's
# something outside it, the PDF step fails with a missing .sty. Rerun with
# `pages init --no-pdf --force` to publish HTML and Word only."""


def find_root(start: Path) -> Path | None:
    """The nearest folder at or above `start` that `sanitism init` set up."""
    start = start.resolve()
    for d in (start, *start.parents):
        if (d / DOCS).is_dir() and (d / PRESENT).is_dir() and (d / "Makefile").is_file():
            return d
    return None


def render_workflow(*, branch: str = "main", pdf: bool = True) -> str:
    return _render("pages.yml.tmpl", {
        "VERSION": __version__,
        "BRANCH": branch,
        "TEX_STEP": TEX_STEP if pdf else "",
        "TEX_NOTE": TEX_NOTE if pdf else "",
        "DOCS_FLAGS": "" if pdf else "--no-pdf",
    })


def pages_init(
    root: Path, *, branch: str = "main", pdf: bool = True, force: bool = False
) -> tuple[Path, list[str]]:
    """Write the one workflow that publishes both sides. Returns (path, notes)."""
    makefile = root / "Makefile"
    if not re.search(r"^site:", makefile.read_text(encoding="utf-8"), re.M):
        raise InitError(
            f"{makefile} has no `site` target; the workflow runs `make site`. "
            "Restore it from a fresh `sanitism init`."
        )
    path = root / WORKFLOW
    text = render_workflow(branch=branch, pdf=pdf)
    if path.is_file() and path.read_text(encoding="utf-8") != text and not force:
        raise InitError(f"{path} exists and differs; --force replaces it")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")

    notes = []
    for lock, how in (
        ("uv.lock", "uv sync"),
        (f"{PRESENT}/package-lock.json", f"npm install in {PRESENT}/"),
    ):
        if not (root / lock).is_file():
            notes.append(f"no {lock}: run `{how}` and commit it (the workflow installs from it)")
    for nested in (f"{DOCS}/{WORKFLOW}", f"{PRESENT}/{WORKFLOW}"):
        if (root / nested).is_file():
            notes.append(
                f"{nested} is never run by GitHub (workflows live at the repository "
                "root): delete it"
            )
    return path, notes


# ── update ───────────────────────────────────────────────────────────────────

MINTED_DIR = ".sanitism/"


def _ignore_minted(root: Path, *, dry_run: bool = False) -> None:
    """Add `.sanitism/` (what `sanitism accounts mint` writes) to the root .gitignore of a project
    made before it was there."""
    path = root / ".gitignore"
    text = ""
    if path.is_file():
        with path.open(encoding="utf-8", newline="") as fh:
            text = fh.read()
    if any(line.strip() in (".sanitism", ".sanitism/", "/.sanitism", "/.sanitism/") for line in text.splitlines()):
        return
    if dry_run:
        print(f"  .gitignore: would add {MINTED_DIR} (the minted copies of the accounts)")
        return
    eol = "\r\n" if "\r\n" in text else "\n"
    if text and not text.endswith("\n"):
        text += eol
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text + MINTED_DIR + eol)
    print(f"  .gitignore: added {MINTED_DIR} (the minted copies of the accounts)")


def _update_skill(root: Path, *, dry_run: bool = False) -> None:
    """Refresh sanitism's own skill wherever the project keeps agent skills."""
    for base in SKILL_DIRS:
        if not (root / base).is_dir():
            continue  # a project made with --no-skills
        prefix = f"{base}/sanitism/"
        new = {k: v for k, v in skill_files().items() if k.startswith(prefix)}
        stale = [k for k, v in new.items()
                 if not (root / k).is_file() or (root / k).read_bytes() != v]
        for rel in stale if not dry_run else ():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(new[rel])
        state = "up to date" if not stale else f"{len(stale)} file(s) {'to write' if dry_run else 'written'}"
        print(f"  {prefix}: {state}")


def update_project(
    root: Path, *, shared: bool = False, lock: bool = True, dry_run: bool = False
) -> int:
    """Bring both sides up to the tools installed next to this package.

    Runs each tool's own `update` in its folder (the pin, the agent skill at
    this root, and for `present/` the shared Vue layer), then re-resolves the
    workspace's one lock. Returns a process exit code; the tools print what
    they did.
    """
    flags = ["--no-lock"] + (["--dry-run"] if dry_run else [])
    status = 0
    for module, folder, extra in (
        ("document_sanity", DOCS, []),
        ("presentation_sanity", PRESENT, ["--shared"] if shared else []),
    ):
        proc = subprocess.run(
            [sys.executable, "-m", module, "update", "--root", str(root / folder), *flags, *extra]
        )
        status = status or proc.returncode
    workflow = root / WORKFLOW
    if workflow.is_file():
        m = re.search(r"Written by `sanitism pages init` \(v([^)]+)\)", workflow.read_text(encoding="utf-8"))
        if m and m.group(1) != __version__:
            print(f"  note: {WORKFLOW} was written by sanitism v{m.group(1)}: "
                  "`sanitism pages init --force` regenerates it")
    _ignore_minted(root, dry_run=dry_run)
    _update_skill(root, dry_run=dry_run)
    # DAPPER stays where the project pinned it: another release can mint other ids.
    from .install import find_pin

    pin = find_pin(root)
    if pin is not None:
        release = f"DAPPER {pin.version}" if pin.version else f"DAPPER ({pin.requirement})"
        print(f"  {release} stays pinned in {pin.where} (update never moves it; "
              "`sanitism accounts install --dapper <version>` does)")
    if status or dry_run:
        return status
    if not lock:
        print("  uv.lock: not run (--no-lock): run `uv lock`")
    elif shutil.which("uv") is None:
        print("  uv.lock: uv not found: install it, then run `uv lock`")
    else:
        proc = subprocess.run(["uv", "lock"], cwd=root, capture_output=True, text=True)
        if proc.returncode != 0:
            tail = "\n".join(
                "    " + line for line in (proc.stderr.strip() or proc.stdout.strip()).splitlines()[-6:])
            print(f"  uv.lock: `uv lock` failed; the pins are moved, fix this and run it again:\n{tail}",
                  file=sys.stderr)
            return 1
        print("  uv.lock: re-resolved (one lock for docs/ and present/)")
    print("\n  next:\n    uv sync                # install the new releases")
    return 0
