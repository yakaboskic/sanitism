# Principles

![A result copied by hand into a paper, a talk and a proposal, which no longer agree.](../site/figures/copies.svg)

Most results live in a file, and are copied by hand into each document. Sanitism turns that around.

**The claim is the source of truth.** Papers and talks are ways of telling it. They change often; the
claim changes only when the evidence does.

**People decide, agents do the bookkeeping.** You choose the question, the claim and the story. The
agent writes the pipelines, keeps the records and checks them.

**A missing source is shown.** It is never guessed. An untraced number is allowed, and marked.

**Everything is a plain file in git.** You can read the data, the code, the claims and the text
without sanitism.

**Nobody else has to know.** A co-author gets a normal Word file, and a journal a normal PDF.

## Practices

Your agent follows these. They are worth knowing when you review its work.

| | |
|---|---|
| Data | Clean it in the pipeline, not in the file. Never commit large or private files. |
| Pipelines | One per question. Every cutoff and seed is a setting. Run twice before you rely on it. |
| Claims | Write it so that it could be wrong. Say what it holds for and what you assume. |
| Numbers | Never retype one. Trace the abstract first. |
| Git | Commit a run together with its code and outputs. Tag what you submit. |
| Before you share | `make evidence` and `make check` pass, and you have read the PDF. |
