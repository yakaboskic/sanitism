# sanitism

One repository for a piece of work and everything written about it: the
paper, the talks, the blog posts, and the numbers, figures and tables they
share.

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

- [sanitism.dev](https://sanitism.dev)
- [document-sanity](https://github.com/yakaboskic/document-sanity): Markdown and one manifest to PDF, HTML and Word
- [presentation-sanity](https://github.com/yakaboskic/presentation-sanity): one manifest to Slidev decks and VitePress posts
- [How imports work](https://github.com/yakaboskic/document-sanity/blob/main/docs/imports.md)

`uvx sanitism@latest update` brings an existing project up to the newest
releases of both tools: the version pins, the one lock, the agent skills.

`sanitism pages init` writes one GitHub Pages workflow that publishes both
sides (a Pages site is public, even from a private repository).
