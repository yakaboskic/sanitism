"""The documentation: it builds, it names every command, and the example is right."""
import argparse
import json
import re
import shutil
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


def test_the_example_is_right(tmp_path, monkeypatch, capsys):
    """The skill's example: what its pipeline wrote (kept in tests/data) gives a valid record and account."""
    shutil.copytree(ROOT / "src/sanitism/skill/example", tmp_path, dirs_exist_ok=True)
    (tmp_path / "present").mkdir()
    (tmp_path / "Makefile").write_text("")
    work, kept = tmp_path / "work", ROOT / "tests/data/light-height"
    work.mkdir()
    outputs = {"comparison": (kept / "light_comparison.csv", "shared/tables/light_comparison.csv"),
               "groups": (kept / "light_groups.csv", "shared/tables/light_groups.csv"),
               "figure": (ROOT / "site/figures/seedlings.png", "shared/figures/height_by_light/height_by_light.png")}
    listed, publish = {}, []
    for port, (source, target) in outputs.items():
        copy = shutil.copy(source, work / Path(target).name)
        listed[port] = {"class": "File", "path": str(copy)}
        publish += ["--publish", f"{port}={target}"]
    (work / "first.json").write_text(json.dumps(listed))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["runs", "record", "light-height", "--job", "pipelines/light-height/jobs/all.yml",
                     "--outputs", "work/first.json", "--runner-version", "9.6.0", *publish]) == 0
    assert cli.main(["accounts", "lint"]) == 0, capsys.readouterr()
    assert cli.main(["accounts", "export"]) == 0
    evidence = json.loads((tmp_path / "shared/evidence.json").read_text())
    declared = yaml.safe_load((tmp_path / "shared/manifest.yaml").read_text())["variables"]
    assert set(evidence["variables"]) == set(declared)
    claim = evidence["objects"]["growth/blue-light#claim-taller"]
    assert {s["name"]: s["value"] for s in claim["scores"]} == {k: v["value"] for k, v in declared.items()}
    assert claim["scope"] and evidence["objects"]["growth/blue-light"]["assumptions"]
    # the account states the code version that the record computed
    run = evidence["objects"]["growth/blue-light#run"]
    assert run["code_version"] == yaml.safe_load((tmp_path / run["record"]).read_text())["code_version"]


def test_phones_get_the_tall_pictures(tmp_path):
    build_docs.build(tmp_path / "out")
    page = (tmp_path / "out/docs/index.html").read_text()
    assert '<source media="(max-width: 640px)" srcset="../figures/story-tall.svg"><img src="../figures/story.svg"' in page
    # The landing page is written by hand: no drawing may be left without its tall one.
    landing = (tmp_path / "out/index.html").read_text()
    for tall in (ROOT / "site/figures").glob("*-tall.svg"):
        wide = tall.name.replace("-tall", "")
        assert landing.count(f'src="figures/{wide}"') == landing.count(f'srcset="figures/{tall.name}"')
