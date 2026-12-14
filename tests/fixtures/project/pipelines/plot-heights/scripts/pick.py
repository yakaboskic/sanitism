"""A seeded sample of labelled plants (an invented example)."""
import argparse
import csv
import random

p = argparse.ArgumentParser()
p.add_argument("labelled")
p.add_argument("--n", type=int, required=True)
p.add_argument("--seed", type=int, required=True)
a = p.parse_args()
with open(a.labelled) as f:
    rows = list(csv.DictReader(f, delimiter="\t"))
rows = random.Random(a.seed).sample(rows, min(a.n, len(rows)))
with open("picked.csv", "w", newline="") as out:
    w = csv.DictWriter(out, fieldnames=["plot", "plant", "height_cm", "class"])
    w.writeheader()
    w.writerows(rows)
