# Sanitism documentation

Sanitism keeps a piece of research in one repository: the data's whereabouts, the pipelines, what
you claim from them, and the papers and talks that print those claims. Every number in a paper can
then be followed back to the run that made it.

Three packages do the work, and each can be used alone:

| Package | What it does | Folder |
|---|---|---|
| `sanitism` | sets up the repository, records runs, checks accounts | the root, `pipelines/`, `accounts/` |
| `document-sanity` | builds PDF, Word and HTML from Markdown | `docs/` |
| `presentation-sanity` | builds slide decks and blog posts | `present/` |

## Where to start

- **New project:** [Getting started](getting-started.md) takes you from an empty folder to a built
  paper.
- **A number you can trace:** [Trace a number](trace-a-number.md) is the full tutorial. You write a
  small pipeline, run it, and end with a page where the number opens the run behind it.
- **An existing project:** [Project layout](project-layout.md) says what belongs where, and
  [Maintaining a project](maintain.md) covers updates, reruns and new versions.
- **The reasons:** [Design philosophy](philosophy.md).

## From data to page

```
data ──► pipeline run ──► run record ──► account ──► evidence file ──► paper, deck
         (CWL, Toil)      pipelines/     accounts/    shared/
                          <name>/runs/                evidence.json
```

You write the pipeline, the account and the paper. `sanitism` writes the run record and the
evidence file. The pages from `docs/` read the evidence file; a deck quotes the same numbers
through `shared/manifest.yaml`.

You can stop at any point along that line. A project with only `docs/` and `shared/` works, and
pipelines and accounts can be added later.

## For agents

Every page here is also plain Markdown at the same address with `.md` instead of `.html`, and
[`/llms.txt`](https://sanitism.dev/llms.txt) lists them. See [Working with agents](agents.md).
