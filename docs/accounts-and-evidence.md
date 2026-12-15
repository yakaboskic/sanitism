# Accounts, run records and the evidence file

This page fixes three file formats and the commands that write them. It is the contract between
sanitism, which writes the files, and document-sanity, which reads one of them.

| File | Written by | Read by | In git |
|---|---|---|---|
| `accounts/<area>/<account>.yaml` | an author or an agent | `sanitism accounts …` | yes |
| `pipelines/<pipeline>/runs/<run>.yaml` (run record) | `sanitism runs record` | `sanitism accounts …` | yes |
| `shared/evidence.json` (evidence file) | `sanitism accounts export` | document-sanity | yes |
| `.sanitism/accounts/…` (minted copies) | `sanitism accounts mint` | a deposit | no |

The first two are sources. The evidence file is generated: it is a function of the accounts, the
run records and the workflow files, and of nothing else. It holds no time stamp, no machine path
and no state of the machine that wrote it, so two people who export from the same commit get the
same bytes, and a merge conflict in it is settled by exporting again.

DAPPER is needed by `accounts mint`, `accounts lint` and `accounts export`, and by nothing else in
sanitism. It is not a dependency of the `sanitism` package, because it is installed from a git tag
and PyPI does not accept such a requirement. A project that keeps accounts pins one release in its
own root `pyproject.toml`, the way `docs/` and `present/` each pin their tool, so every machine mints
the same ids. `sanitism accounts install` does it, and needs no DAPPER itself:

```bash
uvx sanitism accounts install                 # the release this sanitism is tested with
uvx sanitism accounts install --dapper 0.3.5  # another release (a tag of the DAPPER repository)
```

It adds a dependency group, `accounts`, to the root `pyproject.toml` and to `[tool.uv]
default-groups`, so `uv sync` installs DAPPER and `uv sync --no-default-groups` leaves it out:

```toml
[dependency-groups]
accounts = [
    "dapper-model[lint] @ git+https://github.com/broadinstitute/dapper@0.3.4",
    "openpyxl>=3.1",
]
```

DAPPER's `locate` extra is left out on purpose. It brings a PDF library that sanitism does not use,
and whose Pillow pin can move the rest of the project's lock. openpyxl, which DAPPER reads
spreadsheets with, is the part sanitism needs, so it is named on its own. Writing these lines by
hand works as well. `sanitism update` never moves them: another release can mint other ids.

The other accounts commands run in the project's environment, where DAPPER is installed:
`uv run --with sanitism sanitism accounts lint`. `uvx sanitism accounts lint` runs in an environment
of its own, which has no DAPPER. sanitism reaches DAPPER through one module, `sanitism/dapper.py`. A
command that needs DAPPER and does not find it says which of the two steps is missing.

## Handles

An account file is a DAPPER document whose records carry draft ids, `urn:draft:<local>`. The
minted ids (`dapper:<Class>.<digest>`) are a product of the build and are never written into the
account file.

A handle names one record, and each record has exactly one handle:

```
<path of the account file under accounts/, without .yaml>#<local>
growth/heights#claim-tall
```

The one exception is the scientific account record. A file holds exactly one, and its handle is the
path alone: `growth/heights`. Its draft local id (`urn:draft:account` gives `account`) is not a
handle, so `growth/heights#account` names nothing. Files under `accounts/collections/` are
collections, not accounts, and are not read by these commands yet.

Handles are what a manuscript cites (`\dapper{growth/heights#claim-tall}`) and what the evidence
file and `handles.json` are keyed by. Two handles may name the same minted id, when two account
files declare the same file or run.

## Locations

A location says where a file's bytes are. It is a scheme and a path:

| Scheme | Meaning |
|---|---|
| `repo:<path>` | In the repository, at this path from its root, and not ignored by git. A clone has the bytes. |
| `local:<path>` | Under the repository folder at this path, but ignored by git. Only the machine that wrote the record is known to have the bytes. |
| `<root>:<path>` | Under a named storage root, declared in `pipelines/roots.yaml`. |

`pipelines/roots.yaml` is committed. It names each root and says what it is and how a colleague
gets access. Where a root is mounted on one machine is not committed: it is read from the
environment variable `SANITISM_ROOT_<NAME>` (upper case, `-` as `_`).

```yaml
roots:
  lab-store:
    description: The lab's shared storage on the cluster.
    access: Any member of the lab group; ask the lab for an account.
```

A path outside the repository and outside every root has no location. `runs record` refuses to
write a record for an input or an output it cannot place.

## Run record

One file per run of a workflow, written after the run. sanitism does not wrap the runner.

```yaml
run_record: 1
run: plot-heights/2026-12-14-a             # <pipeline>/<date>-<letter>
pipeline: pipelines/plot-heights
workflow:
  path: pipelines/plot-heights/workflow.cwl
  sha256: 35aa5892…
code_version: 200ca3c5ecc6c02232dae9231161091ca01e892e
job:
  path: pipelines/plot-heights/jobs/small.yml
  sha256: cf52b55c…
parameters: {cutoff: 30.0, sample_size: 3, seed: 20261214}
runner: {name: toil-cwl-runner, version: 9.6.0, batch_system: single_machine}
containers:
  - python:3.12-slim
inputs:
  - port: measurements
    filename: plot_heights.tsv
    sha256: dbd62a93…
    size: 47
    locations: [local:present/data/plot_heights.tsv]
    generated_by: unknown                   # or the name of the run whose output this is
outputs:
  - port: tallies
    filename: tallies.tsv
    sha256: 8561a2af…
    size: 47
    locations: [repo:shared/tables/tallies.tsv]
reproduced: {runs: 2, identical: true}      # only when repeat runs were given
```

Rules:

- **`code_version`** is the git tree id of a tree holding `workflow.cwl`, `tools/` and `scripts/`
  of the pipeline folder as they are on disk. `jobs/` and `runs/` are not part of it. It is
  computed from the files, so it is the same whether or not they are committed. Inside a git work
  tree, the files git ignores are left out (one `git check-ignore` call), so it is the id `git
  write-tree` gives for those paths once they are committed. Outside one, `__pycache__/`, `*.pyc`
  and `.DS_Store` are left out.
- **`parameters`** are the job file's values that are not files. **`inputs`** are its files, by the
  workflow input they are given to.
- **Checksums** are SHA-256, computed by the command. The runner's own checksums (Toil writes
  SHA-1) are not used.
- **`generated_by`** of an input is the `run` of the record whose output has the same SHA-256, and
  `unknown` when there is none. This is how one workflow's output is followed into the next.
- **`containers`** are the `dockerPull` values of the workflow and its tools, sorted, each once.
- **`inputs`** and **`outputs`** are sorted by port.
- **`reproduced`** is written when repeat runs are given: `runs` counts them with the recorded one,
  and `identical` is true when every output of every run has the same SHA-256.
- Every output needs at least one location. Outputs printed in a document are copied into
  `shared/` with `--publish`, which gives them a `repo:` location.
- A `repo:` or `local:` location is where the file really is, symlinks followed, as a path from
  the project root. A path whose real place is outside the project is never one.

## Evidence file

`shared/evidence.json`: UTF-8 JSON, keys sorted, two-space indent, one trailing newline.

```json
{
  "evidence": 1,
  "dapper": "0.3.4",
  "objects": { "<handle>": { "kind": "…", "id": "dapper:…", … } },
  "variables": { "<score name>": "<claim handle>" },
  "files_by_sha256": { "<sha256>": "<file handle>" }
}
```

- **`evidence`** is the version of this format. A reader refuses a version it does not know.
- **`dapper`** is the DAPPER release the ids were minted with.
- **`objects`** holds every record of every account, by handle. A reference from one object to
  another is always a handle.
- **`variables`** maps the name of a claim's score to the claim. A manifest variable with that name
  and that value is a traced number. Two claims with one score name are an export error.
- **`files_by_sha256`** lets a reader find the file record of a figure or table it prints, by
  hashing the printed file. When several handles name one file, the first in sort order is given.

A field that has no value is left out. Lists keep the order of the account file, except where a
rule here says sorted.

### Objects

Every object has `kind` and `id` (the minted id). Five kinds carry more.

**`account`**

| Field | |
|---|---|
| `name`, `context`, `assumptions`, `account_kind` | From the account record. `assumptions` is a list. |
| `claims` | Handles of its claims. |

**`claim`**

| Field | |
|---|---|
| `account` | Handle of the account that holds it. |
| `statement` | The claim's own statement, or its proposition's when it has none. |
| `proposition` | The proposition's statement. |
| `scope` | The proposition's scope: what the claim holds for. |
| `scores` | A list. Each: `name`, `value`, `unit`, `score_kind`, `interpretation`, and `located`. |
| `scores[].located` | A list. Each: `file` (handle), `selector`, `text`, `byte_start`, `byte_length`. Where the value is read in a file. |
| `derived_from` | Handles of the files the claim rests on. |

**`file`**

| Field | |
|---|---|
| `name`, `sha256`, `size`, `description` | From the file record. |
| `locations` | From the run record that lists this SHA-256; otherwise the account's `location`, as `repo:` or `local:` (left out when its real place is outside the project). |
| `committed` | True when a location is `repo:`. |
| `generated_by` | `{run, port}`: the run (handle) that wrote it. Absent for a file no recorded run wrote. |
| `used_by` | A list of `{run, port}`, sorted. |

**`run`** (an activity that names a pipeline)

| Field | |
|---|---|
| `name`, `command`, `code_version` | From the activity record. |
| `pipeline` | Handle. |
| `record` | Path of the run record, when one matches. The fields below come from it. |
| `run` | The record's `run` name. |
| `workflow` | Path of the workflow file. |
| `runner`, `containers`, `parameters`, `reproduced` | As in the record. |
| `inputs`, `outputs` | Lists of `{port, file}`, sorted by port. From the account's edges. |

An activity is matched to the run record whose outputs have the same SHA-256 values as the files
the activity generated. When several records do, the one with the activity's `code_version` is
taken, then the newest run name; `lint` warns when two are still left.

**`pipeline`**

| Field | |
|---|---|
| `name`, `origin`, `validated_with`, `code_version`, `language_version` | From the pipeline record. |
| `language` | `CWL` for `EDAM:format_3857`; otherwise the record's value. |
| `definition` | Handle of the workflow file. |
| `graph` | The workflow's steps, read from the workflow file when it is in the repository. |

`graph` is `{"nodes": […], "edges": [[from, to], …]}`. A node is `{id, kind, label}`:

| `kind` | `id` | Also |
|---|---|---|
| `input` | `in:<name>` | `type`, the CWL type as written (`File`, `float`, `File[]`). |
| `step` | `step:<name>` | `run`, the tool or sub-workflow it runs; `scatter: true` when it scatters. |
| `output` | `out:<name>` | |

An edge goes from the node that supplies a value to the node that takes it. Nodes are in the
order of the workflow file; edges are sorted. A sub-workflow is one step: it is not opened. The
names after `in:` and `out:` are the ports of a run's `inputs` and `outputs`.

**Every other record** (proposition, claim score, value locator, an activity with no pipeline,
agent, …) is an object with `kind` (the DAPPER class in lower case with hyphens:
`value-locator`), `id`, and `label` when the record has a `name` or a `statement`. It can be
cited; a reader shows what it has.

## Commands

```
sanitism runs record PIPELINE --job JOB --outputs OUTPUTS.json
                     [--name RUN] [--publish PORT=PATH]… [--repeat OUTPUTS.json]…
                     [--runner NAME] [--runner-version V] [--batch-system NAME] [--force]
                     [--root DIR]
```

Write `pipelines/PIPELINE/runs/<run>.yaml` from a finished run. `OUTPUTS.json` is what the CWL
runner printed: one entry per workflow output, each with the `path` of the file. `--publish`
copies an output into the repository and records that location. Its destination must really be
in the project: a folder that is a symlink out of it, or a destination that is itself a symlink, is
refused, `--force` or not; two ports cannot publish to one path. `--repeat` names the printed
output of another run of the same job, to fill `reproduced`; the runs must have separate output
folders, so a repeat that names one of the recorded run's own files is refused. Without `--name`
the run is today's date and the first free letter. Without `--runner-version` the runner is asked
for it (the last version-like word it prints). A record that exists is replaced only with
`--force`, and so is a `--publish` destination that holds other bytes (one with the same bytes is
left as it is).

```
sanitism accounts install [--dapper VERSION] [--no-sync] [--root DIR]
sanitism accounts mint    [--out DIR] [--root DIR]
sanitism accounts lint    [--root DIR]
sanitism accounts export  [--out FILE] [--check] [--root DIR]
```

- **`install`** pins DAPPER at `VERSION` (default: the release this sanitism is tested with) in the
  root `pyproject.toml`: the `accounts` dependency group, with openpyxl, added to `[tool.uv]
  default-groups`. When `[project].dependencies` already names DAPPER, it changes the release there
  instead. An entry with other extras (`[lint,locate]`) is rewritten to `[lint]`. It keeps the
  file's comments and layout, and a second run with the same release changes nothing. Then, unless
  `--no-sync`, it runs `uv sync` and checks that the project's environment holds that release.
- The other three run in the project's environment: `uv run --with sanitism sanitism accounts …`.
- **`mint`** writes each account with its minted ids to `DIR/<area>/<account>.dapper.yaml`
  (default `.sanitism/accounts/`) and the map of handles to ids to `DIR/handles.json`. A copy it
  minted earlier for an account that is gone or renamed is removed; other files in `DIR` are not
  touched. `sanitism update` adds `.sanitism/` to the root `.gitignore` of an older project.
- **`lint`** checks every account and exits 1 on an error:
  - DAPPER's `scientific-account` profile and its identity check;
  - every value locator, against the file's bytes when they are here (a file that is not here is
    reported as not checked, not as an error);
  - every score's `value` is the number at the place it names, to the decimals the score states (a
    warning when the score names several places and matches none);
  - every file an account says a run wrote or read is in a run record with that SHA-256;
  - every `repo:` location exists and has the recorded SHA-256, and no location points outside
    the project;
  - each run matches one run record (a warning when two match equally);
  - no score name is used by two claims.
- **`export`** writes the evidence file (default `shared/evidence.json`). With `--check` it writes
  nothing and exits 1 when the file on disk differs from what it would write.
- A default `--out` that a symlink leads out of the project is refused; an `--out` that is given
  is used as given.
- `install --dapper` also takes a branch or a commit; the release check after `uv sync` is then
  skipped, and the release installed is printed.

## What a reader does with the evidence file

For document-sanity, and any other reader:

- A manifest names the file: `evidence: ../../../shared/evidence.json`, relative to the manifest.
  With no `evidence:` key a build is what it was before.
- `\dapper{<handle>}` cites an object. A handle that is not in `objects` is an error.
- A variable is **traced** when `variables` has its name and the claim's score has its value. A
  name that is there with another value is an error.
- A figure or table is **traced** when the SHA-256 of the printed file is in `files_by_sha256`.
- The computation behind a `{{op: …}}` number is the reader's own: the file says nothing about it.
- A page embeds the objects it cites and the ones those lead to, not the whole file.
