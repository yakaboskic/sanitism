# Working with agents

How a coding agent learns the rules of a sanitism project, and where it can read these pages.

## Read the docs as text

| Address | Holds |
|---|---|
| [`/llms.txt`](https://sanitism.dev/llms.txt) | every page, with one line on what it covers |
| [`/llms-full.txt`](https://sanitism.dev/llms-full.txt) | all pages in one file |
| `/docs/<page>.md` | one page as Markdown |

They are built from the same files as this site, so they always match it.

## Skills

`sanitism init` installs a skill for each building tool, in `.claude/skills/` for Claude Code and in
`.agents/skills/` for other agents:

| Skill | Covers |
|---|---|
| `/document-sanity` | papers: Markdown, numbers, figures, citations, Word, versions, checks |
| `/presentation-sanity` | talks: slides, posts, animations, export, deployment |

`sanitism update` refreshes both. Pipelines, run records and accounts have no skill yet: point the
agent at [Pipelines](pipelines.md) and [Accounts](accounts.md).

## Rules for an agent

1. Read the root `AGENTS.md` first, then the skill for the side you are working on.
2. The repository root is not a project of either tool. Use `--root docs` or `--root present`, and
   don't run `init` in an existing project.
3. Never invent provenance: no guessed `source`, `command`, checksum, byte offset, claim or
   `\dapper{}` handle. Copy checksums from the run record, places from `dapper locate_in_data`, and
   handles from `shared/evidence.json`.
4. Never edit a generated file: `pipelines/*/runs/*.yaml`, `shared/evidence.json`, `docs/out/`,
   `site/`.
5. When a check fails, fix the source. Don't change an account to match a manuscript: find out which
   of them is wrong.
6. Ask the person before you state a new claim, change what a claim says, or publish anything.
7. Run `make evidence` (if there are accounts) and `make check` before you say that the work is done.

## Asking for work

| Ask | What the agent does |
|---|---|
| "Turn this script into a pipeline" | workflow, tool files and a small job file; validate; run it |
| "Record the last run and publish the table" | `sanitism runs record … --publish` |
| "Draft an account for the numbers in the abstract" | copies checksums from the run record, locates each value, leaves the statements for you to confirm |
| "Which numbers in the results are not traced?" | builds the review page and lists them |
