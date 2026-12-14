cwlVersion: v1.2
class: CommandLineTool
baseCommand: python3
requirements:
  DockerRequirement:
    dockerPull: python:3.12-slim
inputs:
  script:
    type: File
    default: {class: File, location: ../scripts/pick.py}
    inputBinding: {position: 0}
  labelled:
    type: File
    inputBinding: {position: 1}
  n:
    type: int
    inputBinding: {prefix: --n, position: 2}
  seed:
    type: int
    inputBinding: {prefix: --seed, position: 3}
outputs:
  picked:
    type: File
    outputBinding: {glob: picked.csv}
