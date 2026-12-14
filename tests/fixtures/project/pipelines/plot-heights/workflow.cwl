cwlVersion: v1.2
class: Workflow
label: Heights of plants per plot
doc: >-
  Labels each plant short, medium or tall against a cutoff, counts the plants
  per class, picks a seeded sample and charts it. An invented example for the
  sanitism tests.
inputs:
  measurements: File
  cutoff: float
  sample_size: int
  seed: int
outputs:
  tallies:
    type: File
    outputSource: tally/tallies
  picked:
    type: File
    outputSource: pick/picked
  chart:
    type: File
    outputSource: draw/chart
steps:
  label:
    run: tools/label.cwl
    in: {measurements: measurements, cutoff: cutoff}
    out: [labelled]
  tally:
    run: tools/tally.cwl
    in: {labelled: label/labelled}
    out: [tallies]
  pick:
    run: tools/pick.cwl
    in: {labelled: label/labelled, n: sample_size, seed: seed}
    out: [picked]
  draw:
    run: tools/draw.cwl
    in: {picked: pick/picked, cutoff: cutoff}
    out: [chart]
