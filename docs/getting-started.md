# Getting started

From an empty folder to a paper that builds.

## What you need

- [uv](https://docs.astral.sh/uv/), which installs Python and the tools.
- Node, for the talks in `present/`.
- TeX (`pdflatex`, `bibtex`), only for PDFs.
- ffmpeg, cairo, pango and LaTeX, only for manim animations.
- Docker, only to run pipelines on your own machine.

HTML and Word need uv and nothing else.

## Start a project

```bash
uvx sanitism init my-project
cd my-project
make install
```

`init` asks for a title and an author, then writes a plain folder. Add `--git` for a first commit.
`make install` creates one Python environment for the whole repository and installs the Node
packages for `present/`. Without manim's system libraries, run these two instead:

```bash
uv sync --no-default-groups
(cd present && npm install)
```

Commit the `uv.lock` this writes. It is what gives a co-author the same versions.

## Build something

```bash
make docs-html VERSION=manuscript   # docs/out/manuscript/html/index.html
make docs-word VERSION=manuscript   # docs/out/manuscript/word/main.docx
make dev TARGET=kickoff:slides      # the deck, with live reload
make check                          # everything, both sides
```

## Share one number

A number that the paper and a talk both quote is declared once, in `shared/manifest.yaml`:

```yaml
variables:
  cohort_size:
    value: 12453
    format: ","
    description: Participants after QC filtering.
    source: data/results.csv
    command: python scripts/qc.py data/raw --out data/results.csv
```

Use it by name on either side:

| In | Write |
|---|---|
| `docs/src/manuscript/docs/results.md` | `We analysed {{cohort_size}} participants.` |
| `present/presentations/kickoff/slides.md` | `<DataValue var="cohort_size" />` |

Both print 12,453, and both show the description, source and command when a reader clicks it.
Change the value once and rebuild.

Here `source` and `command` are notes that you typed. Nothing checks them. To have the number
checked against the file it came from and the run that wrote that file, continue with
[Trace a number](trace-a-number.md).

## Make it yours

1. Replace the starter text in `docs/src/manuscript/docs/`, and the title, authors and abstract in
   `docs/src/manuscript/manifest.yaml`.
2. Delete what you don't need, such as `docs/src/proposal/`.
3. Fill in "This project" at the end of the root `AGENTS.md`: what the work is, who it is for, and
   which conventions apply. Coding agents read it first.
4. Run `make check`.

Next: [Project layout](project-layout.md).
