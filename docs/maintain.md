# Share and update

## Hand it to a colleague

![One repository goes back and forth between you and a colleague, who reruns the pipeline and checks the claims.](../site/figures/share.svg)

Push the project to GitHub. A colleague clones it and asks their agent:

> Rerun the light-height pipeline and check that we get the same files.

They need access to any data that isn't in the repository.

## When something changes

![A corrected file is run again. The check shows that the claim says one number and the file another.](../site/figures/change.svg)

> I corrected a typo in data/seedlings.csv. Update everything, and tell me whether the claim still
> holds.

The agent runs the pipeline again and updates the claim, the paper and the talk. `make evidence`
fails until the claim matches the new files, and then `make check` until the paper matches the
claim. The old run's record stays.

## Start a new version

> Start a new version of the manuscript for the resubmission.

Each version of a paper or a talk is a folder, so the old one still builds. Tag the commit you
submit.

## Update the tools

```bash
uvx sanitism@latest update
uv sync
make check
```

This moves the tools and the agents' instructions to the newest release. It leaves your `Makefile`,
`README.md` and `AGENTS.md` alone.

## Publish

```bash
make site                  # look at it in site/ first
uvx sanitism pages init    # then publish with GitHub Pages
```

**The site is public, even when the repository is private.** It shows file names, paths and settings.

## Bring in an older project

> Update this project to the newest sanitism and trace the main number in the abstract.

Start with one number. The rest of the paper keeps working as it is.
