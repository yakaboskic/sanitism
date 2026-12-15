"""Compare seedling height under blue and white light (Welch's t, two-sided).

Seedlings without a height are left out and counted in `not_measured`.
"""
import argparse
import csv

import numpy as np
from scipy import stats

p = argparse.ArgumentParser()
p.add_argument("measurements")
p.add_argument("--confidence", type=float, required=True)
a = p.parse_args()

heights = {"white": [], "blue": []}
blank = {"white": 0, "blue": 0}
with open(a.measurements) as f:
    for row in csv.DictReader(f):
        if row["height_cm"].strip():
            heights[row["light"]].append(float(row["height_cm"]))
        else:
            blank[row["light"]] += 1

with open("light_groups.csv", "w") as out:
    out.write("light,measured,not_measured,mean_cm,sd_cm\n")
    for light, v in heights.items():
        out.write(f"{light},{len(v)},{blank[light]},{np.mean(v):.2f},{np.std(v, ddof=1):.2f}\n")

test = stats.ttest_ind(heights["blue"], heights["white"], equal_var=False)
low, high = test.confidence_interval(a.confidence)
with open("light_comparison.csv", "w") as out:
    out.write("quantity,value\n")
    out.write(f"difference_cm,{np.mean(heights['blue']) - np.mean(heights['white']):.2f}\n")
    out.write(f"ci_low_cm,{low:.2f}\n")
    out.write(f"ci_high_cm,{high:.2f}\n")
    out.write(f"t,{test.statistic:.2f}\n")
    out.write(f"df,{test.df:.1f}\n")
    out.write(f"p_value,{test.pvalue:.2g}\n")
