# Commands

Every `sanitism` command. `--help` on any of them prints its options. The two building tools have
their own references: [document-sanity](https://github.com/yakaboskic/document-sanity#readme) and
[presentation-sanity](https://github.com/yakaboskic/presentation-sanity#readme).

`uvx sanitism …` runs the newest release without installing it. `accounts mint`, `accounts lint` and
`accounts export` need the project's environment: `uv run --with sanitism sanitism accounts …`.

Except for `init`, each takes `--root DIR`, the folder to start looking for the project from.

## sanitism init

```
sanitism init [DIR]
```

Start a project in `DIR`, or in the current folder.

| Option | |
|---|---|
| `--title`, `--author`, `--email`, `--description`, `--name` | Fill in the starters. Asked for when left out. |
| `-y`, `--yes` | Take the defaults and don't ask. |
| `--git` | Make a git repository with a first commit. |
| `--starter`, `--first` | Which starter document to keep, and the folder of the first presentation. |
| `--no-skills` | Leave the agent skills out. |
| `--force` | Replace files that exist. |

## sanitism update

```
sanitism update [--dry-run] [--shared] [--no-lock]
```

Bring `docs/` and `present/` to the newest releases of their tools. Run it as
`uvx sanitism@latest update`. `--shared` also replaces components in `present/shared/` that differ
from the template.

## sanitism pages init

```
sanitism pages init [--branch BRANCH] [--no-pdf] [--force]
```

Write the GitHub Pages workflow. The site is public, even from a private repository.

## sanitism runs record

```
sanitism runs record PIPELINE --job JOB --outputs OUTPUTS.json
```

Write a run record from a finished run. See [Every step by hand](by-hand.md#3-record-the-run).

| Option | |
|---|---|
| `--publish PORT=PATH` | Copy an output into the repository. Can be repeated. |
| `--repeat OUTPUTS.json` | Compare with another run of the same job. Can be repeated. |
| `--name RUN` | Instead of today's date and a letter. |
| `--runner`, `--runner-version`, `--batch-system` | What ran it. The version is asked of the runner when left out. |
| `--force` | Replace an existing record, or a published file with other contents. |

## sanitism accounts install

```
sanitism accounts install [--dapper VERSION] [--no-sync]
```

Pin a DAPPER release in `pyproject.toml` and install it.

## sanitism accounts lint

Check every account against the files and the run records.

## sanitism accounts export

```
sanitism accounts export [--check] [--out FILE]
```

Write `shared/evidence.json`. With `--check`, write nothing and fail when the file is out of date.

## sanitism accounts mint

```
sanitism accounts mint [--out DIR]
```

Write copies of the accounts with their permanent ids.

## Make targets

In a project made by `init`:

| Target | Does |
|---|---|
| `make install` | `uv sync`, and the Node packages of `present/` |
| `make check` | every document and every presentation |
| `make docs-html`, `docs-pdf`, `docs-word`, `docs-preview` | one document: add `VERSION=manuscript` |
| `make dev TARGET=kickoff:slides` | a deck or post with live reload |
| `make evidence` | `accounts lint`, then `accounts export` |
| `make accounts-install` | `accounts install`; add `DAPPER=<version>` for another release |
| `make site` | both sides into `site/` |
| `make clean` | remove the built `site/` folders |
