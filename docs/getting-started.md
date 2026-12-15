# Getting started

You need [uv](https://docs.astral.sh/uv/), Docker, and a coding agent such as Claude Code or Codex.

## 1. Make a project

```bash
uvx sanitism init my-project --git
cd my-project
```

## 2. Ask your data a question

Copy your data into `data/`, open your agent in the project and ask, in your own words:

> My measurements are in data/seedlings.csv: heights after three weeks under white or blue light. Do
> seedlings grow taller under blue light? I want the answer in the results, with a figure.

The agent already has its instructions: `init` installed them with the project.

## 3. Answer its questions

![Seedling heights under white and blue light, with the mean of each group.](../site/figures/seedlings.png)

The agent runs the analysis and comes back with an answer and a figure. Then it asks what only you
know:

- Why are two heights missing?
- How were the seedlings assigned to a light?
- Is this what you want to claim?

Your answers become the claim's scope and assumptions.

## 4. Read the result

![The paper, with the number 2.88 selected and a panel that shows its claim, the run and the table cell.](../site/shots/review-page.jpg)

Open `docs/out/manuscript/html/index.html` and click a number to see where it came from.

Next: [Bring your data](data.md).

## Optional installs

| For | Install |
|---|---|
| Talks | Node |
| PDFs | TeX (`pdflatex`, `bibtex`) |
| manim animations | ffmpeg, cairo, pango and TeX |

### Without manim

If the Python install stops at manim, leave it out:

```bash
uv sync --no-default-groups --group accounts
export UV_NO_SYNC=1    # in each new terminal
```

Before the project has accounts, drop `--group accounts`.
