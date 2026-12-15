# Pipelines

A pipeline turns data into the files a paper prints. Each one is a folder under `pipelines/`,
written in [CWL](https://www.commonwl.org/user_guide/) and run with
[Toil](https://toil.readthedocs.io/en/latest/cwl/running.html). sanitism does not run it: it records
what a run did. [Trace a number](trace-a-number.md) builds a complete one.

## The folder

| Path | Holds |
|---|---|
| `workflow.cwl` | The steps and how files pass between them. |
| `tools/<step>.cwl` | How one step calls its script: container, inputs, outputs. |
| `scripts/` | The code. |
| `jobs/<name>.yml` | The inputs and parameters of one run. |
| `runs/` | Run records, written by `sanitism runs record`. |

`workflow.cwl`, `tools/` and `scripts/` together are the pipeline's code, and their git tree id is
its `code_version`. `jobs/` and `runs/` are not part of it, so a new set of parameters is not a new
version of the code.

## Write one

1. **Make every parameter a workflow input.** A cutoff or a random seed belongs in the job file,
   where the run record picks it up. Inside a script, it is invisible.
2. **Name the container in every tool**, with `DockerRequirement`. A tag such as `python:3.12-slim`
   can point at another image next month; a digest (`python@sha256:…`) cannot.
3. **Pass scripts as inputs**, as the tutorial does with `default: {class: File, location: …}`, so
   the container gets the version in the repository.
4. **Output what you print.** A file the paper shows has to be a workflow output. Leave
   intermediates out.
5. **Write the same bytes every time.** Seed the randomness, sort the rows, and keep dates out of
   the files.

Check the syntax before the first run:

```bash
uvx cwltool --validate pipelines/plot-heights/workflow.cwl
```

## Run it

On your own machine, with Docker:

```bash
uvx --from 'toil[cwl]==9.6.0' toil-cwl-runner --outdir work/first \
  pipelines/plot-heights/workflow.cwl pipelines/plot-heights/jobs/all.yml > work/first.json
```

Keep the printed JSON: it tells `runs record` where the outputs are. Pin Toil's version, so a rerun
uses the same one.

### On a cluster

The workflow stays the same, and Toil submits its steps as jobs:

```bash
uvx --from 'toil[cwl]==9.6.0' toil-cwl-runner \
  --batchSystem slurm --singularity \
  --jobStore /shared/scratch/me/plot-heights-store \
  --batchLogsDir /shared/scratch/me/logs \
  --outdir /shared/scratch/me/plot-heights-out \
  pipelines/plot-heights/workflow.cwl pipelines/plot-heights/jobs/all.yml > work/first.json
```

| Option | Why |
|---|---|
| `--batchSystem` | `slurm`, or `grid_engine` for SGE and UGE. |
| `--singularity` | Most clusters don't allow Docker. |
| `--jobStore` | Toil's working state. It has to be on storage that every node can read, and must not exist yet. |
| `--batchLogsDir` | Where the scheduler writes logs, also on shared storage. |
| `--slurmPartition`, `--slurmTime` | Your cluster's partition and time limit. |

After a failure, repeat the command with `--restart` and the same `--jobStore`; finished steps are
not run again. Toil's
[guide to HPC environments](https://toil.readthedocs.io/en/latest/running/hpcEnvironments.html) has
the rest. Put the output folder on storage that `pipelines/roots.yaml` names, so the record can say
where the files are ([Data](data.md)).

## Record it

```bash
uvx sanitism runs record plot-heights \
  --job pipelines/plot-heights/jobs/all.yml \
  --outputs work/first.json \
  --runner-version 9.6.0 --batch-system slurm \
  --publish tallies=shared/tables/tallies.csv
```

- `--publish PORT=PATH` copies an output into the repository. Use it for each file a document
  prints. It won't replace a different file unless you add `--force`.
- `--repeat OTHER.json` compares this run with another one of the same job. The two runs need
  separate output folders.
- `--runner-version` can be left out when `toil-cwl-runner` is on your path.

Record a run before you edit the pipeline again. `code_version` is computed from the files as they
are when you record, so a later edit would be attributed to the earlier run.

Commit the record together with the pipeline, the job file and the published outputs.

## Chain pipelines

When one pipeline reads another's output, record both. sanitism matches the files by checksum and
fills in `generated_by` with the name of the earlier run.

## Run it again

After new data or a changed script:

1. Run the workflow into a new output folder.
2. Record it, with `--publish … --force` to replace the printed files. It gets a new name, and the
   earlier record stays.
3. Update the account: checksums, sizes, `code_version`, the located values and the scores.
4. Update the values in `shared/manifest.yaml`.
5. Run `make evidence`, then `make check`.

Steps 3 and 4 are done by hand. If you forget part of them, step 5 fails and names the record that
no longer matches.
