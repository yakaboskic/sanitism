# Best practices

A checklist for a project that has to stay readable for years. The reasons are in
[Design philosophy](philosophy.md).

## Numbers

- Declare every number in a manifest, and never retype one in prose or on a slide.
- Put a number in `shared/manifest.yaml` as soon as a second document needs it.
- Calculate percentages and differences on the page with `{{op: …}}`, so they follow their inputs.
- Give a claim's score a name that still makes sense in another paper: `plants_tall`, not `n2`.
- Leave `source` and `command` out when you don't know them.

## Code

- Put code that produces a printed result in a pipeline. Notebooks are for exploring.
- Add shared Python packages at the root, with `uv add`.
- Pin everything that runs: containers by digest, Toil by version, the tools by `uv.lock`.

## Pipelines

- Keep one pipeline per question, small enough to rerun in full.
- Add a small job file (`jobs/small.yml`) that finishes in minutes on a laptop, to test changes
  before a cluster run.
- Make every threshold and seed a parameter in the job file.
- Run twice and record with `--repeat`, at least once for each version of the code.
- Record the run before you touch the code again.

## Data

- Commit small inputs, and never large ones.
- Keep raw data read-only. A correction is a pipeline step.
- Name shared storage in `pipelines/roots.yaml`, with a person or group to ask for access.
- Check file names for anything that must not become public.

## Accounts

- Write one account per line of argument, not one per paper.
- State the proposition so that it could turn out false.
- Say in `interpretation` what the number means, with its threshold and unit.
- Trace the numbers in the abstract first. They are the ones people repeat.

## Git

- Commit a run record with the code, job file and outputs it describes.
- Keep an update of the tools in a commit of its own.
- Never edit `runs/*.yaml` or `shared/evidence.json` by hand.
- Tag the commit you submitted.

## Before you share

1. `make evidence` passes, if the project has accounts.
2. `make check` passes.
3. The review page shows no "typed by hand" number in the abstract or the results.
4. You have read the PDF once as a reader.
5. If the site is public, everything on it may be.
