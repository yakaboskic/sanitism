"""`sanitism accounts install`: pin DAPPER in the project and install it.

The project's root `pyproject.toml` gets a dependency group, `accounts`, that
names one DAPPER release, and `[tool.uv] default-groups` gains it so `uv sync`
installs it, the way `docs/` and `present/` each pin their tool. The file is
edited with tomlkit, so its comments and layout stay as they are.

Nothing here imports DAPPER: this is how a project gets it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import tomlkit
from tomlkit.exceptions import TOMLKitError
from tomlkit.items import Whitespace

from . import dapper as dp

GROUP = "accounts"
PYPROJECT = "pyproject.toml"
# The distribution's name now, and before it was renamed.
NAMES = ("dapper-model", "dapper-provenance")
COMMENT = (
    "DAPPER, for `sanitism accounts` (mint, lint, export): one release, so every",
    "machine mints the same ids. `uv sync` installs it; `uv sync --no-default-groups`",
    "leaves it out. Change the release with `sanitism accounts install --dapper <version>`.",
    "Its `locate` extra is left out on purpose: it brings a PDF library sanitism does not",
    "need. openpyxl, the part sanitism uses, is named on its own.",
)
# The last line of the comment as the first release of this command wrote it: the new lines go after it.
_OLD_COMMENT_END = 2
_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_GIT_VERSION_RE = re.compile(r"@\s*git\+[^@\s;#]+@([^\s;#]+)")
_EXTRAS_RE = re.compile(r"^\s*[A-Za-z0-9][A-Za-z0-9._-]*\s*\[([^\]]*)\]")
_TAIL = 12


class InstallError(Exception):
    """DAPPER could not be pinned as asked."""


# ── reading a pin ────────────────────────────────────────────────────────────

def _name(req: object) -> str | None:
    m = _NAME_RE.match(req) if isinstance(req, str) else None
    return re.sub(r"[-_.]+", "-", m.group(1)).lower() if m else None


def is_dapper(req: object) -> bool:
    return _name(req) in NAMES


def is_openpyxl(req: object) -> bool:
    return _name(req) == "openpyxl"


def extras_of(req: str) -> str:
    """`dapper-model[lint, locate] @ …` → `lint,locate`; '' when it names none."""
    m = _EXTRAS_RE.match(req)
    return ",".join(x.strip() for x in m.group(1).split(",") if x.strip()) if m else ""


def version_of(req: str) -> str | None:
    """The tag a git requirement names (`…/dapper@0.3.4` → `0.3.4`), else None."""
    m = _GIT_VERSION_RE.search(req)
    return m.group(1) if m else None


@dataclass
class Pin:
    where: str              # "[project].dependencies" or "[dependency-groups] accounts"
    requirement: str

    @property
    def version(self) -> str | None:
        return version_of(self.requirement)


def _load(root: Path) -> tuple[Path, str, tomlkit.TOMLDocument]:
    path = root / PYPROJECT
    if not path.is_file():
        raise InstallError(f"{root} has no {PYPROJECT}: DAPPER is pinned in the project's root {PYPROJECT}")
    with path.open(encoding="utf-8", newline="") as fh:      # line endings as they are
        text = fh.read()
    try:
        doc = tomlkit.parse(text)
    except TOMLKitError as e:
        raise InstallError(f"{PYPROJECT} is not valid TOML: {e}") from e
    return path, text, doc


def _table(value: object) -> bool:
    return isinstance(value, dict)


def find_pin(root: Path) -> Pin | None:
    """Where the root pyproject.toml names DAPPER, if it does (None also when it cannot be read)."""
    try:
        _, _, doc = _load(root)
    except InstallError:
        return None
    project = doc.get("project")
    for req in (project.get("dependencies") or []) if _table(project) else []:
        if is_dapper(req):
            return Pin("[project].dependencies", str(req))
    groups = doc.get("dependency-groups")
    if _table(groups):
        for name in [GROUP, *[g for g in groups if g != GROUP]]:
            for req in groups.get(name) or []:
                if is_dapper(req):
                    return Pin(f"[dependency-groups] {name}", str(req))
    return None


# ── writing one ──────────────────────────────────────────────────────────────

@dataclass
class Change:
    where: str
    before: str | None              # the release that was pinned there, if any
    after: str
    changed: bool
    notes: list[str] = field(default_factory=list)
    groups: str | None = None       # what was done to [tool.uv] default-groups
    extras_before: str | None = None    # the extras the old DAPPER entry named; None when there was none
    openpyxl_added: bool = False


def _set_dapper(items, req: str) -> tuple[str | None, str] | None:
    """Put `req` in place of the first DAPPER entry of a tomlkit array and drop any other.
    Returns (the release it named or None, its extras), or None when there was no DAPPER entry."""
    found = [i for i, item in enumerate(items) if is_dapper(item)]
    if not found:
        return None
    old = str(items[found[0]])
    if old != req:
        items[found[0]] = req
    for i in reversed(found[1:]):
        del items[i]
    return version_of(old), extras_of(old)


def _add_openpyxl(items) -> bool:
    """Add OPENPYXL unless the array names openpyxl already (the author's specifier is kept)."""
    if any(is_openpyxl(item) for item in items):
        return False
    one_line = "\n" not in items.as_string()
    items.append(dp.OPENPYXL)
    if one_line:
        items.multiline(True)
    return True


def _add_with_comment(table, key: str, value) -> None:
    """Add `key` at the end of an existing table, under COMMENT, before the table's trailing blank lines."""
    body = getattr(getattr(table, "value", None), "body", None)
    trailing = []
    if isinstance(body, list):
        while body and body[-1][0] is None and isinstance(body[-1][1], Whitespace):
            trailing.insert(0, body.pop()[1])
        if body:
            table.add(tomlkit.nl())
    for line in COMMENT:
        table.add(tomlkit.comment(line))
    table.add(key, value)
    for ws in trailing:
        table.add(ws)


def _array(req: str):
    arr = tomlkit.array()
    arr.append(req)
    arr.append(dp.OPENPYXL)
    arr.multiline(True)
    return arr


def _extend_comment(text: str) -> str:
    """Add the comment's newer lines under the comment an earlier release of this command wrote."""
    old_end = f"# {COMMENT[_OLD_COMMENT_END]}\n"
    newer = "".join(f"# {line}\n" for line in COMMENT[_OLD_COMMENT_END + 1:])
    if old_end in text and newer not in text:
        return text.replace(old_end, old_end + newer, 1)
    return text


def _default_groups(doc: tomlkit.TOMLDocument, groups) -> str | None:
    """Make `[tool.uv] default-groups` hold GROUP. Returns what was done, or None."""
    tool = doc.get("tool")
    if tool is None:
        tool = tomlkit.table(is_super_table=True)
        doc.add(tomlkit.nl())
        doc.add("tool", tool)
    elif not _table(tool):
        raise InstallError(f"{PYPROJECT}: `tool` is not a table")
    uv = tool.get("uv")
    if uv is None:
        uv = tomlkit.table()
        tool["uv"] = uv
        uv = tool["uv"]
    elif not _table(uv):
        raise InstallError(f"{PYPROJECT}: `tool.uv` is not a table")
    current = uv.get("default-groups")
    if current is None:
        # uv's implicit default is `dev`; an explicit list would drop it.
        value = ["dev", GROUP] if "dev" in groups else [GROUP]
        uv["default-groups"] = value
        return f"[tool.uv] default-groups = {json.dumps(value)}"
    if isinstance(current, str):
        return None if current == "all" else f"[tool.uv] default-groups is {current!r}: add {GROUP!r} yourself"
    if GROUP in current:
        return None
    current.append(GROUP)
    return f"[tool.uv] default-groups: added {GROUP!r}"


def _line_endings(new: str, old: str) -> str:
    """`new` (all \\n) with the line endings of `old`: tomlkit writes what it adds with \\n."""
    if "\r\n" not in old:
        return new
    return new.replace("\n", "\r\n")


def pin(root: Path, version: str) -> Change:
    """Pin DAPPER at `version` in the root pyproject.toml; write only when something changes."""
    try:
        req = dp.requirement(version)
    except ValueError as e:
        raise InstallError(str(e)) from e
    path, text, doc = _load(root)
    notes: list[str] = []
    groups_done = None
    added = False

    project = doc.get("project")
    deps = project.get("dependencies") if _table(project) else None
    old = _set_dapper(deps, req) if deps is not None else None
    if old is not None:
        where = "[project].dependencies"
        added = _add_openpyxl(deps)
        notes.append(f"DAPPER is named in [project].dependencies: pinned there; no `{GROUP}` group added")
    else:
        where = f"[dependency-groups] {GROUP}"
        groups = doc.get("dependency-groups")
        if groups is None:
            groups = tomlkit.table()
            for line in COMMENT:
                groups.add(tomlkit.comment(line))
            groups.add(GROUP, _array(req))
            doc.add("dependency-groups", groups)
            added = True
        elif not _table(groups):
            raise InstallError(f"{PYPROJECT}: `dependency-groups` is not a table")
        elif GROUP not in groups:
            _add_with_comment(groups, GROUP, _array(req))
            added = True
        else:
            entries = groups[GROUP]
            if not isinstance(entries, list):
                raise InstallError(f"{PYPROJECT}: [dependency-groups] {GROUP} is not a list")
            old = _set_dapper(entries, req)
            if old is None:
                entries.append(req)
            added = _add_openpyxl(entries)
        groups_done = _default_groups(doc, doc["dependency-groups"])
        others = [name for name, items in doc["dependency-groups"].items()
                  if name != GROUP and isinstance(items, list) and any(is_dapper(i) for i in items)]
        if others:
            notes.append(f"DAPPER is also named in [dependency-groups] {', '.join(others)}: left as it is")

    sources = (doc.get("tool") or {}).get("uv", {}).get("sources", {}) if _table(doc.get("tool")) else {}
    named = [n for n in sources if is_dapper(n)] if _table(sources) else []
    if named:
        notes.append(f"[tool.uv.sources] also names {', '.join(named)}; it decides where uv gets DAPPER")

    new = _line_endings(_extend_comment(tomlkit.dumps(doc).replace("\r\n", "\n")), text)
    changed = new != text
    if changed:
        with path.open("w", encoding="utf-8", newline="") as fh:
            fh.write(new)
    before, extras = old if old is not None else (None, None)
    return Change(where, before, version, changed, notes, groups_done, extras, added)


# ── installing it ────────────────────────────────────────────────────────────

def _uv() -> str | None:
    return shutil.which("uv")


def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)


def _tail(proc: subprocess.CompletedProcess) -> str:
    text = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()
    return "\n".join("    " + line for line in text.splitlines()[-_TAIL:])


# A release number (0.3.4, v0.4.0, 1.0.0rc1); anything else given to --dapper is a branch or a commit.
_RELEASE_RE = re.compile(r"v?\d+(?:\.\d+)+(?:[-.+]?[0-9A-Za-z]+)*")


def sync(root: Path, version: str) -> int:
    """`uv sync` in the root, then ask the project's environment which DAPPER it holds."""
    uv = _uv()
    if uv is None:
        print(f"  uv not found: install it (https://docs.astral.sh/uv/), then run `uv sync` in {root}")
        return 0
    proc = _run([uv, "sync"], root)
    if proc.returncode != 0:
        print(f"  error: `uv sync` failed:\n{_tail(proc)}", file=sys.stderr)
        out = (proc.stderr or "") + (proc.stdout or "")
        if "does not match given name" in out or "dapper-provenance" in out:
            print("  hint: the DAPPER tag was moved upstream (the distribution is now dapper-model), so\n"
                  "  uv's cache holds the old one. This fixes it:\n"
                  "    uv lock --refresh -P dapper-model\n"
                  "    uv sync", file=sys.stderr)
        return 1
    print("  uv sync: done")
    check = _run([uv, "run", "--no-sync", "python", "-c", f"import {dp.MODULE}; print({dp.MODULE}.__version__)"], root)
    lines = (check.stdout or "").strip().splitlines()
    if check.returncode != 0 or not lines:
        print(f"  error: `uv sync` ran, but the project's environment cannot import DAPPER:\n{_tail(check)}",
              file=sys.stderr)
        return 1
    got = lines[-1].strip()
    if not _RELEASE_RE.fullmatch(version):        # a branch or a commit: no release number to compare
        print(f"  DAPPER {got} installed (from {version})")
        return 0
    if got.lstrip("v") != version.lstrip("v"):
        print(f"  error: the project's environment holds DAPPER {got}, not {version}: "
              "is it pinned elsewhere too (see the notes above)?", file=sys.stderr)
        return 1
    print(f"  DAPPER {got} installed")
    return 0


def install(root: Path, version: str, *, do_sync: bool = True) -> int:
    change = pin(root, version)
    req = dp.requirement(version)
    if not change.changed:
        print(f"  {PYPROJECT}: DAPPER {version} is already pinned in {change.where}; nothing to change")
    elif change.extras_before is None:              # no DAPPER entry before
        print(f"  → {PYPROJECT}: DAPPER {version} in {change.where}")
        print(f"    {req}")
    else:
        release = f"{change.before} → {version}" if change.before and change.before != version else version
        extras = ""
        if change.extras_before != extras_of(req):
            extras = f" (extras {change.extras_before or 'none'} → {extras_of(req)})"
        print(f"  → {PYPROJECT}: DAPPER {release}{extras} in {change.where}")
    if change.openpyxl_added:
        print(f"    {dp.OPENPYXL}: what DAPPER reads spreadsheets with (its `locate` extra is not used)")
    if change.groups:
        print(f"    {change.groups}")
    for note in change.notes:
        print(f"    note: {note}")
    if do_sync:
        status = sync(root, version)
        if status:
            return status
    else:
        print("  uv sync: not run (--no-sync): run `uv sync` to install it")
    print("\n  next (the accounts commands run in the project's environment, where DAPPER is):")
    print("    uv run --with sanitism sanitism accounts lint")
    print("    uv run --with sanitism sanitism accounts export")
    return 0
