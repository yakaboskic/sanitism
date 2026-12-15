cwlVersion: v1.2
class: CommandLineTool
baseCommand: python3
requirements:
  DockerRequirement:
    dockerPull: quay.io/biocontainers/seaborn:0.13.2
  EnvVarRequirement:
    envDef:
      MPLCONFIGDIR: $(runtime.tmpdir)
inputs:
  script:
    type: File
    default: {class: File, location: ../scripts/plot.py}
    inputBinding: {position: 0}
  measurements:
    type: File
    inputBinding: {position: 1}
  confidence:
    type: float
    inputBinding: {prefix: --confidence, position: 2}
outputs:
  figure:
    type: File
    outputBinding: {glob: height_by_light.png}
