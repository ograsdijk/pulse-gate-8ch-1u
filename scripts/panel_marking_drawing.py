"""Laser-marking drawing for the Pulse Gate 8ch 1U panel (vendor: red Type II anodise, white marks).

Usage: python scripts/panel_marking_drawing.py mechanical/front_panel
Reads 03_panel_cut_and_engraving_layers.dxf (mm), checks every engraved stroke against the marking
schedule below, writes front_panel_laser_marking.pdf and adds its hash to manufacturing_manifest.sha256.
Run after tools/mechanical/front_panel.py (build.ps1 does both).
"""
import sys
from pathlib import Path

import ezdxf
from ezdxf import path as ezpath
from reportlab.lib.colors import Color, black, white
from reportlab.lib.pagesizes import landscape
from reportlab.lib.units import inch, mm
from reportlab.pdfgen import canvas

ROOT = Path(sys.argv[1])
SRC = ROOT / "03_panel_cut_and_engraving_layers.dxf"
OUT = ROOT / "front_panel_laser_marking.pdf"

PANEL_W, PANEL_H = 482.6, 44.45
RED = Color(0.70, 0.10, 0.12)
GREY = Color(0.45, 0.45, 0.45)

doc = ezdxf.readfile(SRC)
msp = doc.modelspace()
cut_paths = [list(ezpath.make_path(e).flattening(0.02)) for e in msp if e.dxf.layer == "CUT"]
mark_lines = [(e.dxf.start, e.dxf.end) for e in msp if e.dxf.layer == "ENGRAVE_FRONT" and e.dxftype() == "LINE"]

# Text table (mirrors tools/mechanical/front_panel.py texts(); Y = baseline, height = cap height).
IN_X = [58.80 + 38.10 * n for n in range(8)]
OUT_X = [77.85 + 38.10 * n for n in range(8)]
CH_X = [(a + b) / 2 for a, b in zip(IN_X, OUT_X)]
ROWS = [
    ("PULSE GATE 8CH", 1, 3.5, "410.00", 20.0),
    ("IN", 8, 2.5, "58.80 + 38.10·n  (n = 0…7)", 21.6),
    ("OUT", 8, 2.5, "77.85 + 38.10·n", 21.6),
    ("CH0 … CH7", 8, 3.0, "68.325 + 38.10·n  (CHn)", 15.6),
    ("ACT", 8, 1.8, "58.80 + 38.10·n  (under each IN)", 7.0),
    ("GATE", 8, 1.8, "77.85 + 38.10·n  (under each OUT)", 7.0),
]

# Cross-check the table against the artwork: every string's stroke extents must sit on its row.
def text_box(cx, y, h, n):
    w = h / 1.5
    total = w * 1.35 * n - w * 0.35
    return cx - total / 2, y, cx + total / 2, y + h

expected = [text_box(410.0, 20.0, 3.5, len("PULSE GATE 8CH"))]
expected += [text_box(x, 21.6, 2.5, 2) for x in IN_X] + [text_box(x, 21.6, 2.5, 3) for x in OUT_X]
expected += [text_box(x, 15.6, 3.0, 3) for x in CH_X]
expected += [text_box(x, 7.0, 1.8, 3) for x in IN_X] + [text_box(x, 7.0, 1.8, 4) for x in OUT_X]
for s, e in mark_lines:
    for p in (s, e):
        assert any(b[0] - 1e-6 <= p[0] <= b[2] + 1e-6 and b[1] - 1e-6 <= p[1] <= b[3] + 1e-6 for b in expected), p
for b in expected:
    assert any(b[0] - 1e-6 <= s[0] <= b[2] + 1e-6 and b[1] - 1e-6 <= s[1] <= b[3] + 1e-6 for s, _ in mark_lines), b

PAGE = landscape((11 * inch, 17 * inch))  # ANSI B / tabloid
c = canvas.Canvas(str(OUT), pagesize=PAGE)
PW, PH = PAGE


def panel(ox, oy, s, x0=0.0, y0=0.0, x1=PANEL_W, y1=PANEL_H, mark_w=0.3):
    """Draw the panel window [x0,x1]x[y0,y1] (panel mm) at origin (ox,oy) in page mm, scale s."""
    def P(x, y):
        return (ox + (x - x0) * s) * mm, (oy + (y - y0) * s) * mm
    c.saveState()
    clip = c.beginPath()
    clip.rect(*P(x0, y0), (x1 - x0) * s * mm, (y1 - y0) * s * mm)
    c.clipPath(clip, stroke=0, fill=0)
    outline = max(cut_paths, key=lambda pts: max(p.x for p in pts) - min(p.x for p in pts))
    for pts in cut_paths:
        p = c.beginPath()
        p.moveTo(*P(pts[0].x, pts[0].y))
        for q in pts[1:]:
            p.lineTo(*P(q.x, q.y))
        p.close()
        if pts is outline:
            c.setFillColor(RED)
            c.setStrokeColor(black)
            c.setLineWidth(0.4)
            c.drawPath(p, fill=1, stroke=1)
    for pts in cut_paths:
        if pts is outline:
            continue
        p = c.beginPath()
        p.moveTo(*P(pts[0].x, pts[0].y))
        for q in pts[1:]:
            p.lineTo(*P(q.x, q.y))
        p.close()
        c.setFillColor(white)
        c.setStrokeColor(black)
        c.setLineWidth(0.3)
        c.drawPath(p, fill=1, stroke=1)
    c.setStrokeColor(white)
    c.setLineWidth(mark_w * s * mm)
    c.setLineCap(1)
    for a, b in mark_lines:
        c.line(*P(a[0], a[1]), *P(b[0], b[1]))
    c.restoreState()
    c.setStrokeColor(black)
    c.setLineWidth(0.5)
    c.rect(*P(x0, y0), (x1 - x0) * s * mm, (y1 - y0) * s * mm, stroke=1, fill=0)
    return P


def txt(x, y, s, size=7, bold=False, anchor="l", color=black):
    c.setFillColor(color)
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    {"l": c.drawString, "c": c.drawCentredString, "r": c.drawRightString}[anchor](x * mm, y * mm, s)


def dim_h(P, xa, xb, y, label, off):
    """Horizontal dimension between panel x positions at panel height y, offset off (page mm)."""
    (ax, ay), (bx, by) = P(xa, y), P(xb, y)
    yy = ay + off * mm
    c.setStrokeColor(black)
    c.setLineWidth(0.3)
    c.line(ax, ay, ax, yy + (1.5 * mm if off > 0 else -1.5 * mm))
    c.line(bx, by, bx, yy + (1.5 * mm if off > 0 else -1.5 * mm))
    c.line(ax, yy, bx, yy)
    for x, d in ((ax, 1), (bx, -1)):
        c.line(x, yy, x + d * 1.6 * mm, yy + 0.6 * mm)
        c.line(x, yy, x + d * 1.6 * mm, yy - 0.6 * mm)
    c.setFillColor(black)
    c.setFont("Helvetica", 6.5)
    c.drawCentredString((ax + bx) / 2, yy + 0.8 * mm, label)


def dim_v(P, ya, yb, x, label, off):
    (ax, ay), (bx, by) = P(x, ya), P(x, yb)
    xx = ax + off * mm
    c.setStrokeColor(black)
    c.setLineWidth(0.3)
    c.line(ax, ay, xx - 1.5 * mm, ay)
    c.line(bx, by, xx - 1.5 * mm, by)
    c.line(xx, ay, xx, by)
    for y, d in ((ay, 1), (by, -1)):
        c.line(xx, y, xx + 0.6 * mm, y + d * 1.6 * mm)
        c.line(xx, y, xx - 0.6 * mm, y + d * 1.6 * mm)
    c.saveState()
    c.translate(xx - 1.0 * mm, (ay + by) / 2)
    c.rotate(90)
    c.setFillColor(black)
    c.setFont("Helvetica", 6.5)
    c.drawCentredString(0, 0, label)
    c.restoreState()


def fmt(v):
    return f"{v:.2f} [{v / 25.4:.3f}\"]"


# ---- header
txt(12, 268, "PULSE GATE 8CH — 1U FRONT PANEL — LASER MARKING DRAWING", 15, True)
txt(12, 261.5, "Front face shown (front view). Dimensions in mm [inches]. Datum: lower-left corner of the front face; X to the right, Y up.", 8.5)

# ---- full panel, 0.85:1
S_FULL = 0.85
P = panel(12, 194, S_FULL)
txt(12, 250, "FULL PANEL  (scale 0.85 : 1)", 8, True)
txt(12, 246.5, "Red = anodised surface.  White lines = laser marking.  White shapes = through-cuts (per cut DXF).", 7.5)
dim_h(P, 0, PANEL_W, PANEL_H, f"{fmt(PANEL_W)}  overall", 6)
dim_v(P, 0, PANEL_H, PANEL_W, fmt(PANEL_H), 7)
# detail callouts
for (x0, x1, y0, y1, name) in ((48, 88, 2, 30, "A"), (385, 435, 17, 26, "B")):
    (ax, ay), (bx, by) = P(x0, y0), P(x1, y1)
    c.setStrokeColor(black)
    c.setDash(2, 1.5)
    c.setLineWidth(0.4)
    c.rect(ax, ay, bx - ax, by - ay, stroke=1, fill=0)
    c.setDash()
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(black)
    c.drawString(bx + 1 * mm, by - 3 * mm, name)

# ---- detail A: channel 0 at 3:1 (window X 44..92, Y 0..32)
S_A = 3.0
AX0, AX1, AY0, AY1 = 44.0, 92.0, 0.0, 32.0
PA = panel(14, 62, S_A, AX0, AY0, AX1, AY1, mark_w=0.3)
txt(14, 57, "DETAIL A — CHANNEL 0  (scale 3 : 1; channels 1–7 identical at +38.10·n in X)", 8, True)
# X centres
for x, lab, off in ((58.80, "IN / ACT  X 58.80", 10), (68.325, "CH0  X 68.325", 18), (77.85, "OUT / GATE  X 77.85", 26)):
    (px, py) = PA(x, AY1)
    c.setStrokeColor(GREY)
    c.setLineWidth(0.25)
    c.setDash(3, 1.5)
    c.line(px, PA(x, AY0)[1], px, py + off * mm)
    c.setDash()
    txt(px / mm, py / mm + off + 0.8, lab, 6.5, anchor="c")
# baselines
for y, lab in ((21.6, "IN/OUT baseline Y 21.60 — cap height 2.50"),
               (15.6, "CH baseline Y 15.60 — cap height 3.00"),
               (7.0, "ACT/GATE baseline Y 7.00 — cap height 1.80")):
    (px, py) = PA(AX1, y)
    c.setStrokeColor(GREY)
    c.setLineWidth(0.25)
    c.setDash(3, 1.5)
    c.line(PA(AX0, y)[0], py, px + 4 * mm, py)
    c.setDash()
    txt(px / mm + 5, py / mm - 1, lab, 6.5)
txt(14, 52.5, "Datum for all X values: left panel edge. Y values: bottom panel edge. Text is centred on X; Y is the baseline (bottom of the capitals).", 6.5)

# ---- detail B: title at 3:1
S_B = 2.5
BX0, BX1, BY0, BY1 = 385.0, 435.0, 17.0, 26.0
PB = panel(240, 160, S_B, BX0, BY0, BX1, BY1)
txt(240, 160 + (BY1 - BY0) * S_B + 4, "DETAIL B — TITLE  (scale 2.5 : 1)", 8, True)
(px, py) = PB(410.0, BY0)
c.setStrokeColor(GREY); c.setLineWidth(0.25); c.setDash(3, 1.5)
c.line(px, py - 4 * mm, px, PB(410.0, BY1)[1]); c.setDash()
txt(px / mm, py / mm - 7, "centre X 410.00 [16.142\"],  baseline Y 20.00 [0.787\"],  cap height 3.50 [0.138\"]", 6.5, anchor="c")

# ---- marking table
TX, TY = 240, 135
cols = [(0, "TEXT"), (26, "QTY"), (34, "CAP HEIGHT"), (58, "CENTRE X (mm)"), (122, "BASELINE Y"), (148, "COLOUR")]
txt(TX, TY + 6, "MARKING SCHEDULE  (uppercase, single-stroke sans; artwork DXF governs letterforms)", 8, True)
c.setLineWidth(0.4); c.setStrokeColor(black)
c.line(TX * mm, (TY + 4) * mm, (TX + 180) * mm, (TY + 4) * mm)
for dx, h in cols:
    txt(TX + dx, TY, h, 7, True)
c.line(TX * mm, (TY - 1.5) * mm, (TX + 180) * mm, (TY - 1.5) * mm)
y = TY - 6
for text, qty, h, xs, yb in ROWS:
    txt(TX + cols[0][0], y, text, 7)
    txt(TX + cols[1][0], y, str(qty), 7)
    txt(TX + cols[2][0], y, fmt(h), 7)
    txt(TX + cols[3][0], y, xs, 7)
    txt(TX + cols[4][0], y, fmt(yb), 7)
    txt(TX + cols[5][0], y, "WHITE (bare Al)", 7)
    y -= 5.2
c.line(TX * mm, (y + 2.5) * mm, (TX + 180) * mm, (y + 2.5) * mm)
txt(TX, y - 1.5, "Total: 49 strings.  Inches: pitch 1.500\";  IN X 2.315\";  OUT X 3.065\";  CH X 2.690\" (+1.500\" per channel).", 6.5)

# ---- notes
notes = [
    "1. MATERIAL: aluminium 5052-H32 or 6061-T6, 0.125\" [3.175 mm] thick (not thinner: light-pipe length). Cut geometry per 01_panel_cut_only.dxf.",
    "2. FINISH: anodise per MIL-A-8625, TYPE II, CLASS 2 (dyed), RED. Colour match between lots not required. All surfaces; holes need not be masked.",
    "3. MARKING: laser mark FRONT FACE ONLY. Mark colour WHITE: remove the anodise/dye to bare aluminium (no partial bleaching / pink marks).",
    "4. ARTWORK: 02_front_engraving_only.dxf (mm, single-stroke LINE vectors, same datum as the cut DXF). Do not substitute a font. Stroke width 0.25–0.30 mm.",
    "5. TOLERANCES: text position ±0.25 mm [±0.010\"]; cap height ±5 %. Marking must not encroach on cut-outs.",
    "6. Front face = the face with text reading correctly as shown. No marking on the rear face. Deburr all edges after finishing; no sharp edges.",
]
ny = 44
txt(12, ny + 5, "NOTES", 8, True)
for n in notes:
    txt(12, ny, n, 7.2)
    ny -= 5

# ---- title block
c.setLineWidth(0.5)
c.rect(PW - 152 * mm, 8 * mm, 142 * mm, 20 * mm)
txt(PW / mm - 149, 22, "PULSE GATE 8CH 1U — FRONT PANEL, LASER MARKING", 8, True)
txt(PW / mm - 149, 17, "Source: mechanical/front_panel (cut + engraving DXF), same datum.  Units: mm [in].", 6.5)
txt(PW / mm - 149, 12, "Third-angle projection not applicable (single front view).   Sheet 1 of 1", 6.5)
c.save()
import hashlib
man = ROOT / "manufacturing_manifest.sha256"
rows = [r for r in man.read_text(encoding="ascii").splitlines() if not r.endswith("  " + OUT.name)] if man.exists() else []
rows.append(f"{hashlib.sha256(OUT.read_bytes()).hexdigest()}  {OUT.name}")
man.write_text("\n".join(rows) + "\n", encoding="ascii")
print("wrote", OUT, "lines", len(mark_lines), "cut contours", len(cut_paths))
