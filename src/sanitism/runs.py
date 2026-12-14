"""Run records: `pipelines/<pipeline>/runs/<run>.yaml`, written after a run.

See docs/accounts-and-evidence.md for the format. sanitism does not wrap the
runner: it reads what the runner printed, hashes the files and writes down
where their bytes are.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import yaml

from . import cwl

PIPELINES = "pipelines"
ROOTS_FILE = f"{PIPELINES}/roots.yaml"
WORKFLOW_FILE = "workflow.cwl"
CODE_PARTS = (WORKFLOW_FILE, "tools", "scripts")
# Never part of a commit, so never part of code_version.
JUNK_DIRS = {"__pycache__", ".git"}
JUNK_FILES = {".DS_Store"}
JUNK_SUFFIXES = (".pyc",)
RECORD_VERSION = 1
_RUN_NAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?$")
_CHUNK = 1 << 20


class RunError(Exception):
    """A run record could not be written as asked."""


# ── hashing ──────────────────────────────────────────────────────────────────

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def _git_blob(path: Path) -> bytes:
    """A git blob id: sha1 of `blob <size>\\0` and the bytes (a symlink's bytes are its target)."""
    h = hashlib.sha1()
    if path.is_symlink():
        data = os.readlink(path).encode()
        h.update(b"blob %d\0" % len(data) + data)
        return h.digest()
    h.update(b"blob %d\0" % path.stat().st_size)
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK), b""):
            h.update(chunk)
    return h.digest()


def _junk(path: Path) -> bool:
    if path.is_dir() and not path.is_symlink():
        return path.name in JUNK_DIRS
    return path.name in JUNK_FILES or path.name.endswith(JUNK_SUFFIXES)


def _git_tree(entries: list[tuple[str, bytes, bytes]]) -> bytes | None:
    """A git tree object's id from (mode, name, 20-byte id); None when empty (git keeps no empty tree)."""
    if not entries:
        return None
    entries = sorted(entries, key=lambda e: e[1] + (b"/" if e[0] == b"40000" else b""))
    body = b"".join(mode + b" " + name + b"\0" + sha for mode, name, sha in entries)
    return hashlib.sha1(b"tree %d\0" % len(body) + body).digest()


def _tree_of(folder: Path) -> bytes | None:
    entries = []
    for child in folder.iterdir():
        if _junk(child):
            continue
        entry = _entry(child)
        if entry:
            entries.append(entry)
    return _git_tree(entries)


def _entry(path: Path) -> tuple[bytes, bytes, bytes] | None:
    name = path.name.encode()
    if path.is_symlink():
        return b"120000", name, _git_blob(path)
    if path.is_dir():
        sha = _tree_of(path)
        return (b"40000", name, sha) if sha else None
    mode = b"100755" if path.stat().st_mode & 0o100 else b"100644"   # git keeps the owner's x bit
    return mode, name, _git_blob(path)


def code_version(pipeline: Path) -> str:
    """The git tree id of `workflow.cwl`, `tools/` and `scripts/` as they are on disk.

    Computed without git, so it is the same committed or not. `jobs/` and
    `runs/` are not part of it, nor are files git never commits here
    (`__pycache__/`, `*.pyc`, `.DS_Store`).
    """
    entries = []
    for part in CODE_PARTS:
        path = pipeline / part
        if path.exists() or path.is_symlink():
            entry = _entry(path)
            if entry:
                entries.append(entry)
    tree = _git_tree(entries)
    if tree is None:
        raise RunError(f"{pipeline} has none of {', '.join(CODE_PARTS)}")
    return tree.hex()


# ── locations ────────────────────────────────────────────────────────────────

class Places:
    """Says where a path's bytes are: `repo:`, `local:`, `<root>:`, or nowhere."""

    def __init__(self, root: Path, env: dict[str, str] | None = None):
        self.root = root.resolve()
        self.env = os.environ if env is None else env
        self._git: bool | None = None
        self._ignored: dict[str, bool] = {}
        self.roots = storage_roots(self.root)

    def in_git(self) -> bool:
        if self._git is None:
            try:
                proc = subprocess.run(
                    ["git", "rev-parse", "--is-inside-work-tree"],
                    cwd=self.root, capture_output=True, text=True, check=False,
                )
                self._git = proc.returncode == 0 and proc.stdout.strip() == "true"
            except OSError:
                self._git = False
        return self._git

    def ignored(self, rel: str) -> bool:
        if not self.in_git():
            return False
        if rel not in self._ignored:
            proc = subprocess.run(
                ["git", "check-ignore", "-q", "--", rel],
                cwd=self.root, capture_output=True, check=False,
            )
            self._ignored[rel] = proc.returncode == 0
        return self._ignored[rel]

    def in_repo(self, rel: str) -> str:
        """`repo:` or `local:` for a path relative to the root."""
        return f"{'local' if self.ignored(rel) else 'repo'}:{rel}"

    def mounts(self) -> dict[str, Path]:
        out = {}
        for name in self.roots:
            value = self.env.get(root_variable(name))
            if value:
                out[name] = Path(value).expanduser().resolve()
        return out

    def place(self, path: Path) -> str | None:
        path = path.resolve()
        if path.is_relative_to(self.root):
            return self.in_repo(path.relative_to(self.root).as_posix())
        for name, mount in self.mounts().items():
            if path.is_relative_to(mount):
                return f"{name}:{path.relative_to(mount).as_posix()}"
        return None

    def path_of(self, location: str) -> Path | None:
        """Where a location's bytes are on this machine, if it can say."""
        scheme, _, rel = location.partition(":")
        if not rel:
            return None
        if scheme in ("repo", "local"):
            return self.root / rel
        mount = self.mounts().get(scheme)
        return mount / rel if mount else None


def root_variable(name: str) -> str:
    return "SANITISM_ROOT_" + name.upper().replace("-", "_")


def storage_roots(root: Path) -> dict[str, dict]:
    path = root / ROOTS_FILE
    if not path.is_file():
        return {}
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise RunError(f"{ROOTS_FILE} is not valid YAML: {e}") from e
    roots = raw.get("roots") if isinstance(raw, dict) else None
    if not isinstance(roots, dict):
        raise RunError(f"{ROOTS_FILE}: expected a `roots:` mapping")
    for name in roots:
        if name in ("repo", "local"):
            raise RunError(f"{ROOTS_FILE}: `{name}` is a location scheme, not a root name")
    return {str(k): v or {} for k, v in roots.items()}


# ── reading run records ──────────────────────────────────────────────────────

@dataclass
class Record:
    path: str                       # relative to the root
    data: dict

    @property
    def run(self) -> str:
        return str(self.data.get("run", ""))

    def entries(self, side: str) -> list[dict]:
        items = self.data.get(side) or []
        return [e for e in items if isinstance(e, dict)]

    def shas(self, side: str) -> set[str]:
        return {e["sha256"] for e in self.entries(side) if e.get("sha256")}


def record_paths(root: Path) -> list[Path]:
    base = root / PIPELINES
    if not base.is_dir():
        return []
    return sorted(base.glob("*/runs/*.yaml"))


def read_records(root: Path, *, skip: Path | None = None) -> list[Record]:
    """Every run record under `pipelines/`, sorted by path. Unreadable files are skipped."""
    out = []
    for path in record_paths(root):
        if skip is not None and path.resolve() == skip.resolve():
            continue
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError):
            continue
        if isinstance(data, dict):
            out.append(Record(path.relative_to(root).as_posix(), data))
    return out


# ── writing one ──────────────────────────────────────────────────────────────

@dataclass
class RunArgs:
    pipeline: str
    job: Path
    outputs: Path
    name: str | None = None
    publish: list[str] = field(default_factory=list)
    repeat: list[Path] = field(default_factory=list)
    runner: str = "toil-cwl-runner"
    runner_version: str | None = None
    batch_system: str | None = None
    force: bool = False


def _rel(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root).as_posix()


def _path_of_file_value(value: dict, base: Path) -> Path:
    raw = value.get("path") or value.get("location")
    if not raw:
        raise RunError(f"a File value has neither `path` nor `location`: {value}")
    raw = str(raw)
    if "://" in raw:
        parsed = urlparse(raw)
        if parsed.scheme != "file":
            raise RunError(f"{raw}: only local files (file://) can be recorded")
        raw = unquote(parsed.path)
    path = Path(raw)
    return path if path.is_absolute() else base / path


def _printed_outputs(path: Path) -> dict[str, list[Path]]:
    """What the runner printed: port → file paths (an optional output that is null has none)."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise RunError(f"{path}: cannot read the runner's printed outputs ({e})") from e
    if not isinstance(raw, dict):
        raise RunError(f"{path}: expected one entry per workflow output")
    out: dict[str, list[Path]] = {}
    for port, value in raw.items():
        if value is None:
            continue
        if not cwl.is_file_value(value):
            raise RunError(f"{path}: output {port!r} is not a File (only files are recorded)")
        files = cwl.file_values(value)
        for v in files:
            if v.get("class") != "File":
                raise RunError(f"{path}: output {port!r} is a Directory (not supported yet)")
        out[port] = [_path_of_file_value(v, path.parent) for v in files]
    return out


def runner_version(runner: str) -> str:
    exe = shutil.which(runner)
    if exe is None:
        raise RunError(f"{runner} is not on PATH, so its version is unknown: give --runner-version")
    try:
        proc = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RunError(f"`{runner} --version` failed ({e}): give --runner-version") from e
    m = re.search(r"\d+(?:\.\d+)+\S*", proc.stdout + " " + proc.stderr)
    if not m:
        raise RunError(f"`{runner} --version` printed no version: give --runner-version")
    return m.group(0)


def free_name(runs: Path, today: _dt.date | None = None) -> str:
    day = (today or _dt.date.today()).isoformat()
    for letter in "abcdefghijklmnopqrstuvwxyz":
        if not (runs / f"{day}-{letter}.yaml").exists():
            return f"{day}-{letter}"
    raise RunError(f"{runs} already has 26 runs dated {day}: give --name")


def pipeline_dir(root: Path, pipeline: str) -> tuple[str, Path]:
    name = Path(pipeline).name if pipeline.startswith(f"{PIPELINES}/") else pipeline
    path = root / PIPELINES / name
    if "/" in name or not path.is_dir():
        raise RunError(f"no pipeline {pipeline!r}: expected a folder {PIPELINES}/<name>/ under {root}")
    if not (path / WORKFLOW_FILE).is_file():
        raise RunError(f"{PIPELINES}/{name}/ has no {WORKFLOW_FILE}")
    return name, path


def _resolve_job(root: Path, job: Path) -> Path:
    if job.is_absolute():
        return job
    if job.is_file():               # relative to where the command runs
        return job.resolve()
    return root / job               # relative to the project root


def build_record(root: Path, a: RunArgs, *, today: _dt.date | None = None) -> tuple[Path, dict, list[tuple[Path, Path]]]:
    """Work out the record without writing: (record path, record, copies to make for --publish)."""
    root = root.resolve()
    places = Places(root)
    name, pdir = pipeline_dir(root, a.pipeline)
    runs = pdir / "runs"

    run_name = a.name or free_name(runs, today)
    if not _RUN_NAME_RE.match(run_name):
        raise RunError(f"{run_name!r} is not a usable run name (letters, digits, - . _)")
    target = runs / f"{run_name}.yaml"
    if target.exists() and not a.force:
        raise RunError(f"{target.relative_to(root)} exists; --force replaces it")

    job = _resolve_job(root, a.job)
    if not job.is_file():
        raise RunError(f"no job file {a.job}")
    if not job.resolve().is_relative_to(root):
        raise RunError(f"the job file {job} is not in the project")
    try:
        job_values = yaml.safe_load(job.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise RunError(f"{job}: not valid YAML: {e}") from e
    if not isinstance(job_values, dict):
        raise RunError(f"{job}: a job file is a mapping of workflow inputs")

    others = read_records(root, skip=target)
    produced: dict[str, str] = {}
    for record in sorted(others, key=lambda r: r.run):
        for sha in sorted(record.shas("outputs")):
            produced.setdefault(sha, record.run)

    def describe(port: str, path: Path) -> dict:
        if not path.is_file():
            raise RunError(f"{port}: no file at {path}")
        return {
            "port": port,
            "filename": path.name,
            "sha256": sha256_file(path),
            "size": path.stat().st_size,
        }

    parameters: dict[str, Any] = {}
    inputs: list[dict] = []
    for port, value in job_values.items():
        if not cwl.is_file_value(value):
            parameters[port] = value
            continue
        for v in cwl.file_values(value):
            if v.get("class") != "File":
                raise RunError(f"input {port!r} is a Directory (not supported yet)")
            path = _path_of_file_value(v, job.parent)
            entry = describe(port, path)
            where = places.place(path)
            if where is None:
                raise RunError(
                    f"input {port!r} ({path}) is outside the project and every storage root "
                    f"in {ROOTS_FILE}; move it, or declare its root and set {root_variable('<name>')}"
                )
            entry["locations"] = [where]
            entry["generated_by"] = produced.get(entry["sha256"], "unknown")
            inputs.append(entry)

    printed = _printed_outputs(a.outputs)
    if not printed:
        raise RunError(f"{a.outputs}: the run printed no outputs")
    publish: dict[str, str] = {}
    for item in a.publish:
        port, sep, dest = item.partition("=")
        if not sep or not port or not dest:
            raise RunError(f"--publish takes PORT=PATH, not {item!r}")
        if port not in printed:
            raise RunError(f"--publish {port}: the run has no output {port!r} "
                           f"(it has {', '.join(sorted(printed))})")
        if len(printed[port]) != 1:
            raise RunError(f"--publish {port}: the output is a list of files; publish one at a time is not supported")
        publish[port] = dest

    copies: list[tuple[Path, Path]] = []
    outputs: list[dict] = []
    for port, paths in printed.items():
        for path in paths:
            entry = describe(port, path)
            locations = []
            where = places.place(path)
            if where:
                locations.append(where)
            if port in publish:
                dest = Path(publish[port])
                dest = dest if dest.is_absolute() else root / dest
                dest_abs = Path(os.path.abspath(dest))
                if not dest_abs.is_relative_to(root) and not dest.resolve().is_relative_to(root):
                    raise RunError(f"--publish {port}: {publish[port]} is not in the project")
                rel = os.path.relpath(dest_abs, root).replace(os.sep, "/")
                loc = places.in_repo(rel)
                if loc not in locations:
                    locations.append(loc)
                if not dest_abs.exists():
                    copies.append((path, dest_abs))
                elif not dest_abs.is_file():
                    raise RunError(f"--publish {port}: {rel} exists and is not a file")
                elif sha256_file(dest_abs) != entry["sha256"]:
                    if not a.force:
                        raise RunError(
                            f"--publish {port}: {rel} exists with other bytes; "
                            "--force replaces it")
                    copies.append((path, dest_abs))
            if not locations:
                raise RunError(
                    f"output {port!r} ({path}) is outside the project and every storage root; "
                    f"give --publish {port}=PATH to copy it into the repository"
                )
            entry["locations"] = locations
            outputs.append(entry)

    inputs.sort(key=lambda e: e["port"])
    outputs.sort(key=lambda e: e["port"])

    reproduced = None
    if a.repeat:
        mine = {e["port"]: sorted(x["sha256"] for x in outputs if x["port"] == e["port"]) for e in outputs}
        identical = True
        for other in a.repeat:
            got = {p: sorted(sha256_file(f) for f in fs) for p, fs in _printed_outputs(other).items()}
            identical = identical and got == mine
        reproduced = {"runs": 1 + len(a.repeat), "identical": identical}

    runner = {"name": a.runner, "version": a.runner_version or runner_version(a.runner)}
    if a.batch_system:
        runner["batch_system"] = a.batch_system

    workflow = pdir / WORKFLOW_FILE
    record: dict[str, Any] = {
        "run_record": RECORD_VERSION,
        "run": f"{name}/{run_name}",
        "pipeline": f"{PIPELINES}/{name}",
        "workflow": {"path": _rel(workflow, root), "sha256": sha256_file(workflow)},
        "code_version": code_version(pdir),
        "job": {"path": _rel(job, root), "sha256": sha256_file(job)},
    }
    if parameters:
        record["parameters"] = parameters
    record["runner"] = runner
    images = cwl.containers(workflow)
    if images:
        record["containers"] = images
    if inputs:
        record["inputs"] = inputs
    record["outputs"] = outputs
    if reproduced:
        record["reproduced"] = reproduced
    return target, record, copies


HEADER = (
    "# Run record, written by `sanitism runs record`: regenerate it rather than edit it.\n"
    "# The format is in docs/accounts-and-evidence.md of the sanitism repository.\n"
)


def dump_record(record: dict) -> str:
    return HEADER + yaml.safe_dump(record, sort_keys=False, allow_unicode=True, default_flow_style=False)


def write_record(root: Path, a: RunArgs, *, today: _dt.date | None = None) -> tuple[Path, dict]:
    target, record, copies = build_record(root, a, today=today)
    for source, dest in copies:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(dump_record(record), encoding="utf-8")
    return target, record
