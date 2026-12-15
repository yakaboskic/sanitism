"""Accounts: mint their ids, lint them, export the evidence file.

An account file (`accounts/<area>/<account>.yaml`) is a DAPPER document whose
records carry draft ids, `urn:draft:<local>`. Each record has one handle:
`<area>/<account>#<local>`, except the account record, whose handle is the
path alone. See docs/accounts-and-evidence.md for the formats.

DAPPER is reached only through `sanitism.dapper`.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from . import cwl
from . import dapper as dp
from . import runs as rr

ACCOUNTS = "accounts"
COLLECTIONS = "collections"
DRAFT = "urn:draft:"
EVIDENCE_VERSION = 1
DEFAULT_EVIDENCE = "shared/evidence.json"
DEFAULT_MINTED = ".sanitism/accounts"
EDAM_CWL = "EDAM:format_3857"


class AccountError(Exception):
    """The accounts could not be read, or the evidence file could not be made."""


# ── reading accounts ─────────────────────────────────────────────────────────

@dataclass
class Account:
    rel: str                                        # growth/heights
    path: Path
    doc: dict = field(default_factory=dict)
    records: dict[str, tuple[str, dict]] = field(default_factory=dict)   # draft id → (class, record)
    order: list[str] = field(default_factory=list)  # draft ids in file order
    account_id: str | None = None
    problems: list[str] = field(default_factory=list)
    minted: dict | None = None
    ids: dict[str, str] = field(default_factory=dict)  # draft id → minted id

    @property
    def file(self) -> str:
        return f"{ACCOUNTS}/{self.rel}.yaml"

    def handle(self, draft: str) -> str:
        """A record's one handle: the path alone for the account, `path#local` for the rest."""
        return self.rel if draft == self.account_id else f"{self.rel}#{draft[len(DRAFT):]}"

    def ref(self, value: Any) -> str | None:
        """The handle of a reference to a record of this account; None for anything else."""
        return self.handle(value) if isinstance(value, str) and value in self.records else None

    def refs(self, value: Any) -> list[str]:
        items = value if isinstance(value, list) else [value] if value is not None else []
        return [h for h in (self.ref(v) for v in items) if h]

    def of_class(self, cls: str) -> list[tuple[str, dict]]:
        return [(i, self.records[i][1]) for i in self.order if self.records[i][0] == cls]

    def cls(self, draft: Any) -> str | None:
        entry = self.records.get(draft) if isinstance(draft, str) else None
        return entry[0] if entry else None

    def get(self, draft: Any) -> dict:
        entry = self.records.get(draft) if isinstance(draft, str) else None
        return entry[1] if entry else {}

    def edges(self, group: str) -> list[dict]:
        return [e for e in (self.doc.get(group) or []) if isinstance(e, dict)]

    def generated(self) -> list[tuple[str, str, str | None]]:
        """(file, activity, port) of every `was_generated_by` edge from a file to an activity."""
        return [
            (e["subject"], e["object"], e.get("port"))
            for e in self.edges("was_generated_by_edges")
            if self.cls(e.get("subject")) == "File" and self.cls(e.get("object")) == "Activity"
        ]

    def used(self) -> list[tuple[str, str, str | None]]:
        """(activity, file, port) of every `used` edge from an activity to a file."""
        return [
            (e["subject"], e["object"], e.get("port"))
            for e in self.edges("used_edges")
            if self.cls(e.get("subject")) == "Activity" and self.cls(e.get("object")) == "File"
        ]


def account_files(root: Path) -> list[Path]:
    base = root / ACCOUNTS
    if not base.is_dir():
        return []
    return sorted(
        p for p in base.rglob("*.yaml")
        if p.is_file() and p.relative_to(base).parts[0] != COLLECTIONS
    )


def load_account(root: Path, path: Path, groups: dict[str, str]) -> Account:
    rel = path.relative_to(root / ACCOUNTS).with_suffix("").as_posix()
    acc = Account(rel, path)
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        acc.problems.append(f"cannot read it: {e}")
        return acc
    if not isinstance(doc, dict):
        acc.problems.append("is not a DAPPER document (expected a mapping of record lists)")
        return acc
    acc.doc = doc
    for key, value in doc.items():
        if key not in groups or not isinstance(value, list):
            continue
        for index, record in enumerate(value):
            if not isinstance(record, dict):
                continue
            rid = record.get("id")
            if not isinstance(rid, str) or not rid.startswith(DRAFT) or len(rid) == len(DRAFT):
                acc.problems.append(
                    f"{key}[{index}] has id {rid!r}: records in an account carry draft ids, "
                    f"`{DRAFT}<local>` (minted ids are never written into the account file)")
                continue
            if rid in acc.records:
                acc.problems.append(f"{rid} is the id of two records")
                continue
            acc.records[rid] = (groups[key], record)
            acc.order.append(rid)
    found = [i for i in acc.order if acc.records[i][0] == "ScientificAccount"]
    if len(found) != 1:
        acc.problems.append(f"holds {len(found)} scientific accounts; a file holds exactly one")
    else:
        acc.account_id = found[0]
    return acc


def load_accounts(root: Path) -> list[Account]:
    groups = dp.doc_groups()
    return [load_account(root, p, groups) for p in account_files(root)]


def mint_all(accounts: list[Account]) -> None:
    for acc in accounts:
        if not acc.problems and acc.minted is None:
            try:
                acc.minted, acc.ids = dp.mint(acc.doc)
            except ValueError as e:              # DAPPER refuses, e.g. records that refer to each other in a cycle
                raise AccountError(f"{acc.file}: DAPPER cannot mint ids: {e}") from e


def handles(accounts: list[Account]) -> dict[str, str]:
    out: dict[str, str] = {}
    for acc in accounts:
        for draft in acc.order:
            minted = acc.ids.get(draft)
            if minted is None:
                continue
            out[acc.handle(draft)] = minted
    return out


def _stop_on_problems(accounts: list[Account]) -> None:
    lines = [f"{acc.file} {p}" for acc in accounts for p in acc.problems]
    if lines:
        raise AccountError("\n  ".join(lines))


# ── what accounts and run records say together ───────────────────────────────

class Context:
    """The project: its root, its run records, where files are, and hashes made once."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.places = rr.Places(self.root)
        self.records = rr.read_records(self.root)
        self._hashes: dict[Path, str] = {}

    def sha256(self, path: Path) -> str:
        path = path.resolve()
        if path not in self._hashes:
            self._hashes[path] = rr.sha256_file(path)
        return self._hashes[path]

    def locations(self, record: dict) -> list[str]:
        """A file record's locations: from the run records that list its SHA-256, else the account's."""
        sha = record.get("sha256")
        out: list[str] = []
        if sha:
            for run in self.records:
                for side in ("inputs", "outputs"):
                    for entry in run.entries(side):
                        if entry.get("sha256") == sha:
                            for loc in entry.get("locations") or []:
                                if isinstance(loc, str) and loc not in out and not self._escapes(loc):
                                    out.append(loc)
        if out:
            return out
        loc = record.get("location")
        if not isinstance(loc, str) or not loc.strip():
            return []
        if "://" in loc:
            return [loc]
        path = Path(loc)
        if path.is_absolute():
            placed = self.places.place(path)
            return [placed] if placed else []
        placed = self.places.in_project(self.root / path)       # where the bytes really are
        return [placed] if placed else []

    def _escapes(self, location: str) -> bool:
        """A `repo:` or `local:` location (from a run record) whose real place is outside the project."""
        return location.startswith(("repo:", "local:")) and self.places.path_of(location) is None

    def escaping(self, record: dict) -> list[str]:
        """The run-record locations of a file record that point outside the project."""
        sha = record.get("sha256")
        found = [loc for run in self.records for side in ("inputs", "outputs") for entry in run.entries(side)
                 if sha and entry.get("sha256") == sha for loc in entry.get("locations") or []
                 if isinstance(loc, str) and self._escapes(loc)]
        return list(dict.fromkeys(found))

    def outside(self, record: dict) -> str | None:
        """A relative account `location:` whose real place is outside the project, if it is one."""
        loc = record.get("location")
        if not isinstance(loc, str) or not loc.strip() or "://" in loc or Path(loc).is_absolute():
            return None
        return loc if self.places.inside(self.root / loc) is None else None

    def candidates(self, shas: set[str], code_version: str | None = None) -> list[rr.Record]:
        """The run records that best match outputs with these SHA-256 values, best first; more than
        one only when nothing tells them apart.

        Outputs listing exactly these values beat outputs listing more; then the record with the
        activity's own code_version, when it states one; then the newest run name.
        """
        if not shas:
            return []
        found = [r for r in self.records if shas <= r.shas("outputs")]
        found = [r for r in found if r.shas("outputs") == shas] or found
        if code_version:
            found = [r for r in found if r.data.get("code_version") == code_version] or found
        if not found:
            return []
        newest = max(r.run.rpartition("/")[2] for r in found)
        return sorted((r for r in found if r.run.rpartition("/")[2] == newest), key=lambda r: r.path)

    def match(self, shas: set[str], code_version: str | None = None) -> rr.Record | None:
        """The run record whose outputs have these SHA-256 values (see `candidates`)."""
        best = self.candidates(shas, code_version)
        return best[0] if best else None

    def port_of(self, record: rr.Record | None, side: str, sha: str | None) -> str | None:
        if record is None or not sha:
            return None
        for entry in record.entries(side):
            if entry.get("sha256") == sha and entry.get("port"):
                return str(entry["port"])
        return None


def _written(acc: Account) -> dict[str, set[str]]:
    shas: dict[str, set[str]] = {}
    for file_id, activity, _ in acc.generated():
        sha = acc.get(file_id).get("sha256")
        if sha:
            shas.setdefault(activity, set()).add(sha)
    return shas


def _code_version(acc: Account, activity: str) -> str | None:
    value = acc.get(activity).get("code_version")
    return value if isinstance(value, str) and value else None


def run_records_of(acc: Account, ctx: Context) -> dict[str, rr.Record | None]:
    """Each activity that wrote files → the run record it matches."""
    return {activity: ctx.match(s, _code_version(acc, activity)) for activity, s in _written(acc).items()}


def ambiguous_runs(acc: Account, ctx: Context) -> dict[str, list[rr.Record]]:
    """Activities that more than one run record matches equally well."""
    out = {}
    for activity, s in _written(acc).items():
        best = ctx.candidates(s, _code_version(acc, activity))
        if len(best) > 1:
            out[activity] = best
    return out


def score_names(accounts: list[Account]) -> dict[str, list[str]]:
    """Score name → the claim handles that use it, in order."""
    out: dict[str, list[str]] = {}
    for acc in accounts:
        for cid, claim in acc.of_class("Claim"):
            for sid in claim.get("has_score") or []:
                name = acc.get(sid).get("name")
                if isinstance(name, str):
                    claims = out.setdefault(name, [])
                    if acc.handle(cid) not in claims:
                        claims.append(acc.handle(cid))
    return out


# ── mint ─────────────────────────────────────────────────────────────────────

def mint(root: Path, out: Path) -> list[tuple[Path, int]]:
    accounts = load_accounts(root)
    _stop_on_problems(accounts)
    mint_all(accounts)
    written = []
    version = dp.version()
    for acc in accounts:
        problems = dp.verify(acc.minted)
        if problems:
            raise AccountError(f"{acc.file}: DAPPER's identity check fails on the minted copy:\n  "
                               + "\n  ".join(problems))
        path = out / f"{acc.rel}.dapper.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        text = (f"# Minted from {acc.file} by `sanitism accounts mint` (DAPPER {version}).\n"
                "# A build product: edit the account file, not this.\n"
                + yaml.safe_dump(acc.minted, sort_keys=False, allow_unicode=True))
        path.write_text(text, encoding="utf-8")
        written.append((path, len(acc.ids)))
    out.mkdir(parents=True, exist_ok=True)
    (out / "handles.json").write_text(
        json.dumps(handles(accounts), indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    return written


MINTED_HEADER = "# Minted from "
MINTED_BY = "by `sanitism accounts mint`"


def stale_minted(out: Path, written: list[Path]) -> list[Path]:
    """Copies this command minted earlier whose account is gone or renamed (only files that carry
    its header: `--out` can be any folder)."""
    keep = {p.resolve() for p in written}
    stale = []
    for path in sorted(out.rglob("*.dapper.yaml")) if out.is_dir() else []:
        if path.resolve() in keep or path.is_symlink() or not path.is_file():
            continue
        try:
            with path.open(encoding="utf-8") as fh:
                first = fh.readline()
        except (OSError, UnicodeDecodeError):
            continue
        if first.startswith(MINTED_HEADER) and MINTED_BY in first:
            stale.append(path)
    return stale


def remove_stale(out: Path, written: list[Path]) -> list[Path]:
    """Remove the stale minted copies, and the folders under `out` that this leaves empty."""
    stale = stale_minted(out, written)
    out = out.resolve()
    for path in stale:
        path.unlink()
        folder = path.parent.resolve()
        while folder != out and folder.is_relative_to(out) and not any(folder.iterdir()):
            folder.rmdir()
            folder = folder.parent
    return stale


# ── lint ─────────────────────────────────────────────────────────────────────

@dataclass
class Finding:
    severity: str          # error, warning, note
    message: str


def _readable(text: str, inverse: dict[str, str]) -> str:
    if not inverse:
        return text
    pattern = re.compile("|".join(re.escape(k) for k in sorted(inverse, key=len, reverse=True)))
    return pattern.sub(lambda m: inverse[m.group(0)], text)


def _numbers(text: Any) -> list[Decimal]:
    """The number a located text spells: `12,453`, `6.2e-4`; `41%` is 41 and also 0.41."""
    raw = str(text).strip().replace(",", "").replace("\u2212", "-")
    percent = raw.endswith("%")
    try:
        number = Decimal(raw.rstrip("% "))
    except InvalidOperation:
        return []
    if not number.is_finite():
        return []
    return [number, number / 100] if percent else [number]


def stale_scores(acc: Account) -> list[Finding]:
    """Scores whose value is not the number at the place they name.

    A score may state fewer decimals than the file has. With several places, the
    value can be worked out from them, so that is a warning.
    """
    findings = []
    for sid, score in acc.of_class("ClaimScore"):
        value = score.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        texts = [acc.get(lid).get("value_text") for lid in score.get("value_locators") or []]
        read = [n for text in texts for n in _numbers(text)]
        if not read:
            continue
        stated = Decimal(str(value))
        slack = Decimal(1).scaleb(int(stated.as_tuple().exponent)) / 2
        if all(abs(n - stated) > slack for n in read):
            where = " and ".join(repr(t) for t in texts)
            findings.append(Finding(
                "error" if len(texts) == 1 else "warning",
                f"{acc.handle(sid)}: the score says {value}, its place in the file says {where}"))
    return findings


def lint_account(acc: Account, ctx: Context) -> tuple[list[Finding], dict[str, int]]:
    findings: list[Finding] = []
    counts = {"locators": 0, "files": 0, "repo": 0}
    if acc.problems:
        return [Finding("error", p) for p in acc.problems], counts

    inverse = {minted: acc.handle(draft) for draft, minted in acc.ids.items()}
    # DAPPER: the scientific-account profile, and its identity check.
    for severity, where, message in dp.lint(acc.minted):
        findings.append(Finding(severity, _readable(f"[DAPPER] {where}: {message}", inverse)))
    for problem in dp.verify(acc.minted):
        findings.append(Finding("error", _readable(f"[identity] {problem}", inverse)))

    # Every value locator, against the file's bytes when they are here.
    for lid, loc in acc.of_class("ValueLocator"):
        h = acc.handle(lid)
        if loc.get("byte_start") is None and loc.get("cell") is None:
            findings.append(Finding("note", f"{h}: it gives no byte span or cell"))
            continue
        frec = acc.get(loc.get("file")) if acc.cls(loc.get("file")) == "File" else None
        if frec is None:
            findings.append(Finding("error", f"{h}: its file {loc.get('file')!r} is not a file record of this account"))
            continue
        path = None
        for location in ctx.locations(frec):
            candidate = ctx.places.path_of(location)
            if candidate is None or not candidate.is_file():
                continue
            if frec.get("sha256") and ctx.sha256(candidate) != frec["sha256"]:
                continue
            path = candidate
            break
        if path is None:
            findings.append(Finding(
                "note", f"{h}: the bytes of {acc.handle(loc['file'])} are not here"))
            continue
        problem = dp.check_locator(loc, path)
        counts["locators"] += 1
        if problem:
            findings.append(Finding(
                "error", f"{h}: {problem}, not {loc.get('value_text')!r} "
                         f"({path.relative_to(ctx.root) if path.is_relative_to(ctx.root) else path})"))

    findings += stale_scores(acc)

    # Every file a run (an activity that names a pipeline) wrote or read is in a
    # run record with that SHA-256.
    runs = {i for i, r in acc.of_class("Activity") if r.get("pipeline")}
    wrote = {sha for r in ctx.records for sha in r.shas("outputs")}
    read = {sha for r in ctx.records for sha in r.shas("inputs")}
    for side, edges, known in (
        ("wrote", [(f, a) for f, a, _ in acc.generated() if a in runs], wrote),
        ("read", [(f, a) for a, f, _ in acc.used() if a in runs], read),
    ):
        for file_id, activity in edges:
            sha = acc.get(file_id).get("sha256")
            counts["files"] += 1
            if not sha:
                findings.append(Finding(
                    "error", f"{acc.handle(file_id)}: has no sha256, so no run record can name it"))
            elif sha not in known:
                findings.append(Finding(
                    "error", f"{acc.handle(file_id)}: {acc.handle(activity)} {side} it, but no run record "
                             f"under {rr.PIPELINES}/*/runs/ lists sha256 {sha[:12]}… among its "
                             f"{'outputs' if side == 'wrote' else 'inputs'}"))

    for activity, best in ambiguous_runs(acc, ctx).items():
        findings.append(Finding(
            "warning", f"{acc.handle(activity)}: run records {' and '.join(r.path for r in best)} list the "
                       f"same outputs; export uses {best[0].path}. State the run's code_version, or "
                       "remove the record that is not this run"))

    # Every repo: location exists and has the recorded SHA-256.
    for fid, frec in acc.of_class("File"):
        loc = ctx.outside(frec)
        if loc is not None:
            findings.append(Finding(
                "error", f"{acc.handle(fid)}: location {loc} is outside the project, so it is no repo: location"))
        for location in ctx.escaping(frec):
            findings.append(Finding("error", f"{acc.handle(fid)}: a run record gives {location}, "
                                             "which points outside the project"))
        for location in ctx.locations(frec):
            if not location.startswith("repo:"):
                continue
            path = ctx.places.path_of(location)
            counts["repo"] += 1
            if not path.is_file():
                findings.append(Finding("error", f"{acc.handle(fid)}: {location} does not exist"))
            elif frec.get("sha256") and ctx.sha256(path) != frec["sha256"]:
                findings.append(Finding(
                    "error", f"{acc.handle(fid)}: {location} has sha256 {ctx.sha256(path)[:12]}…, "
                             f"the record says {str(frec['sha256'])[:12]}…"))
    return findings, counts


def lint(root: Path) -> tuple[list[tuple[Account, list[Finding], dict[str, int]]], list[Finding]]:
    accounts = load_accounts(root)
    mint_all(accounts)
    ctx = Context(root)
    results = [(acc, *lint_account(acc, ctx)) for acc in accounts]
    overall = [
        Finding("error", f"score name {name!r} is used by {len(claims)} claims: {', '.join(claims)}")
        for name, claims in score_names(accounts).items() if len(claims) > 1
    ]
    return results, overall


# ── export ───────────────────────────────────────────────────────────────────

def _put(obj: dict, key: str, value: Any) -> None:
    """Set a field that has a value; leave out None, '' and empty lists."""
    if value is None or value == "" or value == [] or value == {}:
        return
    obj[key] = value


def _kebab(cls: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", cls).lower()


def _kind(cls: str, record: dict) -> str:
    if cls == "ScientificAccount":
        return "account"
    if cls == "Activity" and record.get("pipeline"):
        return "run"
    return _kebab(cls)


def _record_fields(record: rr.Record | None) -> dict:
    if record is None:
        return {}
    data = record.data
    out: dict[str, Any] = {"record": record.path}
    _put(out, "run", data.get("run"))
    _put(out, "workflow", (data.get("workflow") or {}).get("path") if isinstance(data.get("workflow"), dict) else None)
    for key in ("runner", "containers", "parameters", "reproduced"):
        _put(out, key, data.get(key))
    return out


def _graph(acc: Account, ctx: Context, definition: Any) -> dict | None:
    frec = acc.get(definition) if acc.cls(definition) == "File" else None
    if not frec:
        return None
    for location in ctx.locations(frec):
        if not location.startswith("repo:"):
            continue
        path = ctx.root / location[len("repo:"):]
        if not path.is_file():
            continue
        if frec.get("sha256") and ctx.sha256(path) != frec["sha256"]:
            continue
        try:
            return cwl.graph(cwl.load(path))
        except yaml.YAMLError:
            return None
    return None


def account_objects(acc: Account, ctx: Context) -> dict[str, dict]:
    matched = run_records_of(acc, ctx)
    runs = {i for i, r in acc.of_class("Activity") if r.get("pipeline")}
    generated, used = acc.generated(), acc.used()
    objects: dict[str, dict] = {}

    for draft in acc.order:
        cls, rec = acc.records[draft]
        kind = _kind(cls, rec)
        obj: dict[str, Any] = {"kind": kind, "id": acc.ids[draft]}

        if kind == "account":
            for key in ("name", "context", "assumptions", "account_kind"):
                _put(obj, key, rec.get(key))
            _put(obj, "claims", acc.refs(rec.get("component_claims")))

        elif kind == "claim":
            holder = next((a for a, r in acc.of_class("ScientificAccount")
                           if draft in (r.get("component_claims") or [])), acc.account_id)
            _put(obj, "account", acc.ref(holder))
            prop = acc.get(rec.get("proposition"))
            _put(obj, "statement", rec.get("statement") or prop.get("statement"))
            _put(obj, "proposition", prop.get("statement"))
            _put(obj, "scope", prop.get("scope"))
            scores = []
            for sid in rec.get("has_score") or []:
                score = acc.get(sid)
                if not score:
                    continue
                entry: dict[str, Any] = {}
                for key in ("name", "value", "unit", "score_kind", "interpretation"):
                    _put(entry, key, score.get(key))
                located = []
                for lid in score.get("value_locators") or []:
                    loc = acc.get(lid)
                    if not loc:
                        continue
                    where: dict[str, Any] = {}
                    _put(where, "file", acc.ref(loc.get("file")))
                    _put(where, "selector", loc.get("selector"))
                    _put(where, "text", loc.get("value_text"))
                    _put(where, "byte_start", loc.get("byte_start"))
                    _put(where, "byte_length", loc.get("byte_length"))
                    located.append(where)
                _put(entry, "located", located)
                scores.append(entry)
            _put(obj, "scores", scores)
            _put(obj, "derived_from", acc.refs(rec.get("was_derived_from")))

        elif kind == "file":
            _put(obj, "name", rec.get("filename"))
            _put(obj, "sha256", rec.get("sha256"))
            _put(obj, "size", rec.get("size_in_bytes"))
            _put(obj, "description", rec.get("description"))
            locations = ctx.locations(rec)
            _put(obj, "locations", locations)
            obj["committed"] = any(loc.startswith("repo:") for loc in locations)
            sha = rec.get("sha256")
            for file_id, activity, port in generated:
                if file_id == draft and activity in runs:
                    by = {"run": acc.handle(activity)}
                    _put(by, "port", port or ctx.port_of(matched.get(activity), "outputs", sha))
                    obj["generated_by"] = by
                    break
            users = []
            for activity, file_id, port in used:
                if file_id == draft and activity in runs:
                    entry = {"run": acc.handle(activity)}
                    _put(entry, "port", port or ctx.port_of(matched.get(activity), "inputs", sha))
                    users.append(entry)
            users.sort(key=lambda e: (e["run"], e.get("port", "")))
            _put(obj, "used_by", users)

        elif kind == "run":
            for key in ("name", "command", "code_version"):
                _put(obj, key, rec.get(key))
            _put(obj, "pipeline", acc.ref(rec.get("pipeline")))
            record = matched.get(draft)
            obj.update(_record_fields(record))
            ins = []
            for activity, file_id, port in used:
                if activity == draft:
                    entry = {"file": acc.handle(file_id)}
                    _put(entry, "port", port or ctx.port_of(record, "inputs", acc.get(file_id).get("sha256")))
                    ins.append(entry)
            outs = []
            for file_id, activity, port in generated:
                if activity == draft:
                    entry = {"file": acc.handle(file_id)}
                    _put(entry, "port", port or ctx.port_of(record, "outputs", acc.get(file_id).get("sha256")))
                    outs.append(entry)
            for items, key in ((ins, "inputs"), (outs, "outputs")):
                items.sort(key=lambda e: (e.get("port", ""), e["file"]))
                _put(obj, key, items)

        elif kind == "pipeline":
            for key in ("name", "origin", "validated_with", "code_version", "language_version"):
                _put(obj, key, rec.get(key))
            language = rec.get("workflow_language")
            _put(obj, "language", "CWL" if language == EDAM_CWL else language)
            _put(obj, "definition", acc.ref(rec.get("definition")))
            _put(obj, "graph", _graph(acc, ctx, rec.get("definition")))

        else:
            label = rec.get("name") or rec.get("statement")
            _put(obj, "label", label if isinstance(label, str) else None)

        objects[acc.handle(draft)] = obj
    return objects


def evidence(root: Path) -> dict:
    accounts = load_accounts(root)
    _stop_on_problems(accounts)
    names = score_names(accounts)
    clashes = {n: c for n, c in names.items() if len(c) > 1}
    if clashes:
        raise AccountError("\n  ".join(
            f"score name {n!r} is used by {len(c)} claims: {', '.join(c)}" for n, c in clashes.items()))
    mint_all(accounts)
    ctx = Context(root)
    objects: dict[str, dict] = {}
    for acc in accounts:
        objects.update(account_objects(acc, ctx))
    files: dict[str, str] = {}
    for handle in sorted(objects):
        obj = objects[handle]
        if obj["kind"] == "file" and obj.get("sha256"):
            files.setdefault(obj["sha256"], handle)
    return {
        "evidence": EVIDENCE_VERSION,
        "dapper": dp.version(),
        "objects": objects,
        "variables": {name: claims[0] for name, claims in sorted(names.items())},
        "files_by_sha256": files,
    }


def _jsonable(value: Any) -> Any:
    if isinstance(value, (_dt.date, _dt.datetime)):
        return value.isoformat()
    raise TypeError(f"{type(value).__name__} is not JSON")


def evidence_text(root: Path) -> str:
    return json.dumps(evidence(root), indent=2, sort_keys=True, ensure_ascii=False, default=_jsonable) + "\n"
