# Review page

With an evidence file, the HTML page of a paper shows how well each number is supported. Reviewers
and co-authors read that version. The PDF, the Word file and the publication page leave it out.

Point a document at the evidence file in its `manifest.yaml`:

```yaml
evidence: ../../../shared/evidence.json
```

Without that line, the document builds as it did before.

## What the marks mean

| The page says | The number |
|---|---|
| traced | matches a claim in an account, by name and value |
| computed from traced | was calculated on the page, and everything it uses is traced |
| computed from untraced | was calculated on the page, and something it uses is not traced |
| with a provenance note | has a note in a manifest (`description`, `source`, `data`, `command`), which nothing checks |
| typed by hand | has only a value |

A figure or table is traced when the printed file has the checksum of a file in an account. The
summary under the contents list counts each kind. Click a number to open the claim, the place in
the file, the run, and the pipeline's steps.

## Cite the evidence

`\dapper{handle}` cites any record in the evidence file: a claim, a run, a pipeline, a file or an
account. Put it right after the words it supports:

```markdown
Of {{plants_total}} plants, {{plants_tall}} reached 30 cm \dapper{growth/heights#claim-tall}.
```

It shows as a small label naming the kind of record. It is separate from `\cite{key}`, which is for
the literature.

## Compute on the page

```markdown
{{op: 100 * plants_tall / plants_total :.0f}}%
```

The page shows the calculation and each number that went into it. A value calculated this way needs
no claim of its own.

## Check it

```bash
uv run document-sanity check --root docs
```

The check fails when a variable has the name of a score but another value, and when a `\dapper{}`
handle isn't in the evidence file. `html` alone only prints a warning for these, so run the check
before you share.

## Publish without the marks

| Output | Marks | `\dapper{}` |
|---|---|---|
| `document-sanity html` | yes | labels |
| `document-sanity site`, GitHub Pages | yes | labels |
| `document-sanity html --publication` | no | dropped |
| PDF, Word | no | dropped |

To list the cited records after the bibliography on the publication page, set
`dapper_citations: references` in the document's manifest. The PDF and the Word file drop them
either way.
