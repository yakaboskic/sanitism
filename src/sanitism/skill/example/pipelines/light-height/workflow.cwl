cwlVersion: v1.2
class: Workflow
label: Seedling height under white and blue light
inputs:
  measurements: File
  confidence: float
outputs:
  groups:
    type: File
    outputSource: compare/groups
  comparison:
    type: File
    outputSource: compare/comparison
  figure:
    type: File
    outputSource: plot/figure
steps:
  compare:
    run: tools/compare.cwl
    in: {measurements: measurements, confidence: confidence}
    out: [groups, comparison]
  plot:
    run: tools/plot.cwl
    in: {measurements: measurements, confidence: confidence}
    out: [figure]
