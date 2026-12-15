"""`sanitism init` and `sanitism pages init`, against the installed tools."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import yaml

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

from sanitism import project as pj
from sanitism.cli import main

ANSWERS = ["--yes", "--title", "Dose & Response: a 'test'", "--author", "Ada", "--email", "ada@example.org"]


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> Path:
    dest = tmp_path_factory.mktemp("made") / "my-study"
    assert main(["init", str(dest), *ANSWERS]) == 0
    return dest


def test_layout(made: Path):
    for rel in (
        "pyproject.toml", "Makefile", "README.md", "AGENTS.md", ".gitignore",
        "shared/manifest.yaml", "shared/README.md", "shared/tables/example.csv",
        "docs/pyproject.toml", "docs/src/manuscript/manifest.yaml", "docs/src/proposal/manifest.yaml",
        "present/pyproject.toml", "present/manifest.yaml", "present/presentations/kickoff/slides.md",
        "present/shared/vite.config.ts",
        ".claude/skills/sanitism/SKILL.md", ".agents/skills/sanitism/example/accounts/growth/blue-light.yaml",
        ".claude/skills/document-sanity/SKILL.md", ".claude/skills/presentation-sanity/SKILL.md",
        ".agents/skills/document-sanity/SKILL.md", ".agents/skills/presentation-sanity/SKILL.md",
    ):
        assert (made / rel).is_file(), rel
    # The root is neither tool's project, and each side keeps its skill out of
    # its own folder (they are installed once, at the root).
    assert not (made / "manifest.yaml").exists() and not (made / "src").exists()
    assert not (made / "docs/.claude").exists() and not (made / "present/.claude").exists()
    assert not list(made.rglob("*.tmpl"))


def test_root_is_a_uv_workspace_over_both_sides(made: Path):
    root = tomllib.loads((made / "pyproject.toml").read_text())
    assert root["project"]["name"] == "my-study"
    assert root["project"]["dependencies"] == ["my-study-docs", "my-study-present"]
    assert root["tool"]["uv"]["workspace"]["members"] == ["docs", "present"]
    assert root["tool"]["uv"]["default-groups"] == ["manim"]
    assert root["dependency-groups"]["manim"] == ["presentation-sanity[manim]"]
    assert "'test'" in root["project"]["description"]
    docs = tomllib.loads((made / "docs/pyproject.toml").read_text())
    present = tomllib.loads((made / "present/pyproject.toml").read_text())
    # Member names must differ, and each side pins its own tool.
    assert docs["project"]["name"] == "my-study-docs"
    assert present["project"]["name"] == "my-study-present"
    assert docs["project"]["dependencies"][0].startswith("document-sanity @ git+")
    assert present["project"]["dependencies"][0].startswith("presentation-sanity @ git+")


def test_every_starter_manifest_imports_from_shared(made: Path):
    from document_sanity.manifest import Manifest
    from presentation_sanity.project import load_project

    for doc in ("manuscript", "proposal"):
        manifest = Manifest(made / "docs/src" / doc / "manifest.yaml")
        assert manifest.raw["imports"] == [{"from": "../../../shared"}]
        entry = manifest.variables["example_shared_count"]
        assert (entry.value, entry.format, entry.origin) == (12453, ",", "../../../shared/manifest.yaml")
        assert manifest.tables["example_shared_table"].format == "csv"
    talks = load_project(made / "present").manifest
    assert talks.variables["example_shared_count"].origin == "../shared/manifest.yaml"
    assert "example_shared_table" in talks.tables
    # The starters' own numbers are still theirs.
    assert talks.variables["num_samples"].origin is None


def test_the_site_recipe_survives_make_and_the_shell(made: Path):
    makefile = (made / "Makefile").read_text()
    line = next(l for l in makefile.splitlines() if "site/index.html" in l and "printf" in l)
    page = line.split("'%s\\n' '", 1)[1].rsplit("' > site/index.html", 1)[0]
    assert "'" not in page                       # the title's quotes are entities
    assert "Dose &amp; Response: a &#x27;test&#x27;" in page
    assert './docs/' in page and './present/' in page
    assert pj.index_html("Cost: $5") .count("$$5") == 2


def test_both_tools_check_passes_out_of_the_box(made: Path):
    for module, root in (("document_sanity", "docs"), ("presentation_sanity", "present")):
        if module == "document_sanity":
            cmd = [sys.executable, "-m", module, "html", "--root", str(made / root), "--version", "manuscript"]
        else:
            cmd = [sys.executable, "-m", module, "check", "--root", str(made / root)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        assert proc.returncode == 0, proc.stdout + proc.stderr


def test_existing_files_are_never_overwritten(tmp_path: Path, capsys):
    dest = tmp_path / "taken"
    dest.mkdir()
    (dest / "README.md").write_text("mine\n")
    assert main(["init", str(dest), *ANSWERS]) == 1
    assert "already has files this would replace" in capsys.readouterr().err
    assert (dest / "README.md").read_text() == "mine\n"
    assert sorted(p.name for p in dest.iterdir()) == ["README.md"]     # nothing was written


def test_a_tool_project_is_not_a_root(tmp_path: Path, capsys):
    (tmp_path / "paper/src/manuscript").mkdir(parents=True)
    (tmp_path / "paper/src/manuscript/manifest.yaml").write_text("metadata: {}\n")
    assert main(["init", str(tmp_path / "paper"), *ANSWERS]) == 1
    assert "already a document-sanity project" in capsys.readouterr().err
    (tmp_path / "talks/presentations").mkdir(parents=True)
    (tmp_path / "talks/manifest.yaml").write_text("metadata: {}\n")
    assert main(["init", str(tmp_path / "talks"), *ANSWERS]) == 1
    assert "already a presentation-sanity project" in capsys.readouterr().err


def test_starter_first_and_no_skills(tmp_path: Path):
    dest = tmp_path / "lean"
    assert main(["init", str(dest), *ANSWERS, "--starter", "proposal", "--first", "defense", "--no-skills"]) == 0
    assert pj.documents(dest / "docs") == ["proposal"]
    assert pj.presentations(dest / "present") == ["defense"]
    assert not (dest / ".claude").exists()
    readme = (dest / "README.md").read_text()
    assert "VERSION=proposal" in readme and "TARGET=defense:slides" in readme


def test_add_import_leaves_an_existing_block_alone(tmp_path: Path):
    manifest = tmp_path / "a/b/manifest.yaml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("imports:\n  - from: ../elsewhere\nvariables:\n  N: 1\n")
    before = manifest.read_text()
    assert pj.add_import(manifest, tmp_path / "shared") is False
    assert manifest.read_text() == before
    manifest.write_text("variables:\n  N: 1")           # no trailing newline
    assert pj.add_import(manifest, tmp_path / "shared") is True
    assert yaml.safe_load(manifest.read_text()) == {
        "variables": {"N": 1}, "imports": [{"from": "../../shared"}]}


def test_pages_init_writes_one_workflow_at_the_root(made: Path, capsys):
    assert main(["pages", "init", "--root", str(made / "docs" / "src")]) == 0     # found by walking up
    out = capsys.readouterr().out
    assert "PUBLIC" in out and "no uv.lock" in out
    workflow = (made / ".github/workflows/pages.yml").read_text()
    data = yaml.safe_load(workflow)
    steps = data["jobs"]["build"]["steps"]
    assert any("texlive" in str(s.get("run", "")) for s in steps)
    assert any(s.get("working-directory") == "present" and s.get("run") == "npm ci" for s in steps)
    build = next(s["run"] for s in steps if s.get("name") == "Build site/")
    assert build.startswith("make site") and "--skip-manim --skip-figures" in build
    assert 'UV_RUN="uv run --no-sync"' in build and "steps.pages.outputs.base_path" in build
    assert "@@" not in workflow
    # Rerunning with the same options is fine; different options need --force.
    assert main(["pages", "init", "--root", str(made)]) == 0
    assert main(["pages", "init", "--root", str(made), "--no-pdf"]) == 1
    assert main(["pages", "init", "--root", str(made), "--no-pdf", "--force", "--branch", "trunk"]) == 0
    workflow = (made / ".github/workflows/pages.yml").read_text()
    assert "texlive" not in workflow and 'DOCS_FLAGS="--no-pdf"' in workflow and "[trunk]" in workflow


def test_pages_init_outside_a_project(tmp_path: Path, capsys):
    assert main(["pages", "init", "--root", str(tmp_path)]) == 1
    assert "no sanitism project" in capsys.readouterr().err


def test_git_makes_one_commit_and_leaves_an_enclosing_repository_alone(tmp_path: Path, capsys):
    def git(cwd: Path, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()

    fresh = tmp_path / "fresh"
    assert main(["init", str(fresh), *ANSWERS, "--git", "--no-skills"]) == 0
    capsys.readouterr()
    if git(fresh, "rev-list", "--count", "HEAD") != "1":     # no git identity on this machine
        pytest.skip("git could not commit here")
    assert git(fresh, "status", "--porcelain") == ""
    assert git(fresh, "ls-files", "shared/manifest.yaml", "docs/pyproject.toml") != ""

    outer = tmp_path / "outer"
    outer.mkdir()
    git(outer, "init", "-q")
    (outer / "unrelated.txt").write_text("not ours\n")
    assert main(["init", str(outer / "inner"), *ANSWERS, "--git", "--no-skills"]) == 0
    assert "left it alone" in capsys.readouterr().out
    assert git(outer, "diff", "--cached", "--name-only") == ""      # nothing staged
    assert not (outer / "inner" / ".git").exists()


def test_update_runs_both_tools_and_refreshes_the_root_skills(tmp_path: Path, capfd):
    dest = tmp_path / "older"
    assert main(["init", str(dest), *ANSWERS]) == 0
    # Make it look like an older project: stale skills, an old Vite config, no DataTable.
    for name in ("sanitism", "document-sanity", "presentation-sanity"):
        (dest / ".claude/skills" / name / "SKILL.md").write_text("old skill\n")
    (dest / "present/shared/components/DataTable.vue").unlink()
    (dest / "present/shared/vite.config.ts").write_text("export default {}\n")
    capfd.readouterr()

    assert main(["update", "--root", str(dest / "docs"), "--no-lock", "--dry-run"]) == 0
    assert (dest / ".claude/skills/document-sanity/SKILL.md").read_text() == "old skill\n"

    assert main(["update", "--root", str(dest), "--no-lock"]) == 0
    out = capfd.readouterr().out
    assert "document-sanity v" in out and "presentation-sanity v" in out
    for name in ("sanitism", "document-sanity", "presentation-sanity"):
        assert (dest / ".claude/skills" / name / "SKILL.md").read_text() != "old skill\n"
    assert not (dest / "docs/.claude").exists() and not (dest / "present/.claude").exists()
    assert (dest / "present/shared/components/DataTable.vue").is_file()
    assert (dest / "present/shared/vite.config.ts").read_text() == "export default {}\n"
    assert "update --shared" in out

    assert main(["update", "--root", str(dest), "--no-lock", "--shared"]) == 0
    assert ".cache/manifest.yaml" in (dest / "present/shared/vite.config.ts").read_text()


def test_update_outside_a_project(tmp_path: Path, capsys):
    assert main(["update", "--root", str(tmp_path)]) == 1
    assert "no sanitism project" in capsys.readouterr().err
