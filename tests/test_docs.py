"""The documentation: it builds, it names every command, and its tutorial works."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from sanitism import cli

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
if not DOCS.is_dir():
    pytest.skip("the documentation isn't in the sdist", allow_module_level=True)
sys.path.insert(0, str(ROOT / "scripts"))
import build_docs  # noqa: E402


def test_the_site_builds(tmp_path):
    pages = build_docs.build(tmp_path / "out")
    out = tmp_path / "out"
    index = (out / "llms.txt").read_text()
    for p in pages:
        assert (out / "docs" / p.out).is_file() and (out / "docs" / p.file).is_file()
        assert f"/docs/{p.file})" in index
    # every link of the built site, the landing page's included
    for f in [out / "index.html", *(out / "docs").glob("*.html")]:
        for link in re.findall(r'(?:href|src)="([^"#][^"]*)"', f.read_text()):
            if not build_docs.EXTERNAL.match(link) and link != "/":
                target = f.parent / link.split("#")[0]
                assert target.is_file() or (target / "index.html").is_file(), f"{f.name}: {link}"


@pytest.mark.parametrize("text, says", [
    ("[a](nowhere.md)", "nowhere.md"), ("[a](#nothing)", "#nothing"),
    ("![a](../site/shots/none.jpg)", "none.jpg")])
def test_a_link_that_leads_nowhere_stops_the_build(tmp_path, text, says):
    (tmp_path / "nav.yaml").write_text("- {section: S, pages: [{file: index.md, title: T, about: A.}]}\n")
    (tmp_path / "index.md").write_text(f"# T\n\n{text}\n")
    with pytest.raises(build_docs.DocsError, match=re.escape(says)):
        build_docs.build(tmp_path / "out", docs=tmp_path)


def test_a_page_that_is_not_listed_stops_the_build(tmp_path):
    (tmp_path / "nav.yaml").write_text("- {section: S, pages: [{file: index.md, title: T, about: A.}]}\n")
    (tmp_path / "index.md").write_text("# T\n")
    (tmp_path / "extra.md").write_text("# E\n")
    with pytest.raises(build_docs.DocsError, match="extra.md"):
        build_docs.load(tmp_path)


def _commands(parser, name="sanitism"):
    subs = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if not subs:
        yield name, {o for a in parser._actions for o in a.option_strings if o.startswith("--")}
    for s in subs:
        for k, v in s.choices.items():
            yield from _commands(v, f"{name} {k}")


def test_the_commands_page_has_every_command_and_option():
    page = (DOCS / "commands.md").read_text()
    sections = dict(re.findall(r"^## (sanitism [^\n]+)\n(.*?)(?=^## |\Z)", page, re.S | re.M))
    real = dict(_commands(cli.build_parser()))
    assert set(sections) == set(real)
    for name, options in real.items():
        named = set(re.findall(r"--[a-z][a-z-]*", sections[name]))
        assert options - {"--help", "--root"} <= named, name
        if name != "sanitism init":
            assert "--root" in options


def test_the_tutorial_works_as_written(tmp_path, monkeypatch, capsys):
    """Its files, its run (without the containers), its record, its account."""
    text = (DOCS / "trace-a-number.md").read_text()
    for path, content in build_docs.titled_blocks(text).items():
        f = tmp_path / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content)
    for side in ("docs", "present"):
        (tmp_path / side).mkdir(exist_ok=True)
    (tmp_path / "Makefile").write_text("")
    work, scripts = tmp_path / "work", tmp_path / "pipelines/plot-heights/scripts"
    work.mkdir()
    subprocess.run([sys.executable, scripts / "label.py", tmp_path / "data/heights.csv", "--cutoff", "30.0"],
                   cwd=work, check=True)
    subprocess.run([sys.executable, scripts / "tally.py", "labelled.csv"], cwd=work, check=True)
    (work / "first.json").write_text(json.dumps(
        {"tallies": {"class": "File", "path": str(work / "tallies.csv")}}))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["runs", "record", "plot-heights", "--job", "pipelines/plot-heights/jobs/all.yml",
                     "--outputs", "work/first.json", "--runner-version", "9.6.0",
                     "--publish", "tallies=shared/tables/tallies.csv"]) == 0
    assert cli.main(["accounts", "lint"]) == 0, capsys.readouterr()
    assert cli.main(["accounts", "export"]) == 0
    evidence = json.loads((tmp_path / "shared/evidence.json").read_text())
    assert evidence["variables"] == {"plants_tall": "growth/heights#claim-tall",
                                     "plants_total": "growth/heights#claim-total"}
    # the code version and the run are the ones the account states
    run = evidence["objects"]["growth/heights#run"]
    record = yaml.safe_load((tmp_path / run["record"]).read_text())
    assert run["code_version"] == record["code_version"]
    assert record["code_version"][:12] in text.split("## 4.")[1].split("## 5.")[0]
