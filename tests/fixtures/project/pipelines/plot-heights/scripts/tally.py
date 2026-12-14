"""Count the plants in each class (an invented example)."""
import csv
import sys
from collections import Counter

with open(sys.argv[1]) as f:
    counts = Counter(r["class"] for r in csv.DictReader(f, delimiter="\t"))
with open("tallies.tsv", "w") as out:
    out.write("class\tplants\n")
    for c in ("short", "medium", "tall"):
        out.write(f"{c}\t{counts[c]}\n")
    out.write(f"total\t{sum(counts.values())}\n")
