# sanitism

Built for autists to communicate their work, sanely.

A lot of research communication is bookkeeping. We do it for you, so you can
focus on the storytelling. Your AI agent writes the pipelines that produce your
results and records each claim with its scope and evidence. You place the claims
in your papers and talks.

![Data becomes a pipeline, the pipeline supports a claim, and the claim goes into the story.](site/figures/story.svg)

```bash
uvx sanitism init my-project --git
```

Then put your data in `data/`, open your agent there and ask it a question:
[Getting started](https://sanitism.dev/docs/getting-started.html).

This repository holds three things: the `sanitism` package (`src/sanitism/`),
the documentation (`docs/`, Markdown) and the landing page at
[sanitism.dev](https://sanitism.dev) (`site/`).

## `uvx sanitism init`

```bash
uvx sanitism init my-project
```

One repository for a piece of work and everything written about it:

```
my-project/
├── docs/        papers and proposals       (document-sanity)
├── present/     slide decks and blog posts (presentation-sanity)
├── shared/      manifest.yaml, figures/, tables/: what both sides quote
├── pyproject.toml   a uv workspace: one environment, one lock
├── Makefile         install, check, site, shortcuts into each side
├── README.md  AGENTS.md
└── .claude/skills/  .agents/skills/    the agent skills: sanitism and both tools
```

`init` is not a third template. It runs `document-sanity init` into `docs/`
and `presentation-sanity init` into `present/`, each from the snapshot and
with the version pin of the tool installed next to it, then adds the root
layer above. Every starter manifest gets an `imports:` block pointing at
`shared/`, so a number declared in `shared/manifest.yaml` is `{{name}}` in the
paper and `<DataValue var="name" />` in the deck, with one provenance record
behind both ([how imports work](https://github.com/yakaboskic/document-sanity/blob/main/docs/imports.md)).

The repository root is deliberately not a project of either tool: each tool
finds its own root by walking up, so its commands run inside `docs/` or
`present/`, or from the root with `--root`.

`uvx sanitism@latest update` brings an existing joint project up to the
newest releases: it runs each tool's own `update` in its folder (the version
pin, the agent skill at the root, the files `present/shared/` lacks) and
re-resolves the one `uv.lock`. Each tool has the same command for a project
of its own: `uvx document-sanity@latest update`,
`uvx presentation-sanity@latest update`.

### The tools

- [document-sanity](https://github.com/yakaboskic/document-sanity) ([releases](https://github.com/yakaboskic/document-sanity/releases))
- [presentation-sanity](https://github.com/yakaboskic/presentation-sanity) ([releases](https://github.com/yakaboskic/presentation-sanity/releases))

`sanitism pages init` writes the one GitHub Pages workflow a joint repository
needs (each tool's own `pages init` writes a workflow inside its folder, where
GitHub never runs it). It calls `make site`, which builds `docs/` to
`site/docs/` and `present/` to `site/present/`.

### Accounts, run records and the evidence file

A number in the paper can be traced to the run that made it. A few commands
do the bookkeeping:

```bash
uvx sanitism accounts install   # pin DAPPER in pyproject.toml (group `accounts`), uv sync
sanitism runs record PIPELINE --job JOB --outputs OUTPUTS.json   # after a run: pipelines/PIPELINE/runs/<run>.yaml
uv run --with sanitism sanitism accounts mint     # minted DAPPER ids, in .sanitism/accounts/
uv run --with sanitism sanitism accounts lint     # check every account under accounts/
uv run --with sanitism sanitism accounts export   # shared/evidence.json, which document-sanity reads
```

`runs record` does not run the workflow. It reads what the CWL runner printed,
hashes every file, and says where its bytes are. The `accounts` commands need
DAPPER at one release, which `accounts install` pins in the project, so they
run in the project's environment (`uv run --with sanitism`), not with `uvx`.
`make evidence` lints and exports. The formats and every flag are in
[docs/accounts-and-evidence.md](docs/accounts-and-evidence.md).

### Working on the package

```bash
uv sync && uv run pytest
uv run sanitism init /tmp/try --yes
```

`src/sanitism/overlay/` holds the root files as templates (`@@NAME@@` is
filled in by `project.py`). The tests run both tools' real `init`, so they
need the releases this package depends on (document-sanity 0.4, the first
that reads an evidence file, and presentation-sanity 0.5, the first that
reads `imports:`).

### Releasing the package

Bump `version` in `pyproject.toml` and `__version__` in
`src/sanitism/__init__.py`, `uv lock`, push, then tag and publish a GitHub
release (`vX.Y.Z`). [`release.yml`](.github/workflows/release.yml) tests,
builds, starts a project from the wheel and uploads to PyPI through trusted
publishing. That needs a one-time setup on pypi.org: a trusted publisher for
project `sanitism`, repository `yakaboskic/sanitism`, workflow `release.yml`,
environment `pypi`.

## The website

`scripts/build_docs.py` puts the landing page (`site/`) and the documentation
(`docs/*.md`) together in `_site/`. Look at it before you push:

```bash
uv run python scripts/build_docs.py --serve    # http://127.0.0.1:8000
```

Every page leads with a picture and what to ask the agent. Keep them short;
details belong in the reference pages. To add a page, write `docs/<page>.md` and list it in `docs/nav.yaml`. Link to
other pages as `page.md#heading`, which works on GitHub as well; a link that
leads nowhere stops the build. Each page is also published as Markdown, with
`/llms.txt` and `/llms-full.txt`, for agents. A picture
`NAME-tall` next to `NAME` is used on phones, without a mention in the page.
The example that the docs
and the agent skill use is `src/sanitism/skill/example/`; a test records and
checks it.

[`.github/workflows/pages.yml`](.github/workflows/pages.yml) builds and
publishes it on every push to `main`. The custom domain is set in the repo's Pages settings, so no `CNAME`
file is needed.

## Sources for the visuals

Everything on the page that isn't a screenshot is generated from a source in
this repo. Edit the source, then re-export:

| Output in `site/` | Source | How to rebuild |
|---|---|---|
| `figures/`: `story`, `pipeline`, `claim`, `share`, `copies`, `source`, `data`, `change`, each with a `-tall` drawing for phones | `figures/draw.py` | `python3 figures/draw.py` |
| `shots/review-page-tall.jpg`, for phones | `shots/review-page.jpg` | its evidence panel, cropped |
| `figures/seedlings.png`, `shots/review-page.jpg`, `shots/slide.jpg` | the example project, done by an agent from made-up data | its pipeline; the pages it built, in a browser |
| `figures/*-pipeline.svg`, `figures/two-ways-in.svg` (the tools' READMEs show them) | `figures/*.drawio` | open in draw.io, or `draw.io -x -f svg -b 16 -o site/figures/NAME.svg figures/NAME.drawio` |
| `media/one-number.mp4` and `-poster.jpg` (no longer on the page) | `media/scenes/one_number.py` (manim, no LaTeX needed) | see below |
| the other `shots/*.jpg` (the tools' READMEs show them) | the live demos and the template repo on GitHub | headless Chrome at 2x, cropped and saved as JPEG |

The figures use only system fonts (Georgia, Menlo), so they render the same
on this page and in a GitHub README.

Rendering the video (any environment with manim and ffmpeg):

```bash
manim -qh --fps 30 media/scenes/one_number.py OneNumber
ffmpeg -i media/videos/one_number/1080p30/OneNumber.mp4 -c:v libx264 -crf 25 -preset slow \
  -pix_fmt yuv420p -movflags +faststart -an site/media/one-number.mp4
ffmpeg -ss 6.6 -i media/videos/one_number/1080p30/OneNumber.mp4 -frames:v 1 -q:v 3 \
  site/media/one-number-poster.jpg
```
