# sanitism

A lot of research communication is bookkeeping. We do it for you, so you can
focus on the storytelling. Your AI agent writes the pipelines that produce your
results and records each claim with its scope and evidence. You place the claims
in your papers and talks. One repository holds all of it.

```bash
uvx sanitism init my-project
```

```
my-project/
├── docs/       papers and proposals       (document-sanity)
├── present/    slide decks and blog posts (presentation-sanity)
├── shared/     manifest.yaml, figures/, tables/: what both sides quote
├── pyproject.toml   one environment and one lock for the whole repo
└── Makefile         check, site, and shortcuts into each side
```

A number declared once in `shared/manifest.yaml` is `{{cohort_size}}` in the
paper and `<DataValue var="cohort_size" />` in the deck, with the same
provenance behind both. Change it there and every output follows.

- [sanitism.dev](https://sanitism.dev) and its [documentation](https://sanitism.dev/docs/)
- [document-sanity](https://github.com/yakaboskic/document-sanity): Markdown and one manifest to PDF, HTML and Word
- [presentation-sanity](https://github.com/yakaboskic/presentation-sanity): one manifest to Slidev decks and VitePress posts
- [How imports work](https://github.com/yakaboskic/document-sanity/blob/main/docs/imports.md)

`uvx sanitism@latest update` brings an existing project up to the newest
releases of both tools: the version pins, the one lock, the agent skills.

`sanitism pages init` writes one GitHub Pages workflow that publishes both
sides (a Pages site is public, even from a private repository).

`sanitism runs record` writes down a finished run of a workflow.
`sanitism accounts install` pins DAPPER in the project, and
`uv run --with sanitism sanitism accounts mint|lint|export` turn the accounts
under `accounts/` into `shared/evidence.json`, so a number in the paper can be
traced to the run that made it ([accounts and evidence](https://github.com/yakaboskic/sanitism/blob/main/docs/accounts-and-evidence.md)).
