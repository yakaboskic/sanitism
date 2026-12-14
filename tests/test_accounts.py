"""`sanitism runs record` and `sanitism accounts mint|lint|export`, on an invented project.

tests/fixtures/project/ is a made-up study: a CWL pipeline (`plot-heights`)
that labels plant heights, counts them, samples them and charts the sample,
and an account (`accounts/growth/heights.yaml`) whose claims quote the counts.
tests/fixtures/run/ is what one run of it wrote. Nothing in either is real data.
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

import jsonschema
import pytest
import yaml

from sanitism import cwl
from sanitism import dapper as dp
from sanitism import runs as rr
from sanitism.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMAS = Path(__file__).parent.parent / "src" / "sanitism" / "schemas"
# The git tree of the fixture's workflow.cwl, tools/ and scripts/ (a test checks it against git).
CODE_VERSION = "200ca3c5ecc6c02232dae9231161091ca01e892e"
WORKFLOW_SHA = "35aa5892f831409c696b4edfd35fe36efadf50ed850b5b82905687253f095c2b"
TALLIES_SHA = "8561a2af1cbf5cac6172aae0f0c4e3f0cf8813bd8b62cacc3a76d16d60ab4e4c"
H = "growth/heights"
ACCOUNT = f"accounts/{H}.yaml"
RECORD = "pipelines/plot-heights/runs/2026-12-14-a.yaml"
JOB = "pipelines/plot-heights/jobs/small.yml"
INPUT = "present/data/plot_heights.tsv"
# The input, written at test time under a git-ignored folder (its sha256 is in the account).
MEASUREMENTS = "plot\tplant\theight_cm\nA\t3\t31.0\nB\t7\t9.5\nC\t2\t18.0\n"
OUTPUTS = {"tallies": "tallies.tsv", "picked": "picked.csv", "chart": "chart.svg"}
PUBLISH = [
    "--publish", "tallies=shared/tables/tallies.tsv",
    "--publish", "picked=shared/tables/picked.csv",
    "--publish", "chart=shared/figures/heights/chart.svg",
]
HAS_GIT = shutil.which("git") is not None


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()


def make_project(base: Path, *, git_repo: bool = True) -> Path:
    """The fixture as a sanitism project. What git would drop (empty folders) or the
    sanitism repository would ignore (the input) is made here."""
    root = base / "study"
    shutil.copytree(FIXTURES / "project", root)
    (root / "docs").mkdir()
    (root / "Makefile").write_text("site:\n")
    (root / "present" / "data").mkdir(parents=True)
    (root / "present" / ".gitignore").write_text("data/*\n")
    (root / INPUT).write_text(MEASUREMENTS)
    if git_repo:
        git(root, "init", "-q")
    return root


def printed_run(base: Path, name: str, *, change: dict[str, str] | None = None) -> Path:
    """A finished run outside the project: its files, and what the runner printed."""
    out = base / name
    shutil.copytree(FIXTURES / "run", out)
    for filename, text in (change or {}).items():
        (out / filename).write_text(text)
    printed = {
        port: {"class": "File", "basename": filename, "path": str(out / filename),
               "location": (out / filename).as_uri(), "checksum": "sha1$not-used"}
        for port, filename in OUTPUTS.items()
    }
    path = base / f"{name}.json"
    path.write_text(json.dumps(printed, indent=4))
    return path


def record(root: Path, outputs: Path, *extra: str, pipeline: str = "plot-heights", job: str = JOB) -> int:
    return main([
        "runs", "record", pipeline, "--job", job, "--outputs", str(outputs),
        "--runner-version", "9.6.0", "--batch-system", "single_machine",
        "--root", str(root), *extra,
    ])


def schema(name: str) -> jsonschema.Draft202012Validator:
    return jsonschema.Draft202012Validator(json.loads((SCHEMAS / name).read_text()))


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


@pytest.fixture
def project(tmp_path: Path, capsys) -> Path:
    """The study with its run recorded, as `runs record` writes it."""
    root = make_project(tmp_path)
    first, second = printed_run(tmp_path, "out"), printed_run(tmp_path, "out2")
    assert record(root, first, "--name", "2026-12-14-a", *PUBLISH, "--repeat", str(second)) == 0
    capsys.readouterr()
    return root


def edit_account(root: Path, old: str, new: str) -> None:
    path = root / ACCOUNT
    text = path.read_text()
    assert old in text, old
    path.write_text(text.replace(old, new, 1))


def test_the_fixture_constants_are_the_files():
    assert rr.sha256_file(FIXTURES / "project/pipelines/plot-heights/workflow.cwl") == WORKFLOW_SHA
    assert rr.sha256_file(FIXTURES / "run/tallies.tsv") == TALLIES_SHA
    assert rr.code_version(FIXTURES / "project/pipelines/plot-heights") == CODE_VERSION


# ── runs record ──────────────────────────────────────────────────────────────

@pytest.mark.skipif(not HAS_GIT, reason="git is needed to tell local: from repo:")
def test_record_hashes_publishes_and_places_every_file(project: Path):
    data = load(project / RECORD)
    assert not list(schema("run-record.schema.json").iter_errors(data))
    assert list(data) == ["run_record", "run", "pipeline", "workflow", "code_version", "job",
                          "parameters", "runner", "containers", "inputs", "outputs", "reproduced"]
    assert data["run"] == "plot-heights/2026-12-14-a"
    assert data["pipeline"] == "pipelines/plot-heights"
    assert data["code_version"] == CODE_VERSION
    assert data["workflow"] == {"path": "pipelines/plot-heights/workflow.cwl", "sha256": WORKFLOW_SHA}
    assert data["job"]["path"] == JOB
    assert data["parameters"] == {"cutoff": 30.0, "sample_size": 3, "seed": 20261214}
    assert data["runner"] == {"name": "toil-cwl-runner", "version": "9.6.0", "batch_system": "single_machine"}
    assert data["containers"] == ["python:3.12-slim"]
    # The input is git-ignored (present/.gitignore), so only this machine has it.
    [measurements] = data["inputs"]
    assert measurements["port"] == "measurements"
    assert measurements["locations"] == [f"local:{INPUT}"]
    assert measurements["generated_by"] == "unknown"
    assert measurements["size"] == len(MEASUREMENTS.encode())
    # Outputs sorted by port, each published into shared/ with its own SHA-256 (not the runner's SHA-1).
    assert [o["port"] for o in data["outputs"]] == ["chart", "picked", "tallies"]
    tallies = data["outputs"][2]
    assert tallies["sha256"] == TALLIES_SHA
    assert tallies["locations"] == ["repo:shared/tables/tallies.tsv"]
    for out in data["outputs"]:
        rel = out["locations"][0].removeprefix("repo:")
        assert rr.sha256_file(project / rel) == out["sha256"]
    assert data["reproduced"] == {"runs": 2, "identical": True}


def test_a_repeat_that_differs_is_not_identical(tmp_path: Path):
    root = make_project(tmp_path, git_repo=False)
    first = printed_run(tmp_path, "out")
    other = printed_run(tmp_path, "out2", change={"picked.csv": "plot,plant\nZ,9\n"})
    assert record(root, first, *PUBLISH, "--repeat", str(other), "--name", "r1") == 0
    assert load(root / "pipelines/plot-heights/runs/r1.yaml")["reproduced"] == {"runs": 2, "identical": False}


def test_no_git_repository_means_everything_is_repo(tmp_path: Path):
    root = make_project(tmp_path, git_repo=False)
    if git(root, "rev-parse", "--is-inside-work-tree") == "true":
        pytest.skip("the temporary folder is inside a git repository")
    assert record(root, printed_run(tmp_path, "out"), *PUBLISH, "--name", "r1") == 0
    data = load(root / "pipelines/plot-heights/runs/r1.yaml")
    assert data["inputs"][0]["locations"] == [f"repo:{INPUT}"]
    assert "reproduced" not in data


def test_generated_by_follows_an_output_into_the_next_workflow(project: Path, tmp_path: Path):
    down = project / "pipelines" / "summary"
    (down / "jobs").mkdir(parents=True)
    (down / "workflow.cwl").write_text(
        "cwlVersion: v1.2\nclass: Workflow\ninputs: {tallies: File}\n"
        "outputs: {share: {type: File, outputSource: divide/share}}\n"
        "steps: {divide: {run: tools/divide.cwl, in: {tallies: tallies}, out: [share]}}\n")
    (down / "jobs" / "j.yml").write_text("tallies: {class: File, path: ../../../shared/tables/tallies.tsv}\n")
    made = tmp_path / "summary-out"
    made.mkdir()
    (made / "share.txt").write_text("0.18\n")
    printed = tmp_path / "summary.json"
    printed.write_text(json.dumps({"share": {"class": "File", "path": str(made / "share.txt")}}))
    assert record(project, printed, "--publish", "share=shared/tables/share.txt", "--name", "s1",
                  pipeline="summary", job="pipelines/summary/jobs/j.yml") == 0
    data = load(down / "runs" / "s1.yaml")
    [tallies] = data["inputs"]
    assert tallies["generated_by"] == "plot-heights/2026-12-14-a"
    assert tallies["locations"] == ["repo:shared/tables/tallies.tsv"]
    assert "containers" not in data and "parameters" not in data
    assert not list(schema("run-record.schema.json").iter_errors(data))


def test_an_output_with_no_location_is_refused_and_nothing_is_published(tmp_path: Path, capsys):
    root = make_project(tmp_path)
    first = printed_run(tmp_path, "out")
    # tallies is published, but picked and chart stay outside the project.
    assert record(root, first, "--publish", "tallies=shared/tables/tallies.tsv", "--name", "r1") == 1
    err = capsys.readouterr().err
    assert "error:" in err and "outside the project" in err and "--publish" in err
    assert not (root / "shared").exists()                     # validated before anything was copied
    assert not (root / "pipelines/plot-heights/runs").exists()


def test_publish_never_overwrites_other_bytes_without_force(tmp_path: Path, capsys):
    root = make_project(tmp_path)
    first = printed_run(tmp_path, "out")
    mine = root / "shared/tables/picked.csv"
    mine.parent.mkdir(parents=True)
    mine.write_text("plot,plant\nmine,1\n")
    assert record(root, first, *PUBLISH, "--name", "r1") == 1
    err = capsys.readouterr().err
    assert "error: --publish picked: shared/tables/picked.csv exists with other bytes" in err
    assert "--force" in err
    assert mine.read_text() == "plot,plant\nmine,1\n"
    assert not (root / "shared/tables/tallies.tsv").exists()          # nothing copied, nothing recorded
    assert not (root / "pipelines/plot-heights/runs").exists()
    # The same bytes are left alone, with no error.
    shutil.copyfile(FIXTURES / "run/picked.csv", mine)
    before = mine.stat().st_mtime_ns
    assert record(root, first, *PUBLISH, "--name", "r1") == 0
    assert mine.stat().st_mtime_ns == before
    # --force replaces other bytes.
    mine.write_text("plot,plant\nmine,1\n")
    assert record(root, first, *PUBLISH, "--name", "r1", "--force") == 0
    assert rr.sha256_file(mine) == rr.sha256_file(FIXTURES / "run/picked.csv")


def test_an_input_outside_the_project_is_refused(tmp_path: Path, capsys):
    root = make_project(tmp_path)
    elsewhere = tmp_path / "elsewhere.tsv"
    elsewhere.write_text(MEASUREMENTS)
    job = root / "pipelines/plot-heights/jobs/outside.yml"
    job.write_text(f"measurements: {{class: File, path: {elsewhere}}}\ncutoff: 30.0\n")
    assert record(root, printed_run(tmp_path, "out"), *PUBLISH, job="pipelines/plot-heights/jobs/outside.yml") == 1
    assert "input 'measurements'" in capsys.readouterr().err


def test_a_storage_root_places_a_file_outside_the_project(tmp_path: Path, monkeypatch):
    root = make_project(tmp_path)
    (root / "pipelines/roots.yaml").write_text(
        "roots:\n  lab-store:\n    description: Lab storage.\n    access: Ask the lab.\n")
    monkeypatch.setenv("SANITISM_ROOT_LAB_STORE", str(tmp_path))
    assert record(root, printed_run(tmp_path, "out"), "--name", "r1") == 0
    data = load(root / "pipelines/plot-heights/runs/r1.yaml")
    assert data["outputs"][2]["locations"] == ["lab-store:out/tallies.tsv"]


def test_an_existing_record_needs_force(project: Path, tmp_path: Path, capsys):
    again = printed_run(tmp_path, "again")
    assert record(project, again, "--name", "2026-12-14-a", *PUBLISH) == 1
    assert "--force" in capsys.readouterr().err
    assert record(project, again, "--name", "2026-12-14-a", *PUBLISH, "--force") == 0
    assert "reproduced" not in load(project / RECORD)


def test_without_a_name_the_run_is_today_and_the_first_free_letter(tmp_path: Path):
    root = make_project(tmp_path)
    first = printed_run(tmp_path, "out")
    assert record(root, first, *PUBLISH) == 0
    assert record(root, first, *PUBLISH) == 0
    today = dt.date.today().isoformat()
    names = sorted(p.name for p in (root / "pipelines/plot-heights/runs").iterdir())
    assert names == [f"{today}-a.yaml", f"{today}-b.yaml"]


def test_without_a_runner_version_the_runner_is_asked(tmp_path: Path, capsys):
    root = make_project(tmp_path)
    assert main(["runs", "record", "plot-heights", "--job", JOB,
                 "--outputs", str(printed_run(tmp_path, "out")), *PUBLISH, "--root", str(root),
                 "--runner", "no-such-runner-here"]) == 1
    assert "--runner-version" in capsys.readouterr().err


@pytest.mark.skipif(not HAS_GIT, reason="git is the reference for code_version")
def test_code_version_is_the_git_tree_and_ignores_jobs_and_runs(tmp_path: Path):
    root = make_project(tmp_path)
    pipeline = root / "pipelines/plot-heights"

    def git_tree() -> str:
        ref = tmp_path / "ref"
        shutil.rmtree(ref, ignore_errors=True)
        ref.mkdir()
        shutil.copy2(pipeline / "workflow.cwl", ref)
        for part in ("tools", "scripts"):
            shutil.copytree(pipeline / part, ref / part,
                            ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
        git(ref, "init", "-q")
        git(ref, "add", "-A")
        return git(ref, "write-tree")

    assert rr.code_version(pipeline) == CODE_VERSION == git_tree()
    (pipeline / "runs").mkdir()
    (pipeline / "runs/x.yaml").write_text("run: x\n")
    (pipeline / "jobs/other.yml").write_text("seed: 1\n")
    (pipeline / "scripts/__pycache__").mkdir()
    (pipeline / "scripts/__pycache__/tally.cpython-313.pyc").write_bytes(b"\0")
    (pipeline / "scripts/.DS_Store").write_bytes(b"\0")
    assert rr.code_version(pipeline) == CODE_VERSION

    # A change to a script, an executable bit and a nested folder move it; git agrees.
    (pipeline / "scripts/tally.py").write_text("print('changed')\n")
    (pipeline / "scripts/run.sh").write_text("#!/bin/sh\n")
    (pipeline / "scripts/run.sh").chmod(0o755)
    (pipeline / "tools/nested").mkdir()
    (pipeline / "tools/nested/a.cwl").write_text("class: CommandLineTool\n")
    mine = rr.code_version(pipeline)
    assert mine != CODE_VERSION
    assert mine == git_tree()


def test_cwl_graph_reads_map_and_list_forms():
    document = yaml.safe_load("""
class: Workflow
steps:
  - id: "#main/align"
    run: tools/align.cwl
    scatter: reads
    in:
      - {id: reads, source: "#main/reads"}
      - {id: ref, source: [reference, index]}
    out: [bam]
  - id: merge
    run: {class: CommandLineTool, id: merge-tool}
    in: {bams: {source: align/bam}, label: {default: x}}
    out: [merged]
inputs:
  - {id: reads, type: {type: array, items: File}}
  - {id: reference, type: "File?"}
  - {id: index, type: ["null", File]}
outputs:
  - {id: merged, outputSource: [merge/merged]}
  - {id: echo, outputSource: reference}
""")
    g = cwl.graph(document)
    assert [n["id"] for n in g["nodes"]] == [
        "step:align", "step:merge", "in:reads", "in:reference", "in:index", "out:merged", "out:echo"]
    nodes = {n["id"]: n for n in g["nodes"]}
    assert nodes["step:align"] == {"id": "step:align", "kind": "step", "label": "align",
                                   "run": "tools/align.cwl", "scatter": True}
    assert nodes["step:merge"]["run"] == "merge-tool"
    assert [nodes[i]["type"] for i in ("in:reads", "in:reference", "in:index")] == ["File[]", "File?", "File?"]
    assert g["edges"] == sorted([
        ["in:reads", "step:align"], ["in:reference", "step:align"], ["in:index", "step:align"],
        ["step:align", "step:merge"], ["step:merge", "out:merged"], ["in:reference", "out:echo"]])
    assert cwl.graph({"class": "CommandLineTool"}) is None


def test_containers_come_from_the_workflow_and_its_tools(tmp_path: Path):
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/a.cwl").write_text(
        "class: CommandLineTool\nrequirements: [{class: DockerRequirement, dockerPull: 'b:1'}]\n")
    (tmp_path / "w.cwl").write_text(
        "class: Workflow\nhints: {DockerRequirement: {dockerPull: 'a:2'}}\n"
        "steps: {s: {run: tools/a.cwl}, t: {run: tools/a.cwl}, "
        "u: {run: {class: CommandLineTool, hints: {DockerRequirement: {dockerPull: 'b:1'}}}}}\n")
    assert cwl.containers(tmp_path / "w.cwl") == ["a:2", "b:1"]


# ── accounts mint ────────────────────────────────────────────────────────────

def test_mint_writes_minted_copies_and_one_handle_per_record(project: Path, capsys):
    before = (project / ACCOUNT).read_text()
    assert main(["accounts", "mint", "--root", str(project)]) == 0
    assert "(23 ids)" in capsys.readouterr().out
    minted = load(project / f".sanitism/accounts/{H}.dapper.yaml")
    handles = json.loads((project / ".sanitism/accounts/handles.json").read_text())
    assert (project / ACCOUNT).read_text() == before                 # draft ids stay in the account
    ids = {r["id"] for group in minted.values() if isinstance(group, list) for r in group if "id" in r}
    assert len(ids) == 23 and all(i.startswith("dapper:") for i in ids)
    assert len(handles) == 23 and set(handles.values()) == ids
    # The account's handle is its path; its draft local id is not a handle.
    assert handles[H].startswith("dapper:ScientificAccount.")
    assert f"{H}#account" not in handles
    assert handles[f"{H}#file-workflow"].startswith("dapper:File.")
    assert not dp.verify(minted)
    # Minting is a function of the account: again, the same ids.
    assert main(["accounts", "mint", "--root", str(project)]) == 0
    assert json.loads((project / ".sanitism/accounts/handles.json").read_text()) == handles


def test_mint_refuses_a_record_without_a_draft_id(project: Path, capsys):
    edit_account(project, "id: urn:draft:prop-total", "id: dapper:Proposition.abc")
    assert main(["accounts", "mint", "--root", str(project)]) == 1
    assert "draft ids" in capsys.readouterr().err


def test_collections_are_not_read(project: Path, capsys):
    (project / "accounts/collections").mkdir()
    (project / "accounts/collections/paper.yaml").write_text("account_collections: [{id: x}]\n")
    assert main(["accounts", "mint", "--root", str(project)]) == 0
    assert "collections" not in capsys.readouterr().out


# ── accounts lint ────────────────────────────────────────────────────────────

def test_lint_passes_on_the_study(project: Path, capsys):
    assert main(["accounts", "lint", "--root", str(project)]) == 0
    out = capsys.readouterr().out
    assert "PASS: 1 account(s), 0 error(s)" in out
    assert "3 value locator(s)" in out and "4 file(s) against run records" in out
    # A warning from DAPPER is shown by handle, never by minted id, and does not fail lint.
    assert f"warning: [DAPPER] {H}#record" in out
    assert "dapper:Activity" not in out


def test_lint_a_repo_location_with_other_bytes(project: Path, capsys):
    (project / "shared/figures/heights/chart.svg").write_text("<svg/>\n")
    assert main(["accounts", "lint", "--root", str(project)]) == 1
    out = capsys.readouterr().out
    assert f"error: {H}#file-chart: repo:shared/figures/heights/chart.svg has sha256" in out


def test_lint_a_missing_repo_file_and_a_locator_it_cannot_check(project: Path, capsys):
    (project / "shared/tables/tallies.tsv").unlink()
    assert main(["accounts", "lint", "--root", str(project)]) == 1
    out = capsys.readouterr().out
    assert "repo:shared/tables/tallies.tsv does not exist" in out
    assert f"not checked: {H}#loc-short: the bytes of" in out


def test_lint_a_broken_value_locator(project: Path, capsys):
    edit_account(project, "byte_start: 19", "byte_start: 18")
    assert main(["accounts", "lint", "--root", str(project)]) == 1
    out = capsys.readouterr().out
    assert f"error: {H}#loc-short: bytes 18..20 hold" in out
    assert "not '14'" in out


def test_lint_a_duplicated_score_name(project: Path, capsys):
    edit_account(project, "name: plants_short", "name: plants_total")
    assert main(["accounts", "lint", "--root", str(project)]) == 1
    out = capsys.readouterr().out
    assert "score name 'plants_total' is used by 2 claims" in out
    # Export refuses it too.
    assert main(["accounts", "export", "--root", str(project)]) == 1
    assert "plants_total" in capsys.readouterr().err
    assert not (project / "shared/evidence.json").exists()


def test_lint_a_file_no_run_record_lists(project: Path, capsys):
    chart_sha = rr.sha256_file(FIXTURES / "run/chart.svg")
    edit_account(project, chart_sha, "a" * 64)
    assert main(["accounts", "lint", "--root", str(project)]) == 1
    out = capsys.readouterr().out
    assert f"{H}#file-chart: {H}#run wrote it, but no run record" in out


def test_lint_reads_run_records_only_for_runs(project: Path, capsys):
    # The authoring activity names no pipeline, so what it used need not be in a run record.
    edit_account(project, "was_generated_by_edges:", (
        "- subject: urn:draft:record\n  predicate: prov:used\n  object: urn:draft:file-tallies\n"
        "was_generated_by_edges:"))
    assert main(["accounts", "lint", "--root", str(project)]) == 0
    assert "declares no inputs" not in capsys.readouterr().out


def test_a_broken_roots_file_is_an_error_not_a_traceback(project: Path, capsys):
    (project / "pipelines/roots.yaml").write_text("roots: [unclosed\n")
    assert main(["accounts", "export", "--root", str(project)]) == 1
    assert "error: pipelines/roots.yaml is not valid YAML" in capsys.readouterr().err


# ── accounts export ──────────────────────────────────────────────────────────

@pytest.mark.skipif(not HAS_GIT, reason="git is needed to tell local: from repo:")
def test_export_writes_the_evidence_file(project: Path, capsys):
    assert main(["accounts", "export", "--root", str(project)]) == 0
    path = project / "shared/evidence.json"
    text = path.read_text(encoding="utf-8")
    data = json.loads(text)
    assert not list(schema("evidence.schema.json").iter_errors(data))
    assert text == json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    assert str(project) not in text and str(Path.home()) not in text
    assert data["evidence"] == 1 and data["dapper"] == dp.version()
    assert data["variables"] == {
        "plants_short": f"{H}#claim-short",
        "plants_tall": f"{H}#claim-tall",
        "plants_total": f"{H}#claim-total",
    }
    assert sorted(data["files_by_sha256"].values()) == sorted(
        f"{H}#file-{n}" for n in ("chart", "measurements", "picked", "tallies", "workflow"))
    objects = data["objects"]
    # One object per record, one handle per object: the account once, by its path.
    assert len(objects) == 23
    assert [h for h, o in objects.items() if o["kind"] == "account"] == [H]
    assert f"{H}#account" not in objects
    assert len({o["id"] for o in objects.values()}) == 23
    account = objects[H]
    assert len(account["claims"]) == 4

    claim = objects[f"{H}#claim-short"]
    assert claim["account"] == H
    [score] = claim["scores"]
    assert score["value"] == 14 and score["located"] == [{
        "file": f"{H}#file-tallies", "selector": "cell=2,2", "text": "14", "byte_start": 19, "byte_length": 2}]
    assert objects[f"{H}#claim-mixed"]["statement"].startswith("Tall and short plants")

    measurements = objects[f"{H}#file-measurements"]
    assert measurements["locations"] == [f"local:{INPUT}"] and measurements["committed"] is False
    assert measurements["used_by"] == [{"run": f"{H}#run", "port": "measurements"}]
    tallies = objects[f"{H}#file-tallies"]
    assert tallies["committed"] is True
    assert tallies["generated_by"] == {"run": f"{H}#run", "port": "tallies"}

    run = objects[f"{H}#run"]
    assert run["kind"] == "run" and run["record"] == RECORD and run["run"] == "plot-heights/2026-12-14-a"
    assert run["reproduced"] == {"runs": 2, "identical": True}
    assert [o["port"] for o in run["outputs"]] == ["chart", "picked", "tallies"]
    assert run["pipeline"] == f"{H}#pipe"

    pipe = objects[f"{H}#pipe"]
    assert pipe["language"] == "CWL" and pipe["definition"] == f"{H}#file-workflow"
    assert [n["id"] for n in pipe["graph"]["nodes"]] == [
        "in:measurements", "in:cutoff", "in:sample_size", "in:seed",
        "out:tallies", "out:picked", "out:chart",
        "step:label", "step:tally", "step:pick", "step:draw"]
    assert pipe["graph"]["edges"] == [
        ["in:cutoff", "step:draw"], ["in:cutoff", "step:label"], ["in:measurements", "step:label"],
        ["in:sample_size", "step:pick"], ["in:seed", "step:pick"],
        ["step:draw", "out:chart"], ["step:label", "step:pick"], ["step:label", "step:tally"],
        ["step:pick", "out:picked"], ["step:pick", "step:draw"], ["step:tally", "out:tallies"]]
    assert objects[f"{H}#loc-short"] == {"kind": "value-locator", "id": objects[f"{H}#loc-short"]["id"]}
    assert objects[f"{H}#prop-short"]["label"].startswith("Most plants")


def test_export_and_mint_agree_on_handles(project: Path):
    assert main(["accounts", "mint", "--root", str(project)]) == 0
    assert main(["accounts", "export", "--root", str(project)]) == 0
    handles = json.loads((project / ".sanitism/accounts/handles.json").read_text())
    objects = json.loads((project / "shared/evidence.json").read_text())["objects"]
    assert handles == {h: o["id"] for h, o in objects.items()}


def test_export_is_deterministic_and_check_says_when_it_is_stale(project: Path, tmp_path: Path, capsys):
    out = project / "shared/evidence.json"
    assert main(["accounts", "export", "--root", str(project), "--check"]) == 1     # nothing there yet
    assert not out.exists()
    assert main(["accounts", "export", "--root", str(project)]) == 0
    first = out.read_bytes()
    assert main(["accounts", "export", "--root", str(project)]) == 0
    assert out.read_bytes() == first
    assert main(["accounts", "export", "--root", str(project), "--check"]) == 0
    # The same commit elsewhere gives the same bytes.
    clone = tmp_path / "clone"
    clone.mkdir()
    shutil.copytree(project, clone / "study")
    assert main(["accounts", "export", "--root", str(clone / "study"), "--out", str(tmp_path / "e.json")]) == 0
    assert (tmp_path / "e.json").read_bytes() == first

    edit_account(project, "description: Plants per height class.", "description: Plants per class.")
    capsys.readouterr()
    assert main(["accounts", "export", "--root", str(project), "--check"]) == 1
    assert "differs" in capsys.readouterr().err
    assert out.read_bytes() == first                                              # --check writes nothing


# ── without DAPPER ───────────────────────────────────────────────────────────

@pytest.fixture
def no_dapper(monkeypatch):
    """DAPPER as if it were not installed; the caches are cleared on both sides."""
    calls = []

    def clear():
        for fn in (dp.module, dp._identity, dp._linter):
            fn.cache_clear()

    clear()
    monkeypatch.setattr(dp, "MODULE", "sanitism_test_no_such_dapper")
    real = dp.module

    def counting():
        calls.append(1)
        return real()

    monkeypatch.setattr(dp, "module", counting)
    yield calls
    monkeypatch.undo()
    clear()


def test_without_dapper_accounts_stop_with_the_dependency_line(tmp_path: Path, no_dapper, capsys):
    root = make_project(tmp_path)
    # runs record does not need DAPPER, and does not look for it.
    assert record(root, printed_run(tmp_path, "out"), *PUBLISH, "--name", "r1") == 0
    assert no_dapper == []
    for command in (["mint"], ["lint"], ["export"], ["export", "--check"]):
        capsys.readouterr()
        assert main(["accounts", *command, "--root", str(root)]) == 1
        err = capsys.readouterr().err
        assert "error: DAPPER is not installed" in err
        assert dp.DEPENDENCY in err and "pyproject.toml" in err
    assert no_dapper
    assert not (root / ".sanitism").exists() and not (root / "shared/evidence.json").exists()


def test_the_unrelated_pypi_dapper_is_refused(monkeypatch):
    dp.module.cache_clear()
    monkeypatch.setitem(sys.modules, "dapper", types.ModuleType("dapper"))
    try:
        with pytest.raises(dp.DapperMissing, match="PyPI package named `dapper` is another project"):
            dp.module()
    finally:
        dp.module.cache_clear()


def test_importing_the_cli_does_not_import_dapper():
    code = ("import sys, sanitism.cli as c; c.build_parser(); "
            "print(any(m in sys.modules for m in ('dapper', 'sanitism.dapper')))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "False"


def test_new_projects_ignore_the_build_folder():
    from sanitism import project as pj

    assert ".sanitism/" in pj.root_files(pj.Answers("x", "X"), "manuscript", "kickoff")[".gitignore"]
