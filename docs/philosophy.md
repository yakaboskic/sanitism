# Design philosophy

The choices behind sanitism, and what each one costs.

## One source for each fact

A number, a figure or a claim is written down in one place, and everything that shows it is
generated. A paper, its proposal and three talks then can't disagree about the sample size. The
price is a build step: nobody fixes a typo in the PDF.

## Every number has a source

A value carries where it came from: at least a note, at best a claim that is checked against the
bytes of a file and the run that wrote it. The review page shows which of these each number has. An
untraced number is allowed, but it is visible.

Leave provenance out when you don't know it. A guessed source is worse than none, because a reader
will believe it.

## Claims are separate from prose

The account holds what you assert. The manuscript argues for it. They are different jobs, and
they change at different times: a sentence is rewritten twenty times while the claim under it stays
the same. So the manuscript is written by hand and cites the account, and no prose is generated from
claims.

Paper, deck and post are printouts of the same work, for different readers. `accounts/` is the part
meant to outlive all of them.

## Record the run, don't wrap it

sanitism reads what a CWL runner printed and writes down what happened. Toil and your cluster do the
running. The pipeline works without sanitism, and a colleague can run it without installing it.

CWL is more verbose than a shell script. It is used because it states inputs, outputs and
containers, and those are what a record has to contain.

## Checksums over promises

Files are identified by SHA-256, and code by its git tree. Two people can tell whether they hold the
same file without asking each other, and data too large or too private to share can still be named
exactly.

## Same input, same output

Generated files carry no timestamps and no machine paths, so two people who export from one commit
get identical bytes. A diff then means that something changed.

## Versions are folders

An earlier version stays in the tree, builds with the current tools and can be read next to the new
one. Branches are for work in progress. Pinned versions and one lock file keep the tools themselves
from changing under a paper.

## Plain files

Everything is Markdown, YAML, CSV or code, in git. You can read it without sanitism, diff it, and
hand it to an agent.

## Plain on the outside

The machinery is for the people who make the work. A co-author gets a normal Word file, a journal
gets a normal PDF, and neither mentions any of this.
