"""Every measured seedling, with each group's mean and its confidence interval."""
import argparse
import csv

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

p = argparse.ArgumentParser()
p.add_argument("measurements")
p.add_argument("--confidence", type=float, required=True)
a = p.parse_args()

INK, MUTED = "#191919", "#666666"
COLOR = {"white": "#9c9c9c", "blue": "#257de0"}

heights = {"white": [], "blue": []}
with open(a.measurements) as f:
    for row in csv.DictReader(f):
        if row["height_cm"].strip():
            heights[row["light"]].append(float(row["height_cm"]))

# Sideways steps by rank, so that neighbouring heights never cover each other.
OFFSETS = np.array([-0.14, 0.0, 0.14, -0.07, 0.07])

fig, ax = plt.subplots(figsize=(4.6, 3.8))
for x, (light, v) in enumerate(heights.items()):
    v = np.sort(v)
    ax.scatter(x + OFFSETS[np.arange(len(v)) % len(OFFSETS)], v, s=36, color=COLOR[light],
               edgecolor="white", linewidth=1, zorder=2)
    mean = v.mean()
    half = stats.t.ppf((1 + a.confidence) / 2, len(v) - 1) * stats.sem(v)
    ax.errorbar(x + 0.27, mean, yerr=half, fmt="D", color=INK, markersize=6,
                linewidth=1.6, capsize=4, zorder=3)
    ax.text(x + 0.33, mean, f"{mean:.1f}", va="center", color=INK, fontsize=10)

ax.set_xticks([0, 1], [f"{k.capitalize()} light\n(n = {len(v)})" for k, v in heights.items()])
ax.set_xlim(-0.4, 1.6)
ax.set_ylabel("Height after three weeks (cm)", color=INK)
ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
ax.set_axisbelow(True)
ax.spines[["top", "right", "left"]].set_visible(False)
ax.spines["bottom"].set_color(MUTED)
ax.tick_params(length=0, colors=INK)
fig.savefig("height_by_light.png", dpi=300, bbox_inches="tight", metadata={"Software": None})
