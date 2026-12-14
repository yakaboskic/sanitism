"""`sanitism`: set up one repository for a paper, its talks and what they share."""

from __future__ import annotations

import argparse
import json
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


def _root_or_error(start: str) -> Path | None:
    root = pj.find_root(Path(start))
    if root is None:
        print(
            f"  error: no sanitism project at or above {Path(start).resolve()} "
            f"(a folder with {pj.DOCS}/, {pj.PRESENT}/ and a Makefile)",
            file=sys.stderr,
        )
    return root


def _shown(path: Path, root: Path) -> str:
    path = path.resolve()
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


def cmd_runs_record(args: argparse.Namespace) -> int:
    from . import runs as rr

    root = _root_or_error(args.root)
    if root is None:
        return 1
    run_args = rr.RunArgs(
        pipeline=args.pipeline, job=Path(args.job), outputs=Path(args.outputs),
        name=args.name, publish=args.publish or [], repeat=[Path(p) for p in args.repeat or []],
        runner=args.runner, runner_version=args.runner_version,
        batch_system=args.batch_system, force=args.force,
    )
    try:
        path, record = rr.write_record(root, run_args)
    except rr.RunError as e:
        print(f"  error: {e}", file=sys.stderr)
        return 1
    print(f"  → {_shown(path, root)}  ({record['run']}, code_version {record['code_version'][:12]})")
    for entry in record.get("inputs", []) + record["outputs"]:
        print(f"    {entry['port']:<16} {entry['sha256'][:12]}  {', '.join(entry['locations'])}")
    if "reproduced" in record:
        r = record["reproduced"]
        print(f"    reproduced: {r['runs']} runs, {'identical' if r['identical'] else 'NOT identical'}")
    return 0


def _accounts_call(fn, root: Path):
    """Run an accounts command, turning a missing DAPPER or a bad account into `error:`."""
    from . import accounts as ac
    from . import dapper as dp
    from . import install as inst
    from . import runs as rr

    try:
        return fn(ac)
    except dp.DapperMissing as e:
        pin = inst.find_pin(root)
        pinned = None if pin is None else (pin.version or "")
        print(f"  error: {dp.advice(e.detail, pinned)}", file=sys.stderr)
        return 1
    except (ac.AccountError, rr.RunError) as e:
        print(f"  error: {e}", file=sys.stderr)
        return 1


def cmd_accounts_install(args: argparse.Namespace) -> int:
    from . import dapper as dp
    from . import install as inst

    root = _root_or_error(args.root)
    if root is None:
        return 1
    try:
        version = dp.DAPPER_VERSION if args.dapper is None else args.dapper
        return inst.install(root, version, do_sync=not args.no_sync)
    except inst.InstallError as e:
        print(f"  error: {e}", file=sys.stderr)
        return 1


def _default_out(root: Path, rel: str) -> Path | None:
    """A default output path, refused (None, with an error) when a symlink would take it out of
    the project; an `--out` that is given is used as given, and printed where it really is."""
    real = (root / rel).resolve()
    if real.is_relative_to(root.resolve()):
        return real
    print(f"  error: {rel} leads to {real}, outside the project; give --out to write there",
          file=sys.stderr)
    return None


def cmd_accounts_mint(args: argparse.Namespace) -> int:
    root = _root_or_error(args.root)
    if root is None:
        return 1
    out = Path(args.out).resolve() if args.out else _default_out(root, ".sanitism/accounts")
    if out is None:
        return 1

    def run(ac) -> int:
        written = ac.mint(root, out)
        for path, count in written:
            print(f"  → {_shown(path, root)}  ({count} ids)")
        print(f"  → {_shown(out / 'handles.json', root)}")
        for path in ac.remove_stale(out, [p for p, _ in written]):
            print(f"  removed {_shown(path, root)} (its account is gone)")
        if not written:
            print(f"    no accounts under {ac.ACCOUNTS}/")
        return 0

    return _accounts_call(run, root)


def cmd_accounts_lint(args: argparse.Namespace) -> int:
    root = _root_or_error(args.root)
    if root is None:
        return 1

    def run(ac) -> int:
        results, overall = ac.lint(root)
        errors = warnings = 0
        for acc, findings, counts in results:
            print(f"  {acc.file}")
            for f in findings:
                print(f"    {'not checked' if f.severity == 'note' else f.severity}: {f.message}")
            errors += sum(f.severity == "error" for f in findings)
            warnings += sum(f.severity == "warning" for f in findings)
            print(f"    checked: {counts['locators']} value locator(s), {counts['files']} file(s) "
                  f"against run records, {counts['repo']} repo: location(s)")
        for f in overall:
            print(f"  {f.severity}: {f.message}")
            errors += f.severity == "error"
        if not results:
            print(f"  no accounts under {ac.ACCOUNTS}/")
        print(f"  {'FAIL' if errors else 'PASS'}: {len(results)} account(s), "
              f"{errors} error(s), {warnings} warning(s)")
        return 1 if errors else 0

    return _accounts_call(run, root)


def cmd_accounts_export(args: argparse.Namespace) -> int:
    root = _root_or_error(args.root)
    if root is None:
        return 1
    out = Path(args.out).resolve() if args.out else _default_out(root, "shared/evidence.json")
    if out is None:
        return 1

    def run(ac) -> int:
        text = ac.evidence_text(root)
        shown = _shown(out, root)
        if args.check:
            current = out.read_bytes() if out.is_file() else None
            if current == text.encode("utf-8"):
                print(f"  {shown} is up to date")
                return 0
            what = "does not exist" if current is None else "differs from what export would write"
            print(f"  error: {shown} {what}: run `sanitism accounts export`", file=sys.stderr)
            return 1
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(text.encode("utf-8"))      # the same bytes on every platform
        data = json.loads(text)
        print(f"  → {shown}  ({len(data['objects'])} objects, {len(data['variables'])} variables, "
              f"{len(data['files_by_sha256'])} files; DAPPER {data['dapper']})")
        return 0

    return _accounts_call(run, root)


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

    contract = "The formats are in docs/accounts-and-evidence.md."
    p_runs = sub.add_parser("runs", help="Record runs of the workflows under pipelines/")
    runs_sub = p_runs.add_subparsers(dest="runs_command")
    p_record = runs_sub.add_parser(
        "record",
        help="Write pipelines/PIPELINE/runs/<run>.yaml from a finished run",
        description=(
            "Write a run record from what the CWL runner printed: the workflow and job "
            "with their SHA-256, code_version (the git tree of workflow.cwl, tools/ and "
            "scripts/), the parameters, the containers, and every input and output file "
            "with its SHA-256 and where its bytes are (repo:, local: for a git-ignored "
            "path, or a storage root from pipelines/roots.yaml). sanitism does not run "
            "the workflow. " + contract
        ),
    )
    p_record.add_argument("pipeline", metavar="PIPELINE", help="Folder name under pipelines/")
    p_record.add_argument("--job", required=True, metavar="JOB",
                          help="The job file the run used (relative to here, or else to the project root)")
    p_record.add_argument("--outputs", required=True, metavar="OUTPUTS.json",
                          help="What the runner printed: one entry per workflow output, each with a `path`")
    p_record.add_argument("--name", metavar="RUN", help="Run name (default: today's date and the first free letter, 2026-12-14-a)")
    p_record.add_argument("--publish", action="append", metavar="PORT=PATH",
                          help="Copy an output into the repository at PATH (from the project root) "
                               "and record that location; repeat for each")
    p_record.add_argument("--repeat", action="append", metavar="OUTPUTS.json",
                          help="The printed outputs of another run of the same job, in its own output folder, "
                               "to fill `reproduced`; repeatable")
    p_record.add_argument("--runner", default="toil-cwl-runner", help="Runner name (default: toil-cwl-runner)")
    p_record.add_argument("--runner-version", metavar="V", help="Runner version (default: ask `RUNNER --version`)")
    p_record.add_argument("--batch-system", metavar="NAME", help="The runner's batch system, e.g. single_machine")
    p_record.add_argument("--force", action="store_true", help="Replace an existing record of that name, and published files whose bytes differ")
    p_record.add_argument("--root", "-r", default=".", help="Where to start (the root is found by walking up)")
    p_record.set_defaults(func=cmd_runs_record)
    p_runs.set_defaults(func=lambda args: (p_runs.print_help(), 0)[1])

    p_acc = sub.add_parser("accounts", help="Pin DAPPER in the project; mint, lint and export the accounts under accounts/")
    acc_sub = p_acc.add_subparsers(dest="accounts_command")
    p_install = acc_sub.add_parser(
        "install",
        help="Pin DAPPER at one release in the project's pyproject.toml and install it",
        description=(
            "Add the dependency group `accounts`, naming one DAPPER release, to the root "
            "pyproject.toml, add it to [tool.uv] default-groups, then run `uv sync` and "
            "check which DAPPER the project's environment holds. Comments and layout are "
            "kept. Needs no DAPPER itself, so `uvx sanitism accounts install` works; the "
            "other accounts commands then run in the project's environment: "
            "`uv run --with sanitism sanitism accounts lint`. " + contract
        ),
    )
    p_install.add_argument("--dapper", metavar="VERSION",
                           help="A release tag of github.com/broadinstitute/dapper "
                                "(default: the one this sanitism is tested with)")
    p_install.add_argument("--no-sync", action="store_true", help="Edit pyproject.toml only; don't run `uv sync`")
    p_install.add_argument("--root", "-r", default=".", help="Where to start (the root is found by walking up)")
    p_install.set_defaults(func=cmd_accounts_install)

    p_mint = acc_sub.add_parser(
        "mint",
        help="Write each account with its minted ids, and the map of handles to ids",
        description=(
            "Mint the DAPPER ids of every account under accounts/ (collections/ aside) and "
            "write DIR/<area>/<account>.dapper.yaml and DIR/handles.json. The account files "
            "keep their draft ids. " + contract
        ),
    )
    p_mint.add_argument("--out", metavar="DIR", help="Default: .sanitism/accounts/ at the project root")
    p_mint.add_argument("--root", "-r", default=".", help="Where to start (the root is found by walking up)")
    p_mint.set_defaults(func=cmd_accounts_mint)

    p_lint = acc_sub.add_parser(
        "lint",
        help="Check every account; exit 1 on an error",
        description=(
            "Check every account: DAPPER's scientific-account profile and identity check; "
            "every value locator against the file's bytes when they are here; every file a "
            "run wrote or read is in a run record with that SHA-256; every repo: location "
            "exists and has the recorded SHA-256; no score name is used by two claims. "
            + contract
        ),
    )
    p_lint.add_argument("--root", "-r", default=".", help="Where to start (the root is found by walking up)")
    p_lint.set_defaults(func=cmd_accounts_lint)

    p_export = acc_sub.add_parser(
        "export",
        help="Write the evidence file document-sanity reads (shared/evidence.json)",
        description=(
            "Write the evidence file: every record of every account by handle, the score "
            "names a manifest can trace, and the files by SHA-256. It is a function of the "
            "accounts, the run records and the workflow files only, so two exports of one "
            "commit are the same bytes. " + contract
        ),
    )
    p_export.add_argument("--out", metavar="FILE", help="Default: shared/evidence.json at the project root")
    p_export.add_argument("--check", action="store_true",
                          help="Write nothing; exit 1 when the file on disk differs from what export would write")
    p_export.add_argument("--root", "-r", default=".", help="Where to start (the root is found by walking up)")
    p_export.set_defaults(func=cmd_accounts_export)
    p_acc.set_defaults(func=lambda args: (p_acc.print_help(), 0)[1])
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
