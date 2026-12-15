# Project layout

What belongs where, and who writes it.

```
my-project/
├── data/                  small inputs that can be committed
├── pipelines/
│   ├── roots.yaml         storage outside the repository, by name
│   └── <pipeline>/
│       ├── workflow.cwl   the steps
│       ├── tools/         one CWL file per step
│       ├── scripts/       the code each step runs
│       ├── jobs/          one file per set of inputs and parameters
│       └── runs/          run records (generated)
├── accounts/
│   └── <area>/<name>.yaml what you claim, and what it rests on
├── shared/
│   ├── manifest.yaml      numbers, figures and tables both sides quote
│   ├── figures/  tables/  pipeline outputs that get printed
│   └── evidence.json      generated from accounts/ and the run records
├── docs/                  papers and proposals (document-sanity)
├── present/               talks and posts (presentation-sanity)
├── pyproject.toml         one environment for everything, and uv.lock
├── Makefile
└── AGENTS.md              rules for coding agents
```

`sanitism init` writes `shared/`, `docs/`, `present/` and the files at the root. It does not create
`data/`, `pipelines/` or `accounts/`: add them when the project has something to put there.

## Written by hand, or generated

| Path | Who writes it | In git |
|---|---|---|
| `pipelines/<name>/` except `runs/` | you | yes |
| `pipelines/<name>/runs/*.yaml` | `sanitism runs record` | yes |
| `accounts/**/*.yaml` | you | yes |
| `shared/manifest.yaml` | you | yes |
| `shared/figures/`, `shared/tables/` | `runs record --publish`, or you | yes |
| `shared/evidence.json` | `sanitism accounts export` | yes |
| `.sanitism/` | `sanitism accounts mint` | no |
| `docs/out/`, `site/` | the build | no |

Don't edit a generated file. Change its source and run the command again.

## Rules that save trouble

- **The root is not a project of either tool.** document-sanity's root is `docs/`,
  presentation-sanity's is `present/`. Run them there, or pass `--root docs` or `--root present`.
- **There is one environment, at the root.** Run `uv sync` and `uv add` there. Inside `docs/` or
  `present/`, `uv sync` removes the other side's packages.
- **A name has one home.** A variable, figure or table declared in `shared/manifest.yaml` can't be
  declared again in a manifest that imports it; the build stops. Move the definition, don't copy it.
- **A version is a folder.** A new version of a paper is a new folder under `docs/src/`; a new
  version of a talk is a new folder under `present/presentations/`.
