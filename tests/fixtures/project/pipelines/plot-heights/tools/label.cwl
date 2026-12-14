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
    outputBinding: {glob: labelled.tsv}
