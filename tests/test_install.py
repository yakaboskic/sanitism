"""`sanitism accounts install`: pin DAPPER in the root pyproject.toml, then `uv sync`.

No test reaches the network: each runs with --no-sync, or with uv stubbed.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import tomlkit

from sanitism import dapper as dp
from sanitism import install as inst
from sanitism import project as pj
from sanitism.cli import main

REQ = dp.requirement(dp.DAPPER_VERSION)
GROUP_LINES = f'accounts = [\n    "{REQ}",\n    "{dp.OPENPYXL}",\n]\n'
# An invented project root, with comments where an edit could disturb them.
PYPROJECT = '''\
[project]
name = "orchard-study"   # the root of a made-up study
version = "0.1.0"
# Packages both sides use go here.
dependencies = [
    "orchard-study-docs",  # docs/
    "orchard-study-present",
]

# Charts for the talks. `uv sync` installs it.
[dependency-groups]
charts = ["matplotlib>=3.8"]

[tool.uv]
package = false   # not a package
default-groups = ["charts"]

# Each side is a workspace member.
[tool.uv.workspace]
members = ["docs", "present"]
'''
COMMENT_BLOCK = "".join(f"# {line}\n" for line in inst.COMMENT)


def make_root(base: Path, text: str | None = PYPROJECT) -> Path:
    root = base / "orchard"
    (root / "docs").mkdir(parents=True)
    (root / "present").mkdir()
    (root / "Makefile").write_text("site:\n")
    if text is not None:
        (root / "pyproject.toml").write_text(text)
    return root


def install(root: Path, *extra: str) -> int:
    return main(["accounts", "install", "--root", str(root), *extra])


def doc(root: Path) -> tomlkit.TOMLDocument:
    return tomlkit.parse((root / "pyproject.toml").read_text())


# ── the pin ──────────────────────────────────────────────────────────────────

def test_a_fresh_root_gets_the_group_the_default_and_the_comment(tmp_path: Path, capsys):
    root = make_root(tmp_path)
    assert install(root, "--no-sync") == 0
    out = capsys.readouterr().out
    text = (root / "pyproject.toml").read_text()
    data = doc(root)
    assert data["dependency-groups"]["accounts"] == [REQ, dp.OPENPYXL]
    assert data["dependency-groups"]["charts"] == ["matplotlib>=3.8"]
    assert data["tool"]["uv"]["default-groups"] == ["charts", "accounts"]
    added = f"\n{COMMENT_BLOCK}{GROUP_LINES}"                    # one entry per line
    assert added in text
    # Everything else, comments included, is byte for byte what it was.
    assert text.replace(added, "", 1).replace('["charts", "accounts"]', '["charts"]') == PYPROJECT
    assert f"→ pyproject.toml: DAPPER {dp.DAPPER_VERSION} in [dependency-groups] accounts" in out
    assert "[tool.uv] default-groups: added 'accounts'" in out
    assert f"{dp.OPENPYXL}: what DAPPER reads spreadsheets with" in out
    assert "uv sync: not run (--no-sync)" in out
    assert "uv run --with sanitism sanitism accounts lint" in out
    assert "uv run --with sanitism sanitism accounts export" in out


def test_a_second_run_changes_nothing(tmp_path: Path, capsys):
    root = make_root(tmp_path)
    assert install(root, "--no-sync") == 0
    before = (root / "pyproject.toml").read_bytes()
    capsys.readouterr()
    assert install(root, "--no-sync") == 0
    assert (root / "pyproject.toml").read_bytes() == before
    out = capsys.readouterr().out
    assert f"DAPPER {dp.DAPPER_VERSION} is already pinned in [dependency-groups] accounts; nothing to change" in out
    assert before.decode().count(inst.COMMENT[0]) == 1


def test_another_release_is_changed_in_place(tmp_path: Path, capsys):
    root = make_root(tmp_path)
    assert install(root, "--no-sync") == 0
    before = (root / "pyproject.toml").read_text()
    capsys.readouterr()
    assert install(root, "--no-sync", "--dapper", "0.3.5") == 0
    assert f"DAPPER {dp.DAPPER_VERSION} → 0.3.5 in [dependency-groups] accounts" in capsys.readouterr().out
    after = (root / "pyproject.toml").read_text()
    assert after == before.replace(f"dapper@{dp.DAPPER_VERSION}", "dapper@0.3.5")
    assert after.count(inst.COMMENT[0]) == 1


def test_other_entries_of_the_group_are_kept_and_a_legacy_entry_is_replaced(tmp_path: Path):
    text = PYPROJECT.replace(
        'charts = ["matplotlib>=3.8"]\n',
        'charts = ["matplotlib>=3.8"]\n'
        'accounts = [\n    "rich>=13",\n'
        '    "dapper-provenance[lint,locate] @ git+https://github.com/broadinstitute/dapper@0.3.2",\n'
        '    "dapper_model @ git+https://github.com/broadinstitute/dapper@0.3.3",\n]\n')
    root = make_root(tmp_path, text)
    assert install(root, "--no-sync") == 0
    data = doc(root)
    assert data["dependency-groups"]["accounts"] == ["rich>=13", REQ, dp.OPENPYXL]   # never two DAPPER entries
    assert data["tool"]["uv"]["default-groups"] == ["charts", "accounts"]
    assert inst.COMMENT[0] not in (root / "pyproject.toml").read_text()           # the group was the author's


@pytest.mark.parametrize("dev, expected", [(True, ["dev", "accounts"]), (False, ["accounts"])])
def test_without_a_default_groups_key(tmp_path: Path, dev: bool, expected: list[str]):
    text = PYPROJECT.replace('default-groups = ["charts"]\n', "")
    if dev:
        text = text.replace('charts = ["matplotlib>=3.8"]\n', 'charts = ["matplotlib>=3.8"]\ndev = ["pytest"]\n')
    root = make_root(tmp_path, text)
    assert install(root, "--no-sync") == 0
    assert doc(root)["tool"]["uv"]["default-groups"] == expected


def test_a_minimal_root_gets_every_table(tmp_path: Path):
    text = '[project]\nname = "x"\nversion = "0"\n\n[tool.hatch.build]\nexclude = ["junk"]  # keep\n'
    root = make_root(tmp_path, text)
    assert install(root, "--no-sync") == 0
    data = doc(root)
    assert data["dependency-groups"]["accounts"] == [REQ, dp.OPENPYXL]
    assert data["tool"]["uv"]["default-groups"] == ["accounts"]
    assert data["tool"]["hatch"]["build"]["exclude"] == ["junk"]
    written = (root / "pyproject.toml").read_text()
    assert written.startswith(text) and "[dependency-groups]\n" + COMMENT_BLOCK + GROUP_LINES in written
    assert install(root, "--no-sync") == 0
    assert (root / "pyproject.toml").read_text() == written


def test_dapper_already_in_project_dependencies_is_updated_there(tmp_path: Path, capsys):
    text = PYPROJECT.replace(
        '    "orchard-study-present",\n',
        '    "orchard-study-present",\n'
        '    "dapper-model[lint,locate] @ git+https://github.com/broadinstitute/dapper@0.3.2",  # pinned by hand\n')
    root = make_root(tmp_path, text)
    assert install(root, "--no-sync") == 0
    out = capsys.readouterr().out
    after = (root / "pyproject.toml").read_text()
    assert f'    "{REQ}",  # pinned by hand\n    "{dp.OPENPYXL}",\n]' in after
    assert doc(root)["project"]["dependencies"] == [
        "orchard-study-docs", "orchard-study-present", REQ, dp.OPENPYXL]
    assert "accounts" not in doc(root)["dependency-groups"]
    assert f"DAPPER 0.3.2 → {dp.DAPPER_VERSION} (extras lint,locate → lint) in [project].dependencies" in out
    assert "no `accounts` group added" in out
    before = (root / "pyproject.toml").read_text()
    assert install(root, "--no-sync") == 0
    assert (root / "pyproject.toml").read_text() == before


def test_a_pin_from_the_first_release_is_brought_up_to_date(tmp_path: Path, capsys):
    """`[lint,locate]` (which pulls a PDF library and its Pillow pin) is rewritten to `[lint]`,
    openpyxl is added, and the comment that release wrote gains the line saying why."""
    old_comment = "".join(f"# {line}\n" for line in inst.COMMENT[:3])
    old_req = f"dapper-model[lint,locate] @ git+https://github.com/broadinstitute/dapper@{dp.DAPPER_VERSION}"
    text = PYPROJECT.replace(
        'charts = ["matplotlib>=3.8"]\n',
        f'charts = ["matplotlib>=3.8"]\n\n{old_comment}accounts = ["{old_req}"]\n').replace(
        'default-groups = ["charts"]', 'default-groups = ["charts", "accounts"]')
    root = make_root(tmp_path, text)
    assert install(root, "--no-sync") == 0
    out = capsys.readouterr().out
    assert f"→ pyproject.toml: DAPPER {dp.DAPPER_VERSION} (extras lint,locate → lint) in [dependency-groups] accounts" in out
    assert f"{dp.OPENPYXL}: what DAPPER reads spreadsheets with" in out
    after = (root / "pyproject.toml").read_text()
    assert f"\n{COMMENT_BLOCK}{GROUP_LINES}" in after
    assert after.count(inst.COMMENT[3]) == 1 and "locate" not in after.split(COMMENT_BLOCK)[1]
    capsys.readouterr()
    assert install(root, "--no-sync") == 0
    assert (root / "pyproject.toml").read_text() == after
    assert "nothing to change" in capsys.readouterr().out


def test_a_crlf_pin_from_the_first_release_keeps_its_line_endings(tmp_path: Path, capsys):
    old_comment = "".join(f"# {line}\n" for line in inst.COMMENT[:3])
    old_req = f"dapper-model[lint,locate] @ git+https://github.com/broadinstitute/dapper@{dp.DAPPER_VERSION}"
    text = PYPROJECT.replace(
        'charts = ["matplotlib>=3.8"]\n',
        f'charts = ["matplotlib>=3.8"]\n\n{old_comment}accounts = ["{old_req}"]\n').replace(
        'default-groups = ["charts"]', 'default-groups = ["charts", "accounts"]')
    root = make_root(tmp_path)
    (root / "pyproject.toml").write_bytes(text.replace("\n", "\r\n").encode())
    assert install(root, "--no-sync") == 0
    written = (root / "pyproject.toml").read_bytes().decode()
    assert written.count("\n") == written.count("\r\n")
    after = written.replace("\r\n", "\n")
    assert f"\n{COMMENT_BLOCK}{GROUP_LINES}" in after and after.count(inst.COMMENT[3]) == 1
    assert install(root, "--no-sync") == 0
    assert (root / "pyproject.toml").read_bytes().decode() == written


def test_an_openpyxl_the_author_pinned_is_kept(tmp_path: Path, capsys):
    text = PYPROJECT.replace(
        'charts = ["matplotlib>=3.8"]\n',
        f'charts = ["matplotlib>=3.8"]\naccounts = ["openpyxl==3.1.2", "{REQ}"]\n').replace(
        'default-groups = ["charts"]', 'default-groups = ["charts", "accounts"]')
    root = make_root(tmp_path, text)
    assert install(root, "--no-sync") == 0
    assert (root / "pyproject.toml").read_text() == text                  # one line, as the author wrote it
    out = capsys.readouterr().out
    assert "nothing to change" in out and "spreadsheets" not in out
    # Without it, openpyxl is added once, and the one-line array becomes one entry per line.
    (root / "pyproject.toml").write_text(text.replace('"openpyxl==3.1.2", ', ""))
    assert install(root, "--no-sync") == 0
    assert GROUP_LINES in (root / "pyproject.toml").read_text()
    assert install(root, "--no-sync") == 0
    assert doc(root)["dependency-groups"]["accounts"] == [REQ, dp.OPENPYXL]


def test_the_requirement_leaves_out_the_locate_extra():
    assert REQ == f"dapper-model[lint] @ git+https://github.com/broadinstitute/dapper@{dp.DAPPER_VERSION}"
    assert dp.DEPENDENCY == REQ and "locate" not in REQ
    assert inst.extras_of("dapper-model[ lint , locate ] @ git+x@1") == "lint,locate"
    assert inst.extras_of("dapper-model @ git+x@1") == ""


def test_a_missing_openpyxl_is_named(monkeypatch, tmp_path: Path):
    class Locate:
        @staticmethod
        def check(locator, path):
            raise ImportError("No module named 'openpyxl'")

    monkeypatch.setattr(dp, "_load", lambda name: Locate)
    with pytest.raises(dp.DapperMissing) as caught:
        dp.check_locator({"cell": "B2", "sheet": "S"}, tmp_path / "x.xlsx")
    assert "openpyxl" in caught.value.detail and "locate" not in caught.value.detail


def test_a_crlf_file_keeps_its_line_endings(tmp_path: Path):
    text = PYPROJECT.replace("\n", "\r\n")
    root = make_root(tmp_path)
    (root / "pyproject.toml").write_bytes(text.encode())
    assert install(root, "--no-sync") == 0
    written = (root / "pyproject.toml").read_bytes().decode()
    assert written.count("\n") == written.count("\r\n")                  # no bare \n anywhere
    assert written.replace("\r\n", "\n").startswith(PYPROJECT.split("[tool.uv]")[0].rstrip("\n"))
    assert doc(root)["dependency-groups"]["accounts"] == [REQ, dp.OPENPYXL]
    before = (root / "pyproject.toml").read_bytes()
    assert install(root, "--no-sync") == 0
    assert (root / "pyproject.toml").read_bytes() == before                    # nothing to change


@pytest.mark.parametrize("text", [
    PYPROJECT.rstrip("\n"),
    '[project]\nname = "x"\nversion = "0"\ndependencies = ["rich"]',
])
def test_a_file_without_a_final_newline(tmp_path: Path, text: str):
    root = make_root(tmp_path, text)
    assert install(root, "--no-sync") == 0
    data = doc(root)
    assert data["dependency-groups"]["accounts"] == [REQ, dp.OPENPYXL]
    pin = inst.find_pin(root)
    assert (pin.where, pin.version) == ("[dependency-groups] accounts", dp.DAPPER_VERSION)
    assert "\r" not in (root / "pyproject.toml").read_bytes().decode()


@pytest.mark.parametrize("bad", ["", "0.3 4", "0.3.4;rm", "../main", "0.3.4\n", "v1/2"])
def test_a_bad_version_is_refused(tmp_path: Path, capsys, bad: str):
    root = make_root(tmp_path)
    assert install(root, "--no-sync", "--dapper", bad) == 1
    assert "is not a DAPPER release" in capsys.readouterr().err
    assert (root / "pyproject.toml").read_text() == PYPROJECT


def test_no_pyproject_or_bad_toml_is_an_error(tmp_path: Path, capsys):
    root = make_root(tmp_path, None)
    assert install(root, "--no-sync") == 1
    assert "has no pyproject.toml" in capsys.readouterr().err
    (root / "pyproject.toml").write_text("[project\nname = 1\n")
    assert install(root, "--no-sync") == 1
    assert "pyproject.toml is not valid TOML" in capsys.readouterr().err
    (root / "pyproject.toml").write_text("dependency-groups = 3\n")
    assert install(root, "--no-sync") == 1
    assert "`dependency-groups` is not a table" in capsys.readouterr().err


def test_install_needs_no_dapper(tmp_path: Path, monkeypatch):
    def boom():
        raise AssertionError("accounts install imported DAPPER")

    monkeypatch.setattr(dp, "module", boom)
    assert install(make_root(tmp_path), "--no-sync") == 0


# ── uv sync, stubbed ─────────────────────────────────────────────────────────

class FakeUv:
    """Stands in for `uv sync` and `uv run … import dapper`."""

    def __init__(self, sync_code=0, sync_err="", printed=dp.DAPPER_VERSION, check_code=0):
        self.calls: list[list[str]] = []
        self.sync_code, self.sync_err, self.printed, self.check_code = sync_code, sync_err, printed, check_code

    def __call__(self, cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
        self.calls.append(cmd)
        if cmd[1:] == ["sync"]:
            return subprocess.CompletedProcess(cmd, self.sync_code, "", self.sync_err)
        return subprocess.CompletedProcess(cmd, self.check_code, f"{self.printed}\n", "")


@pytest.fixture
def uv(monkeypatch):
    fake = FakeUv()
    monkeypatch.setattr(inst, "_uv", lambda: "/fake/uv")
    monkeypatch.setattr(inst, "_run", fake)
    return fake


def test_sync_then_confirm_the_release(tmp_path: Path, uv: FakeUv, capsys):
    root = make_root(tmp_path)
    assert install(root) == 0
    out = capsys.readouterr().out
    assert "uv sync: done" in out and f"DAPPER {dp.DAPPER_VERSION} installed" in out
    assert uv.calls == [["/fake/uv", "sync"],
                        ["/fake/uv", "run", "--no-sync", "python", "-c", "import dapper; print(dapper.__version__)"]]


def test_uv_missing(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setattr(inst, "_uv", lambda: None)
    monkeypatch.setattr(inst, "_run", lambda *a: pytest.fail("uv was run"))
    root = make_root(tmp_path)
    assert install(root) == 0
    out = capsys.readouterr().out
    assert "uv not found" in out and "run `uv sync`" in out
    assert doc(root)["dependency-groups"]["accounts"] == [REQ, dp.OPENPYXL]   # the pin is written


def test_a_failed_sync_shows_uv_and_the_moved_tag_hint(tmp_path: Path, uv: FakeUv, capsys):
    uv.sync_code = 1
    uv.sync_err = ("Resolved 12 packages\n"
                   "error: Package metadata name `dapper-provenance` does not match given name `dapper-model`\n")
    assert install(make_root(tmp_path)) == 1
    err = capsys.readouterr().err
    assert "error: `uv sync` failed" in err and "does not match given name" in err
    assert "tag was moved upstream" in err
    assert "uv lock --refresh -P dapper-model" in err
    assert len(uv.calls) == 1                                           # no check after a failure


def test_a_failed_sync_without_that_cause_has_no_hint(tmp_path: Path, uv: FakeUv, capsys):
    uv.sync_code, uv.sync_err = 2, "error: network unreachable\n"
    assert install(make_root(tmp_path)) == 1
    err = capsys.readouterr().err
    assert "network unreachable" in err and "moved upstream" not in err


def test_another_release_installed_is_an_error(tmp_path: Path, uv: FakeUv, capsys):
    uv.printed = "0.3.3"
    assert install(make_root(tmp_path)) == 1
    assert f"holds DAPPER 0.3.3, not {dp.DAPPER_VERSION}" in capsys.readouterr().err


def test_a_branch_or_commit_is_installed_without_the_release_check(tmp_path: Path, uv: FakeUv, capsys):
    for ref in ("main", "df09e6b4ea35"):
        assert install(make_root(tmp_path / ref), "--dapper", ref) == 0
        captured = capsys.readouterr()
        assert f"DAPPER {dp.DAPPER_VERSION} installed (from {ref})" in captured.out
        assert "pinned elsewhere" not in captured.err
    # A release-like version still has to be the one installed.
    assert install(make_root(tmp_path / "rc"), "--dapper", "v0.4.0rc1") == 1
    assert f"holds DAPPER {dp.DAPPER_VERSION}, not v0.4.0rc1" in capsys.readouterr().err


def test_an_environment_that_cannot_import_dapper_is_an_error(tmp_path: Path, uv: FakeUv, capsys):
    uv.check_code, uv.printed = 1, ""
    assert install(make_root(tmp_path)) == 1
    assert "cannot import DAPPER" in capsys.readouterr().err


# ── where the other commands say to go ───────────────────────────────────────

def test_dapper_missing_with_and_without_a_pin(tmp_path: Path, no_dapper, capsys):
    root = make_root(tmp_path)
    assert main(["accounts", "lint", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "1. Pin and install DAPPER" in err and "uvx sanitism accounts install" in err
    assert dp.RUN_HINT in err

    assert install(root, "--no-sync") == 0
    capsys.readouterr()
    assert main(["accounts", "lint", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert f"The project pins DAPPER {dp.DAPPER_VERSION}, but this command is not running" in err
    assert dp.RUN_HINT in err and "1. Pin" not in err


def test_find_pin_reads_both_places(tmp_path: Path):
    root = make_root(tmp_path)
    assert inst.find_pin(root) is None
    assert install(root, "--no-sync", "--dapper", "0.3.5") == 0
    pin = inst.find_pin(root)
    assert (pin.where, pin.version) == ("[dependency-groups] accounts", "0.3.5")
    (root / "pyproject.toml").write_text('[project]\ndependencies = ["dapper-model>=0.3"]\n')
    pin = inst.find_pin(root)
    assert pin.where == "[project].dependencies" and pin.version is None


def test_update_reports_the_pin_and_leaves_it(tmp_path: Path, capfd):
    root = tmp_path / "made"
    assert main(["init", str(root), "--yes", "--no-skills", "--title", "Orchard"]) == 0
    assert install(root, "--no-sync", "--dapper", "0.3.5") == 0
    capfd.readouterr()
    pinned = doc(root)["dependency-groups"]["accounts"]
    assert main(["update", "--root", str(root), "--no-lock"]) == 0
    out = capfd.readouterr().out
    assert "DAPPER 0.3.5 stays pinned in [dependency-groups] accounts" in out
    assert "sanitism accounts install --dapper <version>" in out
    assert doc(root)["dependency-groups"]["accounts"] == pinned


@pytest.mark.parametrize("before, after", [
    ("# an earlier release\n.venv/\n", "# an earlier release\n.venv/\n.sanitism/\n"),
    ("# an earlier release\r\n.venv/", "# an earlier release\r\n.venv/\r\n.sanitism/\r\n"),
    (None, ".sanitism/\n"),
])
def test_update_ignores_the_minted_copies_in_an_older_project(tmp_path: Path, capfd, before, after):
    root = tmp_path / "made"
    assert main(["init", str(root), "--yes", "--no-skills", "--title", "Orchard"]) == 0
    path = root / ".gitignore"
    if before is None:
        path.unlink()
    else:
        path.write_bytes(before.encode())
    capfd.readouterr()
    assert main(["update", "--root", str(root), "--no-lock", "--dry-run"]) == 0
    assert "would add .sanitism/" in capfd.readouterr().out
    assert main(["update", "--root", str(root), "--no-lock"]) == 0
    assert ".gitignore: added .sanitism/" in capfd.readouterr().out
    assert path.read_bytes().decode() == after
    assert main(["update", "--root", str(root), "--no-lock"]) == 0
    assert ".gitignore" not in capfd.readouterr().out
    assert path.read_bytes().decode() == after


def test_update_leaves_a_gitignore_that_has_it(tmp_path: Path, capfd):
    root = tmp_path / "made"
    assert main(["init", str(root), "--yes", "--no-skills", "--title", "Orchard"]) == 0
    (root / ".gitignore").write_text("/.sanitism\n")
    assert main(["update", "--root", str(root), "--no-lock"]) == 0
    assert (root / ".gitignore").read_text() == "/.sanitism\n"


def test_init_leaves_accounts_opt_in_and_the_makefile_offers_them():
    files = pj.root_files(pj.Answers("x", "X"), "manuscript", "kickoff")
    assert "accounts" not in tomlkit.parse(files["pyproject.toml"])["dependency-groups"]
    makefile = files["Makefile"]
    assert "evidence:\n\t$(UV_RUN) --with sanitism sanitism accounts lint\n" in makefile
    assert "\t$(UV_RUN) --with sanitism sanitism accounts export\n" in makefile
    assert "accounts-install:\n\t$(UV_RUN) --with sanitism sanitism accounts install" in makefile
    assert '@echo "  evidence ' in makefile and '@echo "  accounts-install ' in makefile
