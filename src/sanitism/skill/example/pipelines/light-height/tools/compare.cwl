cwlVersion: v1.2
class: CommandLineTool
baseCommand: python3
requirements:
  DockerRequirement:
    dockerPull: quay.io/biocontainers/seaborn:0.13.2
inputs:
  script:
    type: File
    default: {class: File, location: ../scripts/compare.py}
    inputBinding: {position: 0}
  measurements:
    type: File
    inputBinding: {position: 1}
  confidence:
    type: float
    inputBinding: {prefix: --confidence, position: 2}
outputs:
  groups:
    type: File
    outputBinding: {glob: light_groups.csv}
  comparison:
    type: File
    outputBinding: {glob: light_comparison.csv}
