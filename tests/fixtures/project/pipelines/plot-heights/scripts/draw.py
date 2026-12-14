"""Chart the sampled heights against the cutoff, as SVG (an invented example)."""
import argparse
import csv

p = argparse.ArgumentParser()
p.add_argument("picked")
p.add_argument("--cutoff", type=float, required=True)
a = p.parse_args()
with open(a.picked) as f:
    rows = list(csv.DictReader(f))
bars = "".join(
    f'<rect x="{10 * i}" y="{100 - float(r["height_cm"])}" width="8" height="{r["height_cm"]}"/>'
    for i, r in enumerate(rows))
line = f'<line x1="0" x2="{10 * len(rows)}" y1="{100 - a.cutoff}" y2="{100 - a.cutoff}" stroke="red"/>'
with open("chart.svg", "w") as out:
    out.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {10 * len(rows)} 100">{bars}{line}</svg>\n')
