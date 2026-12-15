"""Draw the site's figures: `python3 figures/draw.py` writes site/figures/*.svg. System fonts only.

Each figure has two drawings: NAME.svg runs across, NAME-tall.svg runs down, for
phones. The tall one is 360 wide, so its text shows at about its real size."""
import math
import re
from pathlib import Path
from html import escape as e
OUT = Path(__file__).resolve().parent.parent / "site/figures"
INK, MUT, RULE, THR, MARK, SRC, CAN, CI, CM = "#172033", "#566175", "#c3cedb", "#2563a8", "#ffe14d", "#eef2f7", "#172033", "#e6eaf0", "#9aa8bd"
SERIF, MONO = "Georgia, 'Times New Roman', serif", "Menlo, Consolas, monospace"
def t(x, y, s, size=17, fill=INK, font=SERIF, anchor="start", weight=400, extra=""):
    return f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" {extra}>{e(s)}</text>'
def box(x, y, w, h, fill="#fff", stroke=RULE, r=8, sw=1.5, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'
def arrow(d, color=MUT, w=2, extra=""):
    """A line with a solid tip. `d` is one segment, M then H, V or C, and the tip ends where `d` does.

    The line itself stops at the back of the tip, so a curve has finished bending there."""
    c, n = re.search("[HVC]", d)[0], [float(v) for v in re.findall(r"-?[\d.]+", d)]
    x, y = {"H": (n[-1], n[1]), "V": (n[0], n[-1]), "C": (n[-2], n[-1])}[c]
    px, py = (n[-4], n[-3]) if c == "C" else (n[0], n[1])  # where the line comes from at its end
    far = math.hypot(x - px, y - py)
    ux, uy, size, half = (x - px) / far, (y - py) / far, 5 * w, 2.1 * w
    bx, by = x - ux * size, y - uy * size
    if c == "C":
        n[-4:] = [px - ux * size, py - uy * size, bx, by]
        line = "M{:g} {:g}C{:g} {:g} {:g} {:g} {:g} {:g}".format(*n)
    else:
        line = f"M{n[0]:g} {n[1]:g}L{bx:g} {by:g}"
    tip = f"M{x:g} {y:g}L{bx-uy*half:g} {by+ux*half:g}L{bx+uy*half:g} {by-ux*half:g}Z"
    return (f'<path d="{line}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" {extra}/>'
            f'<path d="{tip}" fill="{color}" stroke="{color}" stroke-linejoin="round"/>')
def hl(x, y, s, size=17, pad=4, anchor="start", font=SERIF, weight=400, fill=MARK, ink=INK):
    w = len(s) * size * (0.6 if font == MONO else 0.53) + 2 * pad
    left = x if anchor == "start" else x - w / 2
    return f'<rect x="{left:.0f}" y="{y-size*0.92:.0f}" width="{w:.0f}" height="{size*1.25:.0f}" rx="3" fill="{fill}"/>' + t(round(left + w / 2), y, s, size, ink, font, "middle", weight)
def doc(x, y, w, h, fold=14):
    return (f'<path d="M{x} {y}H{x+w-fold}L{x+w} {y+fold}V{y+h}H{x}Z" fill="#fff" stroke="{RULE}" stroke-width="1.5"/>'
            f'<path d="M{x+w-fold} {y}V{y+fold}H{x+w}" fill="none" stroke="{RULE}" stroke-width="1.5"/>')
def lines(x, y, ws, gap=13):
    return "".join(f'<rect x="{x}" y="{y+i*gap}" width="{w}" height="4" rx="2" fill="#dbe2ea"/>' for i, w in enumerate(ws))
def save(name, w, h, title, *parts):
    (OUT / name).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img"><title>{e(title)}</title>\n<rect width="{w}" height="{h}" fill="#fff"/>\n' + "\n".join(parts) + "\n</svg>\n")

# --- the pipeline -----------------------------------------------------------
save("pipeline.svg", 640, 330, "The analysis as a pipeline",
  doc(24, 108, 132, 84), t(90, 146, "seedlings.csv", 14, INK, MONO, "middle"), t(90, 170, "your data", 15, MUT, SERIF, "middle"),
  arrow("M160 136C196 136 190 82 222 82"), arrow("M160 164C196 164 190 218 222 218"),
  box(228, 50, 124, 64, SRC, THR), t(290, 80, "compare", 18, INK, SERIF, "middle"), t(290, 100, "one script", 14, MUT, SERIF, "middle"),
  box(228, 186, 124, 64, SRC, THR), t(290, 216, "plot", 18, INK, SERIF, "middle"), t(290, 236, "one script", 14, MUT, SERIF, "middle"),
  arrow("M356 82H420"), arrow("M356 218H420"),
  doc(428, 36, 188, 92), t(442, 62, "difference_cm", 14, MUT, MONO), hl(558, 62, "2.88", 14, font=MONO),
  t(442, 86, "ci_low_cm", 14, MUT, MONO), t(562, 86, "1.32", 14, INK, MONO), t(442, 110, "ci_high_cm", 14, MUT, MONO), t(562, 110, "4.44", 14, INK, MONO),
  doc(428, 158, 188, 120),
  "".join(f'<circle cx="{476+dx}" cy="{y}" r="4" fill="#9a9a9a"/>' for dx, y in ((0,254),(10,248),(-10,243),(4,236),(-6,229),(12,226),(0,214))),
  "".join(f'<circle cx="{560+dx}" cy="{y}" r="4" fill="#2479e0"/>' for dx, y in ((0,236),(-10,228),(10,214),(-4,208),(6,203),(-12,199),(0,178))),
  f'<path d="M444 264H600" stroke="{MUT}" stroke-width="1.5"/>',
  f'<path d="M24 296l7 7 13-15" fill="none" stroke="#1c7c43" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
  t(54, 303, "Run twice, identical files. Recorded.", 17, INK))

# --- the claim object -------------------------------------------------------
W = {'claim': ['Surviving seedlings under blue light', 'were on average taller than those', 'under white light.'], 'y1': 146, 'scope': ['Seedlings alive after three weeks'], 'y2': 216, 'assume': ['The two trays, one per light, were', 'alike apart from the light'], 'y3': 312}
def wrap(x, y, rows, size=18, lead=25, fill=CI): return "".join(t(x, y + i * lead, r, size, fill) for i, r in enumerate(rows))
save("claim.svg", 640, 390, "A claim and its evidence",
  box(20, 20, 362, 350, CAN, CAN, 14),
  t(42, 52, "Claim", 15, CM), wrap(42, 80, W["claim"]),
  f'<path d="M42 {W["y1"]}H360" stroke="#33405a"/>', t(42, W["y1"]+26, "Scope", 15, CM), wrap(42, W["y1"]+50, W["scope"], 17, 23),
  f'<path d="M42 {W["y2"]}H360" stroke="#33405a"/>', t(42, W["y2"]+26, "Assumption", 15, CM), wrap(42, W["y2"]+50, W["assume"], 17, 23),
  f'<path d="M42 {W["y3"]}H360" stroke="#33405a"/>', t(42, W["y3"]+30, "Value", 15, CM), hl(96, W["y3"]+31, "2.88", 19), t(150, W["y3"]+31, "cm", 18, CI),
  arrow(f"M382 {W['y3']+25}C430 {W['y3']+25} 400 72 440 72", THR, 2.5),
  doc(448, 30, 172, 84), t(462, 58, "Table", 17), t(462, 80, "light_comparison", 13, MUT, MONO), t(462, 99, "row 2, column 2", 13, MUT, MONO),
  arrow("M534 118V158", THR, 2.5),
  box(448, 166, 172, 84, SRC, THR), t(462, 194, "Pipeline run", 17), t(462, 216, "light-height", 13, MUT, MONO), t(462, 235, "2026-12-15-a", 13, MUT, MONO),
  arrow("M534 254V294", THR, 2.5),
  doc(448, 302, 172, 64), t(462, 330, "Your data", 17), t(462, 352, "seedlings.csv", 13, MUT, MONO))

# --- sharing ------------------------------------------------------------------
def person(x, y, c): return f'<circle cx="{x}" cy="{y}" r="17" fill="{c}"/><path d="M{x-32} {y+58}C{x-32} {y+18} {x+32} {y+18} {x+32} {y+58}Z" fill="{c}"/>'
rows = [("data/", "measurements"), ("pipelines/", "analyses, runs"), ("accounts/", "claims"), ("docs/", "the paper"), ("present/", "the talk")]
save("share.svg", 640, 360, "One repository, shared",
  person(64, 130, THR), t(64, 216, "You", 18, INK, SERIF, "middle"),
  person(576, 130, "#7a8699"), t(576, 216, "Colleague", 18, INK, SERIF, "middle"),
  box(176, 36, 288, 236, "#fff", INK, 12, 2), t(198, 70, "seedlings", 18, INK, MONO, weight=700),
  "".join(t(198, 106 + i*34, a, 16, THR, MONO) + t(322, 106 + i*34, b, 17, MUT) for i, (a, b) in enumerate(rows)),
  arrow("M112 138H166", THR, 2.5), arrow("M528 138H474", THR, 2.5), arrow("M166 168H112", THR, 2.5), arrow("M474 168H528", THR, 2.5),
  f'<path d="M180 318l7 7 13-15" fill="none" stroke="#1c7c43" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
  t(212, 325, "Rerun it. The numbers match.", 18))

# --- copies, and one source -----------------------------------------------------
def out(x, y, name, num, bad=False):
    return doc(x, y, 150, 80) + t(x+14, y+28, name, 17) + lines(x+14, y+42, [60]) + hl(x+14, y+68, num, 16, fill="#f6c9c4" if bad else MARK) + lines(x+72, y+60, [56])
names = ["Paper", "Talk", "Proposal"]
save("copies.svg", 560, 340, "Copied numbers drift",
  doc(30, 118, 170, 104), t(46, 150, "result_v3.csv", 15, INK, MONO), hl(46, 190, "2.88", 20),
  *[arrow(f"M208 170C290 170 280 {60+i*110} 372 {60+i*110}", MUT, 2, extra='stroke-dasharray="5 6"') for i in range(3)],
  out(382, 20, "Paper", "2.88"), out(382, 130, "Talk", "3.1", True), out(382, 240, "Proposal", "2.9", True),
  t(115, 250, "copied by hand", 16, MUT, SERIF, "middle"))
save("source.svg", 560, 340, "One claim, cited everywhere",
  box(30, 92, 190, 104, CAN, CAN, 14), t(50, 124, "Claim", 16, CM), hl(50, 162, "2.88", 22), t(114, 162, "cm taller", 18, CI),
  *[arrow(f"M374 {60+i*110}C290 {60+i*110} 300 144 230 144", THR, 2.5) for i in range(3)],
  arrow("M125 200V242", THR, 2.5), doc(58, 250, 134, 56), t(125, 284, "your data", 16, INK, SERIF, "middle"),
  out(382, 20, "Paper", "2.88"), out(382, 130, "Talk", "2.88"), out(382, 240, "Proposal", "2.88"))

# --- docs: the whole way -------------------------------------------------------
def step(x, title, sub, dark=False):
    f, s, a, b = (CAN, CAN, CI, CM) if dark else (SRC, THR, INK, MUT)
    return box(x, 60, 132, 84, f, s, 10) + t(x+66, 98, title, 19, a, SERIF, "middle") + t(x+66, 122, sub, 15, b, SERIF, "middle")
save("story.svg", 720, 250, "From data to story",
  step(20, "Data", "you bring it"), step(198, "Pipeline", "the agent runs it"), step(376, "Claim", "you decide it", True), step(554, "Story", "paper and talk"),
  *[arrow(f"M{x} 102H{x+38}", THR, 2.5) for x in (156, 334, 512)],
  arrow("M620 150C620 220 86 220 86 152", MUT, 2, extra='stroke-dasharray="5 6"'),
  t(353, 232, "follow any number back to the data", 17, MUT, SERIF, "middle"))

# --- docs: where data lives ------------------------------------------------------
save("data.svg", 640, 250, "Small data in the repository, large data outside it",
  box(24, 30, 270, 190, "#fff", INK, 12, 2), t(44, 62, "Your repository", 18, INK),
  doc(44, 84, 104, 58), t(96, 118, "small.csv", 14, INK, MONO, "middle"),
  doc(168, 84, 104, 58), t(220, 110, "run", 14, INK, MONO, "middle"), t(220, 129, "record", 14, INK, MONO, "middle"),
  t(44, 176, "holds small files, and the", 16, MUT), t(44, 198, "fingerprint of large ones", 16, MUT),
  arrow("M276 113H400", THR, 2.5), t(340, 100, "SHA-256", 14, THR, MONO, "middle"),
  box(410, 30, 206, 190, SRC, RULE, 12), t(430, 62, "Lab storage", 18, INK),
  doc(430, 84, 150, 58), t(505, 118, "cohort.tsv", 14, INK, MONO, "middle"),
  t(430, 176, "large or private files", 16, MUT), t(430, 198, "stay where they are", 16, MUT))

# --- docs: when something changes -------------------------------------------------
save("change.svg", 640, 264, "When the data changes",
  doc(24, 70, 130, 70), t(89, 100, "seedlings.csv", 13, INK, MONO, "middle"), t(89, 123, "corrected", 15, "#a8322a", SERIF, "middle"),
  arrow("M160 105H206", THR, 2.5), box(214, 70, 120, 70, SRC, THR), t(274, 110, "Run again", 17, INK, SERIF, "middle"),
  arrow("M340 105H386", THR, 2.5), box(394, 40, 222, 130, CAN, CAN, 14),
  t(414, 72, "The check", 16, CM), t(414, 102, "claim says", 17, CI), hl(508, 102, "2.88", 17), t(414, 134, "file says", 17, CI), hl(508, 134, "2.62", 17, fill="#f6c9c4"),
  t(24, 216, "The agent updates the claim, the paper and the talk,", 17), t(24, 238, "and tells you whether the claim still holds.", 17))


# === the same figures, running down, for phones ====================================
def tick(x, y): return f'<path d="M{x} {y}l7 7 13-15" fill="none" stroke="#1c7c43" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
def down(x, y, n=26, color=THR, w=2.5): return arrow(f"M{x} {y}V{y+n}", color, w)

def dots(x, y, pts, c): return "".join(f'<circle cx="{x+dx}" cy="{y+dy}" r="3.5" fill="{c}"/>' for dx, dy in pts)
save("pipeline-tall.svg", 360, 470, "The analysis as a pipeline",
  doc(112, 16, 136, 76), t(180, 50, "seedlings.csv", 14, INK, MONO, "middle"), t(180, 74, "your data", 15, MUT, SERIF, "middle"),
  arrow("M160 98C160 124 94 112 94 138"), arrow("M200 98C200 124 266 112 266 138"),
  *[box(x, 146, 124, 64, SRC, THR) + t(x+62, 176, a, 18, INK, SERIF, "middle") + t(x+62, 196, "one script", 14, MUT, SERIF, "middle") for x, a in ((32, "compare"), (204, "plot"))],
  down(94, 216, 32, MUT, 2), down(266, 216, 32, MUT, 2),
  doc(12, 256, 164, 132), t(20, 290, "difference_cm", 13, MUT, MONO), hl(128, 290, "2.88", 13, font=MONO),
  t(20, 324, "ci_low_cm", 13, MUT, MONO), t(132, 324, "1.32", 13, INK, MONO), t(20, 358, "ci_high_cm", 13, MUT, MONO), t(132, 358, "4.44", 13, INK, MONO),
  doc(184, 256, 164, 132),
  dots(232, 256, ((0,104),(10,98),(-10,93),(4,86),(-6,79),(12,76),(0,64)), "#9a9a9a"), dots(300, 256, ((0,86),(-10,78),(10,64),(-4,58),(6,53),(-12,49),(0,28)), "#2479e0"),
  f'<path d="M200 372H332" stroke="{MUT}" stroke-width="1.5"/>',
  tick(26, 426), t(54, 433, "Run twice, identical files. Recorded.", 17))

C = ["Surviving seedlings under", "blue light were on average", "taller than those under", "white light."]
def rule(y): return f'<path d="M40 {y}H320" stroke="#33405a"/>'
def proof(y, fn, title, a, b=None, **k): return fn(60, y, 240, 80 if b else 62, **k) + t(78, y+28, title, 17) + t(78, y+50, a, 13, MUT, MONO) + (t(78, y+68, b, 13, MUT, MONO) if b else "")
save("claim-tall.svg", 360, 762, "A claim and its evidence",
  box(18, 18, 324, 382, CAN, CAN, 14),
  t(40, 50, "Claim", 15, CM), wrap(40, 79, C, 19, 26),
  rule(176), t(40, 203, "Scope", 15, CM), wrap(40, 227, W["scope"], 17, 23),
  rule(246), t(40, 273, "Assumption", 15, CM), wrap(40, 297, ["The two trays, one per light,", "were alike apart from the light"], 17, 23),
  rule(340), t(40, 374, "Value", 15, CM), hl(94, 375, "2.88", 20), t(150, 375, "cm", 18, CI),
  down(180, 406), proof(440, doc, "Table", "light_comparison", "row 2, column 2"),
  down(180, 526), proof(560, box, "Pipeline run", "light-height", "2026-12-15-a", fill=SRC, stroke=THR),
  down(180, 646), proof(680, doc, "Your data", "seedlings.csv"))

save("share-tall.svg", 360, 590, "One repository, shared",
  person(150, 36, THR), t(200, 72, "You", 19),
  arrow("M168 104V140", THR, 2.5), arrow("M192 140V104", THR, 2.5),
  box(30, 150, 300, 236, "#fff", INK, 12, 2), t(54, 186, "seedlings", 18, INK, MONO, weight=700),
  "".join(t(54, 222 + i*34, a, 16, THR, MONO) + t(184, 222 + i*34, b, 17, MUT) for i, (a, b) in enumerate(rows)),
  arrow("M168 396V432", THR, 2.5), arrow("M192 432V396", THR, 2.5),
  person(150, 464, "#7a8699"), t(200, 500, "Colleague", 19),
  tick(52, 558), t(82, 565, "Rerun it. The numbers match.", 18))

def small(x, y, name, num, bad=False):
    return doc(x, y, 104, 84) + t(x+12, y+28, name, 17) + lines(x+12, y+40, [44]) + hl(x+12, y+69, num, 17, fill="#f6c9c4" if bad else MARK)
COLS = (12, 128, 244)
save("copies-tall.svg", 360, 340, "Copied numbers drift",
  doc(95, 16, 170, 96), t(113, 46, "result_v3.csv", 15, INK, MONO), hl(113, 88, "2.88", 22),
  *[arrow(f"M180 118C180 160 {x+52} 150 {x+52} 194", MUT, 2, extra='stroke-dasharray="5 6"') for x in COLS],
  small(12, 202, "Paper", "2.88"), small(128, 202, "Talk", "3.1", True), small(244, 202, "Proposal", "2.9", True),
  t(180, 320, "copied by hand", 17, MUT, SERIF, "middle"))
save("source-tall.svg", 360, 366, "One claim, cited everywhere",
  doc(113, 16, 134, 52), t(180, 48, "your data", 17, INK, SERIF, "middle"), arrow("M180 108V76", THR, 2.5),
  box(80, 114, 200, 98, CAN, CAN, 14), t(102, 144, "Claim", 16, CM), hl(102, 186, "2.88", 24), t(172, 186, "cm taller", 19, CI),
  *[arrow(f"M{x+52} 262C{x+52} 236 {e_} 250 {e_} 220", THR, 2.5) for x, e_ in zip(COLS, (130, 180, 230))],
  small(12, 266, "Paper", "2.88"), small(128, 266, "Talk", "2.88"), small(244, 266, "Proposal", "2.88"))

def tall_step(y, title, sub, dark=False):
    f, s, a, b = (CAN, CAN, CI, CM) if dark else (SRC, THR, INK, MUT)
    return box(16, y, 208, 78, f, s, 10) + t(120, y+35, title, 20, a, SERIF, "middle") + t(120, y+59, sub, 16, b, SERIF, "middle")
save("story-tall.svg", 360, 462, "From data to story",
  tall_step(20, "Data", "you bring it"), tall_step(134, "Pipeline", "the agent runs it"), tall_step(248, "Claim", "you decide it", True), tall_step(362, "Story", "paper and talk"),
  *[down(120, y, 24) for y in (103, 217, 331)],
  arrow("M230 401C270 401 270 59 232 59", MUT, 2, extra='stroke-dasharray="5 6"'),
  *[t(271, 188 + i*21, w, 16, MUT) for i, w in enumerate(("follow any", "number", "back to", "the data"))])

save("data-tall.svg", 360, 486, "Small data in the repository, large data outside it",
  box(20, 18, 320, 194, "#fff", INK, 12, 2), t(42, 52, "Your repository", 19, INK),
  t(42, 82, "holds small files, and the", 17, MUT), t(42, 105, "fingerprint of large ones", 17, MUT),
  doc(42, 126, 124, 64), t(104, 163, "small.csv", 15, INK, MONO, "middle"),
  doc(194, 126, 124, 64), t(256, 154, "run", 15, INK, MONO, "middle"), t(256, 174, "record", 15, INK, MONO, "middle"),
  arrow("M256 194V262", THR, 2.5), t(242, 244, "SHA-256", 15, THR, MONO, "end"),
  box(20, 270, 320, 196, SRC, RULE, 12), t(42, 304, "Lab storage", 19, INK),
  t(42, 334, "large or private files", 17, MUT), t(42, 357, "stay where they are", 17, MUT),
  doc(42, 380, 160, 64), t(122, 417, "cohort.tsv", 15, INK, MONO, "middle"))

save("change-tall.svg", 360, 480, "When the data changes",
  doc(105, 18, 150, 74), t(180, 50, "seedlings.csv", 14, INK, MONO, "middle"), t(180, 75, "corrected", 17, "#a8322a", SERIF, "middle"),
  down(180, 98), box(105, 132, 150, 62, SRC, THR), t(180, 169, "Run again", 18, INK, SERIF, "middle"),
  down(180, 200), box(58, 234, 244, 134, CAN, CAN, 14),
  t(82, 268, "The check", 17, CM), t(82, 302, "claim says", 19, CI), hl(190, 302, "2.88", 19), t(82, 338, "file says", 19, CI), hl(190, 338, "2.62", 19, fill="#f6c9c4"),
  t(24, 404, "The agent updates the claim, the", 17), t(24, 427, "paper and the talk, and tells you", 17), t(24, 450, "whether the claim still holds.", 17))
