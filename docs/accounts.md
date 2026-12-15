# Record the claim

A claim is something you are prepared to say in public, tied to the evidence for it.

![A claim with its statement, scope, assumption and value, linked to a table cell, the pipeline run and the data.](../site/figures/claim.svg)

| Part | Answers |
|---|---|
| Statement | What do you assert? |
| Scope | For what does it hold? |
| Assumptions | What do you take as given? |
| Value | Which number, in which unit? |
| Evidence | Which cell of which file, from which run? |

Claims that belong together form an **account**, one file under `accounts/`. Accounts follow
[DAPPER](https://github.com/broadinstitute/dapper), an open model for scientific claims, so other
tools can read them too.

## Ask your agent

> Record that surviving seedlings were taller under blue light. We had one tray per light, so we
> assume the trays were alike.

> What are we assuming in this paper?

## What you decide

The agent drafts. You decide the wording, the scope, and whether the evidence is enough. A traced
number shows where it came from. It does not show that the claim is right.

## What gets checked

`make evidence` opens each file and compares. It fails when the claim's number isn't the one in the
file, or when a file is not the one the run wrote.

The fields in detail: [File formats](accounts-and-evidence.md).
