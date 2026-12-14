"""Label each plant short, medium or tall against a cutoff (an invented example)."""
import argparse
import csv

p = argparse.ArgumentParser()
p.add_argument("measurements")
p.add_argument("--cutoff", type=float, required=True)
a = p.parse_args()
with open(a.measurements) as f, open("labelled.tsv", "w", newline="") as out:
    w = csv.writer(out, delimiter="\t")
    w.writerow(["plot", "plant", "height_cm", "class"])
    for r in csv.DictReader(f, delimiter="\t"):
        h = float(r["height_cm"])
        c = "tall" if h >= a.cutoff else "medium" if h >= a.cutoff / 2 else "short"
        w.writerow([r["plot"], r["plant"], r["height_cm"], c])
