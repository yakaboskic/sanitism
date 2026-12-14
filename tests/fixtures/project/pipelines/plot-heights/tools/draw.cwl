cwlVersion: v1.2
class: CommandLineTool
baseCommand: python3
requirements:
  DockerRequirement:
    dockerPull: python:3.12-slim
inputs:
  script:
    type: File
    default: {class: File, location: ../scripts/draw.py}
    inputBinding: {position: 0}
  picked:
    type: File
    inputBinding: {position: 1}
  cutoff:
    type: float
    inputBinding: {prefix: --cutoff, position: 2}
outputs:
  chart:
    type: File
    outputBinding: {glob: chart.svg}
