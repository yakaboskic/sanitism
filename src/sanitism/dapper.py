"""The one place sanitism reaches DAPPER.

DAPPER is installed from a git tag, so it is not a dependency of the
`sanitism` package: a project that keeps accounts names it in its own
`pyproject.toml` (`DEPENDENCY` below). Nothing here imports DAPPER until a
command asks for it, so `init`, `update`, `pages` and `runs record` work
without it.

DAPPER's distribution is `dapper-model`; its module and command are `dapper`.
The PyPI package named `dapper` is another project, which is why the
distribution has a different name. If that one is installed instead, it is
recognised by lacking `root`, `load` and `__version__`, and refused.
"""

from __future__ import annotations

import copy
import importlib
import tempfile
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any

DEPENDENCY = "dapper-model[lint,locate] @ git+https://github.com/broadinstitute/dapper@0.3.4"
MODULE = "dapper"
PROFILE = "scientific-account"


class DapperMissing(Exception):
    """DAPPER is needed and is not installed (or is not DAPPER)."""


def _missing(detail: str) -> DapperMissing:
    return DapperMissing(
        f"{detail}\n"
        "  DAPPER is needed by `sanitism accounts`. Add it to the project's pyproject.toml:\n"
        f'    dependencies = ["{DEPENDENCY}"]\n'
        "  then run `uv sync`."
    )


@lru_cache(maxsize=None)
def module() -> ModuleType:
    """The installed DAPPER release, or DapperMissing."""
    try:
        found = importlib.import_module(MODULE)
    except ImportError:
        raise _missing("DAPPER is not installed.") from None
    if all(hasattr(found, attr) for attr in ("root", "load", "__version__")):
        return found
    raise _missing(
        f"the installed `{MODULE}` module is not DAPPER (it has no root, load and "
        "__version__); the PyPI package named `dapper` is another project. "
        "Uninstall it."
    )


def version() -> str:
    return module().__version__


def _load(name: str) -> ModuleType:
    try:
        return module().load(name)
    except ImportError as e:   # an extra (lint: linkml, locate: openpyxl) is missing
        raise _missing(f"DAPPER is installed without what `{name}` needs ({e}).") from e


@lru_cache(maxsize=None)
def _identity() -> tuple[ModuleType, Any]:
    ident = _load("dapper_identity")
    return ident, ident.load_schema(ident.SCHEMA_PATH)


@lru_cache(maxsize=None)
def _linter() -> tuple[ModuleType, Any, Any]:
    import yaml

    lp = _load("lint_provenance")
    ident, view = _identity()
    vocab = lp.Vocabulary.build(view, yaml.safe_load(lp.PROFILES_PATH.read_text()))
    try:
        validator = lp.build_validator(ident.SCHEMA_PATH)
    except ImportError as e:
        raise _missing(f"DAPPER is installed without its `lint` extra ({e}).") from e
    return lp, vocab, validator


def doc_groups() -> dict[str, str]:
    """DAPPER's node groups: the top-level key of a record list → its class."""
    return dict(_identity()[0].DOC_GROUPS)


def mint(document: dict) -> tuple[dict, dict[str, str]]:
    """A minted copy of `document` and the map {draft id: minted id}."""
    ident, view = _identity()
    minted = copy.deepcopy(document)
    mapping = ident.assign_ids(minted, view)
    return minted, dict(mapping)


def verify(minted: dict) -> list[str]:
    """DAPPER's identity check: every id is the hash of its record."""
    ident, view = _identity()
    return list(ident.verify(minted, view))


def lint(minted: dict) -> list[tuple[str, str, str]]:
    """DAPPER's `scientific-account` profile over a minted document: (severity, where, message)."""
    import yaml

    lp, vocab, validator = _linter()
    _, view = _identity()
    with tempfile.TemporaryDirectory(prefix="sanitism-lint-") as tmp:
        path = Path(tmp) / "account.dapper.yaml"
        path.write_text(yaml.safe_dump(minted, sort_keys=False, allow_unicode=True), encoding="utf-8")
        report = lp.lint(path, vocab, view, validator, PROFILE)
    return [(f.severity, f.where, f.message) for f in report.findings]


def check_locator(locator: dict, path: Path) -> str | None:
    """None when `path` holds the locator's value where it says; otherwise what is there."""
    try:
        return _load("locate_in_data").check(locator, path)
    except ImportError as e:
        raise _missing(f"DAPPER is installed without its `locate` extra ({e}).") from e
    except (ValueError, KeyError, OSError) as e:
        return str(e)
