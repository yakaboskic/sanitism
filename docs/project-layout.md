# Folders

| Folder | Holds | Written by |
|---|---|---|
| `data/` | small inputs | you |
| `pipelines/<name>/` | one analysis: steps, scripts, settings | your agent |
| `pipelines/<name>/runs/` | records of its runs | generated |
| `accounts/` | your claims | you and your agent |
| `shared/` | the numbers, tables and figures that papers and talks quote | your agent |
| `shared/evidence.json` | the claims and runs, for the paper to read | generated |
| `docs/` | papers and proposals | you and your agent |
| `present/` | talks and posts | you and your agent |
| `work/`, `docs/out/`, `site/` | run outputs and builds, not in git | generated |

`init` makes `docs/`, `present/` and `shared/`. The others appear with your first analysis.

## Good to know

- Never edit a generated file. Change what it is made from.
- Run `uv sync` and `uv add` at the root. Inside `docs/` or `present/` they remove the other side's
  packages.
- Papers belong to document-sanity (`--root docs`), talks to presentation-sanity (`--root present`).
- A number has one home. If both sides need it, it goes in `shared/manifest.yaml`.
