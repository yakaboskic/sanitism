# Trace a number

A tutorial. You measure twelve plants, count the tall ones with a two-step pipeline, and print the
count in a paper where a click on the number opens the run that produced it.

It needs [uv](https://docs.astral.sh/uv/) and Docker. Start from a new project in git, because the
run record notes which files git ignores:

```bash
uvx sanitism init plant-heights --git
cd plant-heights
```

Every file you add is shown in full, with its path above it.

## 1. The data

```csv title=data/heights.csv
plot,plant,height_cm
A,A1,17.6
A,A2,31.2
A,A3,10.3
A,A4,24.9
B,B1,35.0
B,B2,12.4
B,B3,30.0
B,B4,8.7
C,C1,41.5
C,C2,22.8
C,C3,33.1
C,C4,15.9
```

## 2. The pipeline

A pipeline is a folder under `pipelines/`: the workflow, one tool file per step, and the scripts
those tools run. It is written in [CWL](https://www.commonwl.org/user_guide/), which states every
input, output and container, so another person can run it elsewhere.

The workflow connects two steps. `label` marks each plant as tall or short, and `tally` counts them.

```yaml title=pipelines/plot-heights/workflow.cwl
cwlVersion: v1.2
class: Workflow
label: Heights of plants per plot
inputs:
  measurements: File
  cutoff: float
outputs:
  tallies:
    type: File
    outputSource: tally/tallies
steps:
  label:
    run: tools/label.cwl
    in: {measurements: measurements, cutoff: cutoff}
    out: [labelled]
  tally:
    run: tools/tally.cwl
    in: {labelled: label/labelled}
    out: [tallies]
```

Each step has a tool file that says how to call a script and which file it leaves behind:

```yaml title=pipelines/plot-heights/tools/label.cwl
cwlVersion: v1.2
class: CommandLineTool
baseCommand: python3
requirements:
  DockerRequirement:
    dockerPull: python:3.12-slim
inputs:
  script:
    type: File
    default: {class: File, location: ../scripts/label.py}
    inputBinding: {position: 0}
  measurements:
    type: File
    inputBinding: {position: 1}
  cutoff:
    type: float
    inputBinding: {prefix: --cutoff, position: 2}
outputs:
  labelled:
    type: File
    outputBinding: {glob: labelled.csv}
```

```yaml title=pipelines/plot-heights/tools/tally.cwl
cwlVersion: v1.2
class: CommandLineTool
baseCommand: python3
requirements:
  DockerRequirement:
    dockerPull: python:3.12-slim
inputs:
  script:
    type: File
    default: {class: File, location: ../scripts/tally.py}
    inputBinding: {position: 0}
  labelled:
    type: File
    inputBinding: {position: 1}
outputs:
  tallies:
    type: File
    outputBinding: {glob: tallies.csv}
```

The scripts are ordinary Python. They read what they are given and write into the current folder:

```python title=pipelines/plot-heights/scripts/label.py
"""Label each plant tall or short against a cutoff."""
import argparse
import csv

p = argparse.ArgumentParser()
p.add_argument("measurements")
p.add_argument("--cutoff", type=float, required=True)
a = p.parse_args()

with open(a.measurements) as f, open("labelled.csv", "w") as out:
    out.write("plant,class\n")
    for row in csv.DictReader(f):
        label = "tall" if float(row["height_cm"]) >= a.cutoff else "short"
        out.write(f"{row['plant']},{label}\n")
```

```python title=pipelines/plot-heights/scripts/tally.py
"""Count the plants in each class."""
import csv
import sys
from collections import Counter

with open(sys.argv[1]) as f:
    counts = Counter(row["class"] for row in csv.DictReader(f))

with open("tallies.csv", "w") as out:
    out.write("class,plants\n")
    for label in ("short", "tall"):
        out.write(f"{label},{counts[label]}\n")
    out.write(f"total,{sum(counts.values())}\n")
```

The job file holds the inputs and parameters of one run. Paths are relative to the job file:

```yaml title=pipelines/plot-heights/jobs/all.yml
measurements:
  class: File
  path: ../../../data/heights.csv
cutoff: 30.0
```

## 3. Run it

[Toil](https://toil.readthedocs.io/en/latest/cwl/running.html) runs the workflow. Give the results
a folder of their own, and tell git to ignore it:

```bash
echo '/work/' >> .gitignore
mkdir -p work

uvx --from 'toil[cwl]==9.6.0' toil-cwl-runner --outdir work/first \
  pipelines/plot-heights/workflow.cwl pipelines/plot-heights/jobs/all.yml > work/first.json
```

Toil prints its log to the terminal and the list of outputs to `work/first.json`. Run it a second
time into another folder, to find out whether the result is reproducible:

```bash
uvx --from 'toil[cwl]==9.6.0' toil-cwl-runner --outdir work/second \
  pipelines/plot-heights/workflow.cwl pipelines/plot-heights/jobs/all.yml > work/second.json
```

## 4. Record the run

```bash
uvx sanitism runs record plot-heights \
  --job pipelines/plot-heights/jobs/all.yml \
  --outputs work/first.json \
  --repeat work/second.json \
  --runner-version 9.6.0 \
  --publish tallies=shared/tables/tallies.csv
```

```
  → pipelines/plot-heights/runs/2026-12-15-a.yaml  (plot-heights/2026-12-15-a, code_version 5f8e652a6d1a)
    measurements     2654809ac9c9  repo:data/heights.csv
    tallies          476f4157903b  local:work/first/tallies.csv, repo:shared/tables/tallies.csv
    reproduced: 2 runs, identical
```

This hashes every input and output, notes the parameters, the containers and the version of the
code, and writes it all to `pipelines/plot-heights/runs/`. `--publish` copies the output named
`tallies` into the repository, because the paper will print it. `--runner-version` is needed here
because `uvx` leaves no `toil-cwl-runner` on your path to ask.

The run now has a name: the pipeline, today's date and a letter.

## 5. Say what you claim

An account lists your claims and what each one rests on. It is a
[DAPPER](https://github.com/broadinstitute/dapper) document, so pin the DAPPER release first:

```bash
uvx sanitism accounts install
```

This also installs the project's Python environment, manim included. If your machine lacks manim's
system libraries, follow [Without manim](getting-started.md#without-manim) instead.

Each number needs its exact place in the file. DAPPER finds it for you, given a spreadsheet-style
cell:

```bash
uv run dapper locate_in_data shared/tables/tallies.csv --cell B3
```

```yaml
value_text: '5'
byte_start: 26
byte_length: 1
selector: cell=3,2
media_type: text/csv
```

Checksums, sizes and the code version are in the run record from step 4, except the workflow
file's size, which `wc -c` prints. If you copied the files above exactly, yours match these:

```yaml title=accounts/growth/heights.yaml
# What we claim about plant heights, and what each claim rests on.
files:
- id: urn:draft:file-measurements
  filename: heights.csv
  sha256: 2654809ac9c945b8bdf89f4ce219a8939f2aeabd6e70bf00c5f416c1adac4e35
  size_in_bytes: 140
  location: data/heights.csv
  description: Height of each plant, as measured.
- id: urn:draft:file-tallies
  filename: tallies.csv
  sha256: 476f4157903bb35872f8474677ae5b2ecef979069e45b575be04e4353b02abbb
  size_in_bytes: 37
  location: shared/tables/tallies.csv
  description: Plants per height class.
- id: urn:draft:file-workflow
  filename: workflow.cwl
  sha256: 2869e7befa3eb16cc0ffbb4968ba169192cf22114e95cbb5189cd81a8eb98fa4
  size_in_bytes: 381
  location: pipelines/plot-heights/workflow.cwl

# The pipeline, and the run that used one file and wrote the other.
pipelines:
- id: urn:draft:pipe
  name: Heights of plants per plot
  definition: urn:draft:file-workflow
  workflow_language: EDAM:format_3857    # CWL
  language_version: v1.2
  code_version: 5f8e652a6d1a61d2e49fa7b3fb67260cc80ceeec
  origin: AUTHORS
activities:
- id: urn:draft:run
  name: Run plot-heights
  pipeline: urn:draft:pipe
  code_version: 5f8e652a6d1a61d2e49fa7b3fb67260cc80ceeec
  software_name: toil-cwl-runner
  software_version: 9.6.0
  command: toil-cwl-runner pipelines/plot-heights/workflow.cwl pipelines/plot-heights/jobs/all.yml
- id: urn:draft:record
  name: Authoring of the plant-heights account
used_edges:
- subject: urn:draft:run
  predicate: prov:used
  object: urn:draft:file-measurements
  port: measurements
was_generated_by_edges:
- subject: urn:draft:file-tallies
  predicate: prov:wasGeneratedBy
  object: urn:draft:run
  port: tallies

# Where each number is, to the byte.
value_locators:
- id: urn:draft:loc-tall
  file: urn:draft:file-tallies
  value_text: '5'
  byte_start: 26
  byte_length: 1
  selector: cell=3,2
  media_type: text/csv
- id: urn:draft:loc-total
  file: urn:draft:file-tallies
  value_text: '12'
  byte_start: 34
  byte_length: 2
  selector: cell=4,2
  media_type: text/csv

# The claims. A score's name is the name the manuscript uses.
propositions:
- id: urn:draft:prop-tall
  statement: Some plants reach 30 cm.
  proposition_kind: RESULT
- id: urn:draft:prop-total
  statement: The plots hold a defined number of plants.
  proposition_kind: RESULT
claim_scores:
- id: urn:draft:score-tall
  name: plants_tall
  score_kind: COUNT
  value: 5
  metric: plants
  unit: plants
  interpretation: Plants at or above 30 cm.
  value_locators: [urn:draft:loc-tall]
- id: urn:draft:score-total
  name: plants_total
  score_kind: COUNT
  value: 12
  metric: plants
  unit: plants
  interpretation: Plants measured in all plots.
  value_locators: [urn:draft:loc-total]
claims:
- id: urn:draft:claim-tall
  proposition: urn:draft:prop-tall
  has_score: [urn:draft:score-tall]
  was_generated_by: urn:draft:run
  was_attributed_to: [urn:example:person:ada]
  was_derived_from: [urn:draft:file-tallies]
  source_locator: class=tall
- id: urn:draft:claim-total
  proposition: urn:draft:prop-total
  has_score: [urn:draft:score-total]
  was_generated_by: urn:draft:run
  was_attributed_to: [urn:example:person:ada]
  was_derived_from: [urn:draft:file-tallies]
  source_locator: class=total

# The account: which claims belong together, and who makes them.
scientific_accounts:
- id: urn:draft:account
  name: Plant heights
  account_kind: REPORT
  component_claims: [urn:draft:claim-tall, urn:draft:claim-total]
  was_generated_by: urn:draft:record
  was_attributed_to: [urn:example:person:ada]
  context: Plants in three plots, measured once.
```

It is long for two numbers, because each record states one fact. [Accounts](accounts.md) goes
through the parts, and a coding agent can draft most of it from the run record.

## 6. Check and export

```bash
make evidence
```

```
  accounts/growth/heights.yaml
    warning: [DAPPER] growth/heights#record: Activity 'Authoring of the plant-heights account' declares no inputs
    checked: 2 value locator(s), 2 file(s) against run records, 3 repo: location(s)
  PASS: 1 account(s), 0 error(s), 1 warning(s)
  → shared/evidence.json  (15 objects, 2 variables, 3 files; DAPPER 0.3.4)
```

`lint` re-reads the files: the bytes at each place must be the number you claim, and every checksum
must match the run record. The one warning says that writing the account has no listed inputs, which
is fine. `export` then writes `shared/evidence.json` for the paper to read.

## 7. Print it

Declare the two numbers and the table under the names the account uses:

```yaml title=shared/manifest.yaml
variables:
  plants_tall:
    value: 5
  plants_total:
    value: 12

tables:
  heights:
    source: tables/tallies.csv
```

Point the manuscript at the evidence file, with a line above `imports:` in
`docs/src/manuscript/manifest.yaml`:

```yaml
evidence: ../../../shared/evidence.json
imports:
  - from: ../../../shared
```

And write the sentence:

```markdown title=docs/src/manuscript/docs/results.md
# Results <!-- \label{sec:results} -->

Of {{plants_total}} plants, {{plants_tall}} reached 30 cm
\dapper{growth/heights#claim-tall}, which is
{{op: 100 * plants_tall / plants_total :.0f}}%.

{{tab:heights}}
```

```bash
make docs-html VERSION=manuscript
```

Open `docs/out/manuscript/html/index.html`. The 5 and the 12 are marked as traced, and a click
shows the claim, the cell, the file and the run. The 42% is marked as computed from traced numbers,
and shows the division. The table has its own link to the run that wrote it.

![The review page: the results sentence with marked numbers, and the panel for 5 showing its claim, file and run.](../site/shots/review-page.jpg)

## 8. Try to break it

Change `value: 5` to `value: 6` in `shared/manifest.yaml` and run the check:

```bash
uv run document-sanity check manuscript --no-pdf --root docs
```

```
✗ refs     1 unresolved reference(s)
    src/manuscript/manifest.yaml  variables.plants_tall: 6 here, 5 in the evidence file (growth/heights#claim-tall)
```

Edit `shared/tables/tallies.csv` instead, and `make evidence` fails, because the file no longer has
the checksum its run recorded.

## Next

- [Pipelines](pipelines.md): clusters, parameters and reruns.
- [Review page](review-page.md): what the marks mean, and how to publish without them.
