# Maintaining a project

## Every time you work

1. Edit the source: a script, an account, a manifest or the Markdown.
2. After a pipeline run, `sanitism runs record`. After a change to an account, `make evidence`.
3. Run `make check`. It builds every document and checks every deck, and fails on a reference that
   doesn't resolve.
4. Commit sources and generated files together: the run record, the published outputs and
   `shared/evidence.json` belong in the same commit as the change that caused them.

## Update the tools

```bash
uvx sanitism@latest update --dry-run   # what would change
uvx sanitism@latest update
uv sync
make check
```

`update` moves the version pins of document-sanity and presentation-sanity, refreshes their agent
skills and re-resolves `uv.lock`. Commit the result on its own, so a change in the output can be
traced to the update.

It leaves these alone:

- **DAPPER**, which `sanitism accounts install --dapper <version>` moves.
- **Your `Makefile`, `README.md` and `AGENTS.md`.** When a release adds a target, copy it from a
  fresh `uvx sanitism init` in an empty folder.
- **Components you changed** in `present/shared/`. It lists those that differ from the template, and
  `--shared` replaces them.

## Start a new version

A version is a folder, so an earlier one still builds.

```bash
uv run document-sanity new-version --root docs --source manuscript
uv run presentation-sanity new --root present kickoff-v2 --from kickoff
```

For a talk you expect to give often, keep the versions together under one folder from the start:
`kickoff/v1`, `kickoff/v2`. A presentation can't sit inside another one.

A copied version still imports from `shared/`, so its numbers follow later changes. To freeze a
submitted version, define its numbers in its own manifest instead of importing them, and tag the
commit.

## Work with co-authors

- Someone who only reads needs the PDF, the Word file or the page.
- Someone who edits the paper can install [without manim](getting-started.md#without-manim), then
  run `make docs-html VERSION=manuscript`.
- A co-author who works in Word sends the file back, and you carry the changes into the Markdown.
  Word is an output, so nothing is read back from it.
- After a merge conflict in `shared/evidence.json` or `uv.lock`, don't edit the file. Run
  `make evidence` or `uv lock`.

## Publish

```bash
make site                   # everything into site/, to look at first
uvx sanitism pages init     # the GitHub Pages workflow
```

> A Pages site is public, even when the repository is private.

The published site shows the review page, with checksums, file paths and job parameters. Mark a
document that must not go out with `notice:` under `metadata:` in its manifest, and `site` refuses
to publish it.

## Add pipelines and accounts to an older project

1. `uvx sanitism@latest update`, so `docs/` gets a document-sanity that reads evidence files (0.4 or
   later).
2. Create `pipelines/<name>/` and record a run ([Pipelines](pipelines.md)).
3. `uvx sanitism accounts install`, then write the first account ([Accounts](accounts.md)).
4. Add `evidence:` to one document's manifest.
5. A project from before sanitism 0.2 has no `make evidence`. Copy that target from a new project's
   `Makefile`, or run the two commands it stands for:

   ```bash
   uv run --with sanitism sanitism accounts lint
   uv run --with sanitism sanitism accounts export
   ```

Start with a single number you care about. Everything else in the paper keeps working, and the
review page shows what is left to trace.
