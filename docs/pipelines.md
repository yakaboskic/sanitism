# Analyse it

Explore freely. When a figure, a table or a number is worth keeping, the agent turns the analysis
into a pipeline.

![seedlings.csv goes into a compare step, which writes a table, and a plot step, which writes the figure. Two runs gave identical files.](../site/figures/pipeline.svg)

Pipelines are written in the [Common Workflow Language](https://www.commonwl.org/) (CWL). It states
every input, output and container, so anyone can run the analysis again, with or without sanitism.

## Ask your agent

> Compare the two groups and plot every seedling.

> Use a 99% interval instead, and tell me what changes.

> Run this on our Slurm cluster.

## What you get

| | |
|---|---|
| `pipelines/light-height/` | the steps and their scripts |
| `pipelines/light-height/jobs/` | the settings of each run |
| `pipelines/light-height/runs/` | a record of each run: files, settings, code version |
| `shared/` | the tables and figures you keep |

## What to look at

- **The figure.** Does it match what you know about the data?
- **The settings.** Every cutoff is in the job file, so you can see and question it.
- **"Reproduced".** The agent runs the analysis twice and records whether the files are identical.

The commands, and how to run on a cluster: [Every step by hand](by-hand.md).
