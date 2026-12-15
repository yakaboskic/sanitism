# Every step by hand

These are the commands your agent runs. The complete example comes with every project, in
`.claude/skills/sanitism/example/`
([on GitHub](https://github.com/yakaboskic/sanitism/tree/main/src/sanitism/skill/example)).

## 1. Copy the example into a new project

```bash
uvx sanitism init seedlings --git
cd seedlings
cp -R .claude/skills/sanitism/example/. .
```

## 2. Run the pipeline, twice

```bash
mkdir -p work
for n in first second; do
  uvx --from 'toil[cwl]==9.6.0' toil-cwl-runner --outdir work/$n \
    pipelines/light-height/workflow.cwl pipelines/light-height/jobs/all.yml > work/$n.json
done
```

## 3. Record the run

```bash
uvx sanitism runs record light-height \
  --job pipelines/light-height/jobs/all.yml \
  --outputs work/first.json --repeat work/second.json \
  --runner-version 9.6.0 \
  --publish comparison=shared/tables/light_comparison.csv \
  --publish groups=shared/tables/light_groups.csv \
  --publish figure=shared/figures/height_by_light/height_by_light.png
```

`--publish` copies an output into the repository. Record a run before you edit the pipeline again.

## 4. Check the claim

`accounts/growth/blue-light.yaml` is the claim. It names the exact place of each number, which DAPPER
finds for you:

```bash
uvx sanitism accounts install
uv run dapper locate_in_data shared/tables/light_comparison.csv --cell B2
make evidence
```

## 5. Print it

Add one line to `docs/src/manuscript/manifest.yaml`:

```yaml
evidence: ../../../shared/evidence.json
```

```bash
make docs-html VERSION=manuscript
make check
```

## On a cluster

The pipeline stays the same. Toil submits its steps as jobs:

```bash
uvx --from 'toil[cwl]==9.6.0' toil-cwl-runner \
  --batchSystem slurm --singularity \
  --jobStore /shared/scratch/me/store --batchLogsDir /shared/scratch/me/logs \
  --outdir /shared/scratch/me/out \
  pipelines/light-height/workflow.cwl pipelines/light-height/jobs/all.yml > work/first.json
```

| Option | |
|---|---|
| `--batchSystem` | `slurm`, or `grid_engine` for SGE and UGE |
| `--singularity` | where Docker isn't allowed |
| `--jobStore`, `--batchLogsDir`, `--outdir` | on storage that every node can read |
| `--restart` | continue after a failure, with the same `--jobStore` |

Toil's [cluster guide](https://toil.readthedocs.io/en/latest/running/hpcEnvironments.html) has the
rest.
