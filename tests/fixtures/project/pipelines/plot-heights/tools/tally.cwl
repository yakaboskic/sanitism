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
    outputBinding: {glob: tallies.tsv}
