---
name: sanitism
description: >-
  Analyse data in a sanitism project and turn the result into claims a paper or
  talk can cite. Use when the user has data and a question ("here is a CSV, how
  many…"), wants a pipeline written, run or rerun, wants to know where a number
  came from, adds or updates a claim or an account, or works with pipelines/,
  accounts/, shared/evidence.json, CWL, Toil or DAPPER in a repository that has
  docs/, present/ and shared/ side by side.
argument-hint: "[analyse | rerun | cite | explain a number]"
user-invocable: true
license: MIT
metadata:
  family: sanitism
---

# sanitism: from data to a citable claim

The user brings data and a question. You do the work between that and a sentence
in a paper: the pipeline, the run, the record, the claim. The user decides what
the question is, which cutoffs apply, and what may be claimed.

```
data  →  CWL pipeline  →  run record  →  DAPPER account  →  paper, talk
```

The account is the source of truth. Papers quote it, and `make check` fails when
they differ.

`example/` next to this file is a complete small project: seedlings under two
lights, a pipeline that writes tables and a figure, one claim, and the results
paragraph that cites it. Copy its shapes, not its names.

## Start here

1. Find the root: the folder that has `docs/`, `present/` and `shared/`. Run
   everything from there. Read its `AGENTS.md`.
2. Look at the data before you write anything: columns, rows, units, gaps.
3. Say back the question and the method in two or three sentences, then go on.
   Stop first only if you can't choose sensibly, such as an unknown unit or
   cutoff.

## Analyse

**1. Data.** Small files go in `data/`. You never edit them; the user may. A large or private
file stays where it is; name its folder in `pipelines/roots.yaml`
(`uvx sanitism runs record --help`).

**2. Pipeline.** Write `pipelines/<name>/` with `workflow.cwl`, `tools/`,
`scripts/` and `jobs/<job>.yml`. One pipeline per question.

- Every cutoff and seed is a workflow input, set in the job file.
- Every tool has a `DockerRequirement`.
- Scripts are `File` inputs with a `default`, as in the example.
- What the paper will print is a workflow output: numbers as a small CSV with one
  number per cell, a figure as a PNG.
- For statistics and plots, `quay.io/biocontainers/seaborn:0.13.2` has numpy,
  scipy, pandas and matplotlib. Set `MPLCONFIGDIR`, as the example does.
- Same input, same bytes: sort rows, seed randomness, write no dates.

```bash
uvx cwltool --validate pipelines/<name>/workflow.cwl
```

**3. Run it twice**, into separate folders under `work/`. Add `/work/` to
`.gitignore` if it isn't there.

```bash
mkdir -p work
uvx --from 'toil[cwl]==9.6.0' toil-cwl-runner --outdir work/<name>-1 \
  pipelines/<name>/workflow.cwl pipelines/<name>/jobs/<job>.yml > work/<name>-1.json
```

Docker has to be running. A cluster run takes `--batchSystem slurm --singularity
--jobStore <shared path>`; ask the user for partition and paths, and before you
submit anything.

**4. Record the run**, before the pipeline is edited again.

```bash
uvx sanitism runs record <name> --job pipelines/<name>/jobs/<job>.yml \
  --outputs work/<name>-1.json --repeat work/<name>-2.json \
  --runner-version 9.6.0 --publish <port>=shared/tables/<file>.csv \
  --publish <port>=shared/figures/<id>/<id>.png
```

If the two runs differ, stop and find out why.

**5. Stop and talk to the user.** Give the answer in plain words, with the number
and the figure. Then ask, in one message:

- what the result holds for: why values are missing, who or what was left out.
  This becomes the claim's `scope`.
- what has to be taken as given: how units were assigned, how many independent
  ones there are. These become the account's `assumptions`.
- whether your wording of the claim is right, and who makes it (an ORCID).

**6. Account.** Once per project: `uvx sanitism accounts install`. Then write
`accounts/<area>/<name>.yaml` after `example/accounts/growth/blue-light.yaml`.

- `scope` goes on the proposition, `assumptions` on the account.
- Checksums, sizes and `code_version`: copy them from the run record. The size of
  `workflow.cwl` isn't in it: `wc -c`.
- A figure is a file with a `was_generated_by_edges` entry.
- Each number the paper prints needs a score of its own, interval ends included.
- The place of each number: `uv run dapper locate_in_data <file> --cell B3`.
- `score_kind`: COUNT, MEASUREMENT, EFFECT_ESTIMATE, PROBABILITY,
  POSTERIOR_PROBABILITY, LOADING or SCORE.
- `was_attributed_to`: the person who makes the claim, never you and never the
  example's ORCID.

```bash
make evidence        # checks every number against its file and run, writes shared/evidence.json
```

Fix errors. Report warnings.

## Cite

1. Declare the values in `shared/manifest.yaml` under the score names the account
   uses, and the figure by its id.
2. Point the document at the evidence, once: `evidence: ../../../shared/evidence.json`
   in `docs/src/<doc>/manifest.yaml`.
3. In the text, write `{{blue_minus_white_cm}}` for the number and
   `\dapper{growth/blue-light#claim-taller}` for the claim. Compute derived
   numbers there too: `{{op: blue_mean_cm - white_mean_cm :.1f}}`. Write `\%`, not
   `%`: in document-sanity 0.4.0 a bare `%` cuts the rest of the line from the PDF.
4. A talk uses `<DataValue var="blue_minus_white_cm" />` and
   `<FigureImage figure="height_by_light" />`. Slides have no claim citation yet.
5. `make docs-html VERSION=<doc>`, then `make check`. If manim or Node is
   missing, check the paper alone:
   `uv run document-sanity check <doc> --no-pdf --root docs`.

Writing the prose is the document-sanity skill's job, slides the
presentation-sanity skill's.

## Rerun, when data or code changed

1. Run twice again, into new folders. Record with `--repeat` and
   `--publish … --force`. The old record stays.
2. Account: new checksums and sizes, and `code_version` if the code changed.
   `make evidence` then names each located value that moved. Update those and their
   scores, with intervals and p-values, until it passes.
3. `shared/manifest.yaml`: `make check` names each value that differs. It compares
   with `shared/evidence.json`, so it means nothing until `make evidence` passes.
4. Rebuild the papers, and each talk that shows the number or the figure
   (`uv run presentation-sanity build <id> --root present`).
5. Tell the user which numbers moved, from what to what, and whether the claim
   still holds. Its wording may need to change.

## Explain a number

Find its name in `shared/evidence.json`, follow it to the claim, the file and the
run record, and answer with the table cell, the run, the parameters and the
script. If it has no record, say so.

## Rules

- Never type a number, checksum or byte offset from memory. Copy it from a file.
- Never edit `pipelines/*/runs/*.yaml` or `shared/evidence.json`.
- Never change a parameter to get a nicer result without saying so.
- The claim is the user's. Don't state more than the table shows.
- Don't commit or push unless asked.

## Say when you are done

What the answer is, where it is printed, which checks passed, and what the user
still has to decide. Full guides: https://sanitism.dev/llms.txt
