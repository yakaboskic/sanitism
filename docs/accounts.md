# Accounts

An account says what you claim, how strongly, and what each claim rests on. It is a YAML file under
`accounts/`, and the source that the paper's numbers are checked against.

Accounts follow [DAPPER](https://github.com/broadinstitute/dapper), a model for scientific claims
and their provenance. The manuscript is still written by hand; the account sits beside it.

## Set up

```bash
uvx sanitism accounts install
```

This pins one DAPPER release in the root `pyproject.toml` and installs it, together with the rest of
the environment ([without manim](getting-started.md#without-manim) if you need that). Everyone on the project
then uses the same release, which matters because another one can give the same record another id.
`sanitism update` never moves the pin. To move it yourself:

```bash
uvx sanitism accounts install --dapper <version>
```

## What is in the file

One account per file, at `accounts/<area>/<name>.yaml`. The
[tutorial](trace-a-number.md#5-say-what-you-claim) has a complete one.

| Section | Says |
|---|---|
| `files` | Each file the account mentions, with its SHA-256, size and path. |
| `pipelines`, `activities` | The pipeline, and the run of it. |
| `used_edges`, `was_generated_by_edges` | Which files the run read and wrote. `port` is the name of the workflow input or output. |
| `value_locators` | Where a number is in a file, to the byte. |
| `propositions` | A statement that could be true or false. |
| `claim_scores` | A number with its name, unit and meaning. The name is what the manuscript uses. |
| `claims` | A proposition you assert, with its scores and the files it was derived from. |
| `scientific_accounts` | The account itself: the claims that belong together, and who makes them. |

Ids are written as `urn:draft:<name>`, with a name you choose. DAPPER computes permanent ids from
the content; they go into the evidence file and never into yours.

## Locate a number

```bash
uv run dapper locate_in_data shared/tables/tallies.csv --cell B3
```

It prints the fields of a `value_locators` entry; add `id` and `file`. It reads CSV, TSV and Excel
files (`--sheet`), and lines of a text file (`--line`).

## Handles

A handle names one record, and is how the manuscript cites it:

| Handle | Names |
|---|---|
| `growth/heights` | the account in `accounts/growth/heights.yaml` |
| `growth/heights#claim-tall` | the record `urn:draft:claim-tall` in it |

Renaming a file or a draft id changes the handle. The document check then reports every citation
that no longer resolves.

## Check, export, mint

| Command | Does |
|---|---|
| `make evidence` | `lint`, then `export`. The one you need day to day. |
| `uv run --with sanitism sanitism accounts lint` | Checks every account against the files and the run records. |
| `uv run --with sanitism sanitism accounts export` | Writes `shared/evidence.json`. |
| `uv run --with sanitism sanitism accounts export --check` | Writes nothing; fails when the committed file is out of date. Use it in CI. |
| `uv run --with sanitism sanitism accounts mint` | Writes copies with permanent ids to `.sanitism/accounts/`, to deposit elsewhere. |

These run inside the project's environment, where DAPPER is installed. `uvx sanitism accounts lint`
has no DAPPER and says so.

`shared/evidence.json` depends only on the accounts, the run records and the workflow files. After a
merge conflict in it, export again.

## What lint catches

- A number that isn't at the place the account gives.
- A file whose checksum differs from the one recorded.
- A run that no run record matches.
- A path that points outside the project.
- Two claims that use one score name.

A file that isn't on your machine is reported as not checked, and is not an error. Every field and
rule is in [File formats](accounts-and-evidence.md).
