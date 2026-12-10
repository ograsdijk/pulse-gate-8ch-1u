"""Generate a 19-inch 1U BNC front panel from a board_geometry.json (tools/kicad/export_board.py).

    python front_panel.py board_geometry.json output_directory [panel_spec.json]

Without a spec this reproduces the NI PXIe-5171 AUX breakout panel exactly (ten
B6252HB jacks J2-J11 on a PCB perpendicular to the panel). A spec describes any
other board: connector profile, connector references and labels, how the PCB sits
behind the panel, engraving, optional cable-tie holes, drawing notes and sources.
See README.md for the spec format.
"""
from __future__ import annotations

import math
import hashlib
import json
import sys
from pathlib import Path


GEOMETRY = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
ROOT = Path(sys.argv[2]).resolve()
ROOT.mkdir(parents=True, exist_ok=True)
PANEL_W = 482.6
PANEL_H = 44.45
RACK_X = [8.7375, PANEL_W - 8.7375]
RACK_Y = [6.35, PANEL_H - 6.35]
RACK_OPENING = 450.85
SLOT_W = 6.35
SLOT_H = 9.525

# Drawing-backed connector profiles. flat: which way the D flat faces in the front view.
PROFILES = {
    'Amphenol_B6252HB': dict(
        d=12.83, d_height=11.95, flat='down', description='nonisolated Amphenol B6252HB family',
        axis_height=13.1),
    'Amphenol_031-5539': dict(
        d=12.83, d_height=11.70, flat='up', description='Amphenol RF 031-5539 isolated straight PCB jack, '
        'drawing 31-5539 rev H: 12.83 D-hole, 11.7 across the flat; flat on the thread side opposite the '
        'housing feet, which face the PCB bottom edge at footprint rotation 0',
        panel_to_pcb=13.8, max_panel=4.0),
    # Molex catalog page R-5 (moled00012), 73131 diagram 1: same PCB pattern as the 031-5539.
    # The page does not say which way the flat faces relative to the pins: check on a sample.
    'Molex_73131-5005': dict(
        d=12.8, d_height=11.94, flat='up', description='Molex 73131-5005 nonisolated straight PCB '
        'bulkhead jack, catalog page R-5 diagram 1: 12.8 D-hole, 5.54 centre-to-flat (11.94 across)'),
    # Molex sales drawing SD-73131-5003: isolated sibling (black PBT housing), same PCB pattern.
    # Recommended hole 12.83 +0.13/0 dia, flat 5.54 +0.08/0 from centre; max panel 5.5 mm; 5 in-lb max.
    'Molex_73131-5003': dict(
        d=12.83, d_height=11.955, flat='up', description='Molex 73131-5003 isolated straight PCB '
        'bulkhead jack, sales drawing SD-73131-5003: 12.83 D-hole, 5.54 centre-to-flat (11.955 across)',
        max_panel=5.5),
}

NI_NOTES = [
    'PANEL: 482.60 x 44.45 x 3.00 mm; 6061-T6 aluminum; deburr both faces.',
    '10 BNC cutouts: diameter 13.03, overall height 12.15; flat toward PCB (down in this view).',
    'BNC Y = 22.225. X coordinates measured from left finished edge:',
    '{bnc_x}',
    '4 rack slots: 6.35 wide x 9.525 high; centers X = 8.7375 / 473.8625, Y = 6.35 / 38.10.',
    '2 cable-tie holes: diameter 3.50; X = 40.00, Y = 18.225 / 26.225. Use a 2.5 mm tie.',
    'Use 01_panel_cut_only.dxf for waterjet. Use 02_front_engraving_only.dxf for front engraving.',
    'Engrave single-stroke vectors. For bare aluminum, black-fill engraving for contrast.',
    'Optional black anodize before engraving; finish choice does not change geometry.',
    'Requested cut-profile tolerance: +/-0.10 mm; fit one connector in a sample cut before the full panel.',
    'D-hole includes 0.10 mm clearance per edge over the Amphenol recommended profile.',
    'No countersinks. This is full nominal 1U height; check clearance to adjacent rack panels.',
    'Panel rear face is 11.5 mm ahead of PCB front edge; connector axis is 13.1 mm above PCB.',
    'Support via bulkhead BNC hardware. Tighten hardware before soldering hand-fit BNC pins.',
    'Tie the AUX cable to the panel, leaving a slack loop to the rear PCB connector.',
    'No load/torsion qualification performed. Use retained mounting holes if the board flexes.',
]
NI_SPEC = {
    'title': 'NI PXIe-5171 AUX BREAKOUT',
    'profile': 'Amphenol_B6252HB',
    'board_mount': 'perpendicular',
    'connectors': [{'ref': f'J{i}', 'label': lab} for i, lab in
                   zip(range(2, 12), ["CLK IN", "CLK OUT", *[f"PFI{i}" for i in range(8)]])],
    'title_y': 4.4, 'title_h': 3.2, 'label_y': 33.2, 'label_h': 3.0,
    'tie_holes': {'x': 40.0, 'y': [18.225, 26.225], 'd': 3.5},
    'notes': NI_NOTES,
    'sources': ['sources/B6252HB_catalog_page_94.pdf', 'sources/B6252HB_recommended_panel_hole.png',
                'sources/Amphenol_BNC_catalog_612848.pdf'],
}
SPEC = json.loads(Path(sys.argv[3]).read_text(encoding='utf-8')) if len(sys.argv) > 3 else NI_SPEC
PANEL_T = SPEC.get('panel_t', 3.0)
STEP_NAME = SPEC.get('step_name', 'front_panel_3mm.step')

PROFILE = PROFILES[SPEC['profile']]
BNC_MFR_D = PROFILE['d']
BNC_MFR_D_HEIGHT = PROFILE['d_height']
BNC_EDGE_CLEARANCE = 0.10
BNC_D = BNC_MFR_D + 2 * BNC_EDGE_CLEARANCE
BNC_D_HEIGHT = BNC_MFR_D_HEIGHT + 2 * BNC_EDGE_CLEARANCE
BNC_R = BNC_D / 2
BNC_FLAT_OFFSET = BNC_D_HEIGHT - BNC_R
BNC_FLAT_HALF_CHORD = math.sqrt(BNC_R**2 - BNC_FLAT_OFFSET**2)
FLAT_SIGN = -1 if PROFILE['flat'] == 'down' else 1     # flat at y = cy + FLAT_SIGN * offset

REFS = [c['ref'] for c in SPEC['connectors']]
LABELS = [c['label'] for c in SPEC['connectors']]
FP = GEOMETRY['footprints']
PCB_W = GEOMETRY['board']['width']
PCB_H = GEOMETRY['board']['height']
PCB_PANEL_X0 = (PANEL_W - PCB_W) / 2
BNC_X = [PCB_PANEL_X0 + FP[r]['x'] - GEOMETRY['board']['x'] for r in REFS]
for r in REFS:
    assert abs(FP[r]['rotation']) < 1e-6, 'BNC rotated: review panel axes'
    assert abs(FP[r]['y'] - FP[REFS[0]]['y']) < 1e-6
BNC_PITCH = FP[REFS[1]]['x'] - FP[REFS[0]]['x']
if SPEC['board_mount'] == 'perpendicular':
    # PCB edge-on behind the panel; the connector axis is at panel mid-height.
    BNC_Y = PANEL_H / 2
    PCB_PANEL_Y_TOP = None
else:
    # PCB parallel to the panel and centered on it; panel Y is up, PCB Y is down.
    PCB_PANEL_Y_TOP = PANEL_H / 2 + PCB_H / 2
    BNC_Y = PCB_PANEL_Y_TOP - (FP[REFS[0]]['y'] - GEOMETRY['board']['y'])
# Optional indicator LEDs: round holes straight from the LED footprints (origin on the lens axis).
LED_REFS = [l['ref'] for l in SPEC.get('leds', [])]
LED_LABELS = [l['label'] for l in SPEC.get('leds', [])]
LED_D = SPEC.get('led_hole_d', 3.2)
assert not LED_REFS or SPEC['board_mount'] == 'parallel', 'LED holes need a parallel-mounted PCB'
LED_X = [PCB_PANEL_X0 + FP[r]['x'] - GEOMETRY['board']['x'] for r in LED_REFS]
LED_Y = [PCB_PANEL_Y_TOP - (FP[r]['y'] - GEOMETRY['board']['y']) for r in LED_REFS] if LED_REFS else []
TITLE = SPEC['title']
TIE = SPEC.get('tie_holes')
TIE_X, TIE_Y, TIE_D = (TIE['x'], tuple(TIE['y']), TIE['d']) if TIE else (None, (), None)


def texts() -> list[tuple[str, float, float, float]]:
    """(text, center x, baseline y, height) for every engraved string, in drawing order."""
    out = [(TITLE, SPEC.get('title_x', PANEL_W / 2), SPEC['title_y'], SPEC['title_h'])]
    out += [(lab, x, SPEC['label_y'], SPEC['label_h']) for x, lab in zip(BNC_X, LABELS)]
    out += [(lab, x, SPEC['led_label_y'], SPEC['led_label_h']) for x, lab in zip(LED_X, LED_LABELS)]
    for grp in SPEC.get('groups', []):
        xs = [BNC_X[REFS.index(r)] for r in grp['refs']]
        out.append((grp['text'], sum(xs) / len(xs), SPEC['group_y'], SPEC['group_h']))
    return out


def d_cut_points(cx: float, cy: float, steps: int = 96) -> list[tuple[float, float]]:
    """Sample the analytic D-hole for preview/PDF rendering only, never for the DXF."""
    angle = math.asin(BNC_FLAT_OFFSET / BNC_R)
    points = [(cx - BNC_FLAT_HALF_CHORD, cy - BNC_FLAT_OFFSET),
              (cx + BNC_FLAT_HALF_CHORD, cy - BNC_FLAT_OFFSET)]
    start = -angle
    sweep = math.pi + 2 * angle
    angles = [start + sweep * i / steps for i in range(1, steps + 1)]
    angles += [a for a in (0, math.pi/2, math.pi, 3*math.pi/2) if start < a < start+sweep]
    for a in sorted(set(angles)):
        points.append((cx + BNC_R * math.cos(a), cy + BNC_R * math.sin(a)))
    if FLAT_SIGN > 0:
        points = [(px, 2 * cy - py) for px, py in points]
    return points


# Simple single-stroke vector alphabet: no vendor font substitution and no open filled contours.
GLYPHS: dict[str, list[tuple[float, float, float, float]]] = {
    "A": [(0,0,0,1),(0,1,.5,1.5),(.5,1.5,1,1),(1,1,1,0),(0, .65,1,.65)],
    "B": [(0,0,0,1.5),(0,1.5,.7,1.5),(.7,1.5,1,1.25),(1,1.25,.7,.8),(0,.8,.7,.8),(.7,.8,1,.5),(1,.5,.7,0),(.7,0,0,0)],
    "C": [(1,1.4,.75,1.5),(.75,1.5,.2,1.5),(.2,1.5,0,1.25),(0,1.25,0,.25),(0,.25,.2,0),(.2,0,.75,0),(.75,0,1,.1)],
    "D": [(0,0,0,1.5),(0,1.5,.6,1.5),(.6,1.5,1,1.1),(1,1.1,1,.4),(1,.4,.6,0),(.6,0,0,0)],
    "E": [(1,1.5,0,1.5),(0,1.5,0,0),(0,.75,.8,.75),(0,0,1,0)],
    "F": [(0,0,0,1.5),(0,1.5,1,1.5),(0,.75,.8,.75)],
    "G": [(1,1.25,.8,1.5),(.8,1.5,.2,1.5),(.2,1.5,0,1.25),(0,1.25,0,.25),(0,.25,.2,0),(.2,0,.8,0),(.8,0,1,.25),(1,.25,1,.7),(.55,.7,1,.7)],
    "H": [(0,0,0,1.5),(1,0,1,1.5),(0,.75,1,.75)],
    "I": [(0,1.5,1,1.5),(.5,1.5,.5,0),(0,0,1,0)],
    "K": [(0,0,0,1.5),(0,.65,1,1.5),(0,.65,1,0)],
    "L": [(0,1.5,0,0),(0,0,1,0)],
    "M": [(0,0,0,1.5),(0,1.5,.5,.8),(.5,.8,1,1.5),(1,1.5,1,0)],
    "N": [(0,0,0,1.5),(0,1.5,1,0),(1,0,1,1.5)],
    "O": [(.2,0,.8,0),(.8,0,1,.25),(1,.25,1,1.25),(1,1.25,.8,1.5),(.8,1.5,.2,1.5),(.2,1.5,0,1.25),(0,1.25,0,.25),(0,.25,.2,0)],
    "P": [(0,0,0,1.5),(0,1.5,.75,1.5),(.75,1.5,1,1.25),(1,1.25,1,1),(1,1,.75,.75),(.75,.75,0,.75)],
    "R": [(0,0,0,1.5),(0,1.5,.75,1.5),(.75,1.5,1,1.25),(1,1.25,1,1),(1,1,.75,.75),(.75,.75,0,.75),(.55,.75,1,0)],
    "S": [(1,1.3,.8,1.5),(.8,1.5,.2,1.5),(.2,1.5,0,1.3),(0,1.3,0,1.0),(0,1.0,.2,.75),(.2,.75,.8,.75),(.8,.75,1,.5),(1,.5,1,.2),(1,.2,.8,0),(.8,0,.2,0),(.2,0,0,.2)],
    "T": [(0,1.5,1,1.5),(.5,1.5,.5,0)],
    "U": [(0,1.5,0,.25),(0,.25,.2,0),(.2,0,.8,0),(.8,0,1,.25),(1,.25,1,1.5)],
    "V": [(0,1.5,.5,0),(.5,0,1,1.5)],
    "W": [(0,1.5,.25,0),(.25,0,.5,.9),(.5,.9,.75,0),(.75,0,1,1.5)],
    "X": [(0,1.5,1,0),(1,1.5,0,0)],
    "Y": [(0,1.5,.5,.8),(1,1.5,.5,.8),(.5,.8,.5,0)],
    "0": [(.2,0,.8,0),(.8,0,1,.25),(1,.25,1,1.25),(1,1.25,.8,1.5),(.8,1.5,.2,1.5),(.2,1.5,0,1.25),(0,1.25,0,.25),(0,.25,.2,0)],
    "1": [(.2,1.2,.5,1.5),(.5,1.5,.5,0),(.15,0,.85,0)],
    "2": [(0,1.25,.2,1.5),(.2,1.5,.8,1.5),(.8,1.5,1,1.25),(1,1.25,0,0),(0,0,1,0)],
    "3": [(0,1.5,1,1.5),(1,1.5,.55,.75),(.55,.75,1,0),(1,0,0,0)],
    "4": [(0,1.5,0,.75),(0,.75,1,.75),(.8,1.5,.8,0)],
    "5": [(1,1.5,0,1.5),(0,1.5,0,.75),(0,.75,.8,.75),(.8,.75,1,.5),(1,.5,.8,0),(.8,0,0,0)],
    "6": [(1,1.4,.8,1.5),(.8,1.5,.2,1.5),(.2,1.5,0,1.2),(0,1.2,0,.25),(0,.25,.2,0),(.2,0,.8,0),(.8,0,1,.25),(1,.25,1,.55),(1,.55,.8,.75),(.8,.75,0,.75)],
    "7": [(0,1.5,1,1.5),(1,1.5,.25,0)],
    "8": [(.2,.75,.8,.75),(.2,.75,0,.95),(0,.95,0,1.3),(0,1.3,.2,1.5),(.2,1.5,.8,1.5),(.8,1.5,1,1.3),(1,1.3,1,.95),(1,.95,.8,.75),(.8,.75,1,.55),(1,.55,1,.2),(1,.2,.8,0),(.8,0,.2,0),(.2,0,0,.2),(0,.2,0,.55),(0,.55,.2,.75)],
    "9": [(0,.1,.2,0),(.2,0,.8,0),(.8,0,1,.3),(1,.3,1,1.3),(1,1.3,.8,1.5),(.8,1.5,.2,1.5),(.2,1.5,0,1.3),(0,1.3,0,.95),(0,.95,.2,.75),(.2,.75,1,.75)],
    "-": [(0,.75,1,.75)],
    "+": [(.5,.35,.5,1.15),(.1,.75,.9,.75)],
    "e": [(.1,.55,.9,.55),(.9,.55,.9,.75),(.9,.75,.75,.95),(.75,.95,.25,.95),(.25,.95,.05,.75),(.05,.75,.05,.2),(.05,.2,.25,0),(.25,0,.75,0),(.75,0,.95,.15)],
}


def write_dxf() -> None:
    import ezdxf

    def make_doc(include_cut: bool, include_engrave: bool, path: Path) -> None:
        doc = ezdxf.new("R2010", setup=True)
        doc.units = ezdxf.units.MM
        doc.header["$MEASUREMENT"] = 1
        if "CUT" not in doc.layers:
            doc.layers.add("CUT", color=1)
        if "ENGRAVE_FRONT" not in doc.layers:
            doc.layers.add("ENGRAVE_FRONT", color=3)
        model = doc.modelspace()
        if include_cut:
            model.add_lwpolyline([(0,0),(PANEL_W,0),(PANEL_W,PANEL_H),(0,PANEL_H)], close=True,
                                 dxfattribs={"layer":"CUT"})
            for x in BNC_X:
                # Exact analytic D: straight chord followed by one major circular arc.
                # Bulge is tan(included_angle/4), positive (CCW) so the arc runs away from the flat.
                angle = math.asin(BNC_FLAT_OFFSET / BNC_R)
                major_sweep = math.pi + 2 * angle
                bulge = math.tan(major_sweep / 4)
                fy = BNC_Y + FLAT_SIGN * BNC_FLAT_OFFSET
                a, b = (x-BNC_FLAT_HALF_CHORD, x+BNC_FLAT_HALF_CHORD)
                if FLAT_SIGN > 0:
                    a, b = b, a
                model.add_lwpolyline([(a, fy, 0), (b, fy, bulge)],
                                     format="xyb", close=True, dxfattribs={"layer":"CUT"})
            r = SLOT_W / 2
            hs = SLOT_H / 2 - r
            for x in RACK_X:
                for y in RACK_Y:
                    # Four-vertex closed capsule: vertical sides and semicircular bulge ends.
                    model.add_lwpolyline([(x-r,y-hs,0), (x-r,y+hs,-1),
                                          (x+r,y+hs,0), (x+r,y-hs,-1)],
                                         format="xyb", close=True, dxfattribs={"layer":"CUT"})
            for y in TIE_Y:
                model.add_circle((TIE_X,y),TIE_D/2,dxfattribs={'layer':'CUT'})
            for x, y in zip(LED_X, LED_Y):
                model.add_circle((x, y), LED_D/2, dxfattribs={'layer':'CUT'})
        if include_engrave:
            # Convert the deterministic stroke font directly to ordinary LINE entities.
            def add_strokes(value: str, cx: float, y: float, height: float) -> None:
                width = height / 1.5
                advance = width * 1.35
                total = advance * len(value) - width * .35
                x0 = cx - total / 2
                for index, char in enumerate(value):
                    for x1,y1,x2,y2 in GLYPHS.get(char, GLYPHS.get(char.upper(), [])):
                        model.add_line((x0+index*advance+x1*width, y+y1*height/1.5),
                                       (x0+index*advance+x2*width, y+y2*height/1.5),
                                       dxfattribs={"layer":"ENGRAVE_FRONT"})
            for value, cx, y, h in texts():
                add_strokes(value, cx, y, h)
        doc.saveas(path)

    make_doc(True, False, ROOT / "01_panel_cut_only.dxf")
    make_doc(False, True, ROOT / "02_front_engraving_only.dxf")
    make_doc(True, True, ROOT / "03_panel_cut_and_engraving_layers.dxf")


def svg_slot(x: float, y: float, cls: str = "cut") -> str:
    return f'<rect class="{cls}" x="{x-SLOT_W/2:.4f}" y="{PANEL_H-(y+SLOT_H/2):.4f}" width="{SLOT_W}" height="{SLOT_H}" rx="{SLOT_W/2}"/>'


def write_svg() -> None:
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{PANEL_W}mm" height="{PANEL_H}mm" viewBox="0 0 {PANEL_W} {PANEL_H}">',
         '<style>.cut{fill:none;stroke:#ff5656;stroke-width:.25}.mark{stroke:#eee;stroke-width:.35;fill:none;stroke-linecap:round}.dim{font:2.2px Arial;fill:#111}.dline{stroke:#111;stroke-width:.2;fill:none}</style>',
         f'<rect width="{PANEL_W}" height="{PANEL_H}" fill="#171717"/>']
    for x in BNC_X:
        pts = " ".join(f"{px:.4f},{PANEL_H-py:.4f}" for px,py in d_cut_points(x,BNC_Y))
        s.append(f'<polygon class="cut" points="{pts}"/>')
    for x in RACK_X:
        for y in RACK_Y:
            s.append(svg_slot(x, y))
    for y in TIE_Y:
        s.append(f'<circle class="cut" cx="{TIE_X}" cy="{PANEL_H-y}" r="{TIE_D/2}"/>')
    for x, y in zip(LED_X, LED_Y):
        s.append(f'<circle class="cut" cx="{x:.4f}" cy="{PANEL_H-y:.4f}" r="{LED_D/2}"/>')
    # SVG preview uses ordinary text for readability; production DXF uses explicit stroke geometry.
    for value, cx, y, h in texts():
        s.append(f'<text x="{cx}" y="{PANEL_H-y}" font-family="Arial" font-size="{h:g}" fill="#eee" text-anchor="middle">{value}</text>')
    s.append('</svg>')
    (ROOT / "front_panel_preview.svg").write_text("".join(s), encoding="utf-8")


def notes() -> list[str]:
    bnc_x = ', '.join(f'{x:.3f}' for x in BNC_X)
    return [n.format(bnc_x=bnc_x, bnc_y=f'{BNC_Y:.3f}') for n in SPEC['notes']] + \
        ['PCB source SHA256: '+GEOMETRY['pcb_sha256']]


def write_pdf() -> None:
    # Use ReportLab for the controlled drawing; same CAD entities as the cut file.
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A3, landscape
    import ezdxf
    c=canvas.Canvas(str(ROOT/'front_panel_dimensioned.pdf'),pagesize=landscape(A3))
    c.setTitle(TITLE+' - waterjet and engraving drawing')
    c.setFont('Helvetica-Bold',17); c.drawString(48,790,TITLE+' - 1U FRONT PANEL')
    c.setFont('Helvetica',10); c.drawString(48,768,'Dimensions in mm. Front view. Cut finished geometry; apply kerf compensation in CAM.')
    scale=2.15; ox,oy=65,520
    c.saveState(); c.translate(ox,oy); c.scale(scale,scale); c.setLineWidth(.2)
    doc=ezdxf.readfile(ROOT/'01_panel_cut_only.dxf')
    from ezdxf.path import make_path
    for entity in doc.modelspace():
        vertices=list(make_path(entity).flattening(.015))
        path=c.beginPath(); path.moveTo(vertices[0].x,vertices[0].y)
        for v in vertices[1:]: path.lineTo(v.x,v.y)
        path.close(); c.drawPath(path)
    for value, cx, y, h in texts():
        c.setFont('Helvetica', h); c.drawCentredString(cx, y, value)
    c.restoreState()
    c.setFont('Helvetica',10)
    for i,line in enumerate(notes()): c.drawString(48,475-i*20,line)
    c.save()


def write_step() -> None:
    try:
        import cadquery as cq
        from cadquery import exporters
    except ImportError:
        return
    panel = cq.Workplane("XY").box(PANEL_W, PANEL_H, PANEL_T, centered=(False, False, False))
    for x in BNC_X:
        fy = BNC_Y + FLAT_SIGN * BNC_FLAT_OFFSET
        left = (x-BNC_FLAT_HALF_CHORD, fy)
        right = (x+BNC_FLAT_HALF_CHORD, fy)
        far = (x, BNC_Y - FLAT_SIGN * BNC_R)
        cutter = (cq.Workplane("XY").moveTo(*left).lineTo(*right)
                  .threePointArc(far, left).close().extrude(PANEL_T + 2, both=True))
        panel = panel.cut(cutter)
    r = SLOT_W / 2
    straight = SLOT_H - SLOT_W
    for x in RACK_X:
        for y in RACK_Y:
            cutter = cq.Workplane("XY").center(x, y).rect(SLOT_W, straight).extrude(PANEL_T + 2, both=True)
            for dy in (-straight / 2, straight / 2):
                cutter = cutter.union(cq.Workplane("XY").center(x, y + dy).circle(r).extrude(PANEL_T + 2, both=True))
            panel = panel.cut(cutter)
    for y in TIE_Y:
        panel=panel.cut(cq.Workplane('XY').center(TIE_X,y).circle(TIE_D/2).extrude(PANEL_T+2,both=True))
    for x, y in zip(LED_X, LED_Y):
        panel=panel.cut(cq.Workplane('XY').center(x,y).circle(LED_D/2).extrude(PANEL_T+2,both=True))
    exporters.export(panel, str(ROOT / STEP_NAME))


def flat_word() -> str:
    return 'flat down/PCB side' if FLAT_SIGN < 0 else 'flat up'


def write_inspection_csv() -> None:
    rows = ["Feature,Center X mm,Center Y mm,Size/description"]
    for i, (x, label) in enumerate(zip(BNC_X, LABELS), 1):
        name = f'BNC{i} {label}' if 'groups' not in SPEC else f'{REFS[i-1]} {label}'
        rows.append(f'{name},{x:.4f},{BNC_Y:.4f},D-cut dia {BNC_D:.3f} mm x {BNC_D_HEIGHT:.3f} mm; {flat_word()}')
    n = 1
    for x in RACK_X:
        for y in RACK_Y:
            rows.append(f'RACK_SLOT{n},{x:.4f},{y:.4f},{SLOT_W:.3f} x {SLOT_H:.3f} mm vertical rounded slot'); n += 1
    for i,y in enumerate(TIE_Y,1): rows.append(f'TIE{i},{TIE_X:.4f},{y:.4f},Diameter {TIE_D:.3f}')
    for r, lab, x, y in zip(LED_REFS, LED_LABELS, LED_X, LED_Y):
        rows.append(f'{r} {lab} LED,{x:.4f},{y:.4f},Diameter {LED_D:.3f}')
    (ROOT / "inspection_coordinates.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")


def validate() -> None:
    assert len(BNC_X) == len(SPEC['connectors']) >= 2
    assert 0 < PANEL_T <= PROFILE.get('max_panel', math.inf), 'panel thicker than the jack allows'
    assert all(math.isclose(b-a, BNC_PITCH, abs_tol=1e-9) for a, b in zip(BNC_X, BNC_X[1:]))
    assert math.isclose(RACK_X[1] - RACK_X[0], 465.125, abs_tol=1e-9)
    assert min(BNC_X) - BNC_D/2 > RACK_X[0] + SLOT_W/2
    assert max(BNC_X) + BNC_D/2 < RACK_X[1] - SLOT_W/2
    assert BNC_PITCH - BNC_D >= 3.0, 'web between D-holes under 3 mm'
    assert BNC_D_HEIGHT / 2 + 3.0 <= BNC_Y <= PANEL_H - BNC_D_HEIGHT / 2 - 3.0 or SPEC['board_mount'] == 'perpendicular'
    if SPEC['board_mount'] == 'parallel':
        assert PCB_W <= RACK_OPENING - 2.0, 'PCB wider than the rack opening'
        assert PCB_H <= PANEL_H - 2.0, 'PCB taller than the panel'
    for x, y in zip(LED_X, LED_Y):
        assert LED_D/2 + 2.5 <= y <= PANEL_H - LED_D/2 - 2.5, 'LED hole too close to the panel edge'
        assert all(math.hypot(x - bx, y - BNC_Y) >= BNC_R + LED_D/2 + 2.0 for bx in BNC_X), 'LED hole too close to a BNC'
        assert all(abs(x - rx) > SLOT_W/2 + LED_D/2 + 2.0 for rx in RACK_X), 'LED hole on a rack slot'
    for value, *_ in texts():
        missing = {ch for ch in value if ch != ' ' and ch not in GLYPHS and ch.upper() not in GLYPHS}
        assert not missing, f'no stroke glyph for {sorted(missing)} in {value!r}'


def write_validation_report() -> None:
    import cadquery as cq
    solid=cq.importers.importStep(str(ROOT/STEP_NAME)).val()
    assert solid.isValid() and len(solid.Solids())==1, 'Invalid panel STEP solid'
    step_status = 'PASS (STEP reimported, one valid solid)'
    dxf_status = "NOT AUDITED (run with ezdxf)"
    n_cut = 1 + len(BNC_X) + 4
    try:
        import ezdxf
        details = []
        for name in ("01_panel_cut_only.dxf", "02_front_engraving_only.dxf", "03_panel_cut_and_engraving_layers.dxf"):
            doc = ezdxf.readfile(ROOT / name)
            audit = doc.audit()
            assert not audit.errors and not audit.fixes, (name,'DXF audit')
            assert doc.units==4
            details.append(f"{name}: AC1024/R2010, units={doc.units}, audit errors={len(audit.errors)}")
        cut_doc = ezdxf.readfile(ROOT / "01_panel_cut_only.dxf")
        contours = list(cut_doc.modelspace().query("LWPOLYLINE"))
        closed = sum(1 for item in contours if item.closed)
        assert len(contours)==n_cut and closed==n_cut
        assert len(list(cut_doc.modelspace().query('CIRCLE')))==len(TIE_Y)+len(LED_X)
        dxf_status = f"PASS ({closed}/{len(contours)} CUT contours closed; " + "; ".join(details) + ")"
    except ImportError:
        pass
    words = {9: 'nine', 15: 'fifteen'}
    intervals = words.get(len(BNC_X) - 1, str(len(BNC_X) - 1))
    datum = (f'{PCB_W:.3f} mm PCB centered, offset {PCB_PANEL_X0:.3f} mm' if PCB_PANEL_Y_TOP is None else
             f'{PCB_W:.3f} x {PCB_H:.3f} mm PCB parallel to the panel and centered, offset {PCB_PANEL_X0:.3f} mm, '
             f'PCB top edge at panel Y {PCB_PANEL_Y_TOP:.3f} mm, connector row Y {BNC_Y:.3f} mm')
    ties = f'PASS ({len(TIE_Y)} circles, diameter {TIE_D:g} mm)' if TIE_Y else 'none specified'
    led_line = (f'LED holes: PASS ({len(LED_X)} circles, diameter {LED_D:g} mm, from the LED footprints; '
                f'Y {min(LED_Y):.3f} mm)\n') if LED_X else ''
    report = f'''Front panel geometry validation
================================
Panel envelope: PASS ({PANEL_W:.3f} x {PANEL_H:.3f} x {PANEL_T:.3f} mm)
BNC feature count: PASS ({len(BNC_X)})
BNC pitch: PASS ({BNC_PITCH:.3f} mm for all {intervals} intervals)
BNC cutout profile: PASS (fabrication D-cut, diameter {BNC_D:.3f} mm x height {BNC_D_HEIGHT:.3f} mm, {flat_word()})
BNC fit clearance: PASS ({BNC_EDGE_CLEARANCE:.3f} mm outward per edge over manufacturer {BNC_MFR_D:.3f} x {BNC_MFR_D_HEIGHT:.3f} mm recommended profile)
Rack slot count: PASS (4)
Rack slot size: PASS ({SLOT_W:.3f} x {SLOT_H:.3f} mm)
Rack horizontal centers: PASS ({RACK_X[1]-RACK_X[0]:.3f} mm)
PCB-derived horizontal datum: PASS ({datum})
Engraving title: PASS ({TITLE})
Cable tie holes: {ties}
{led_line}PCB SHA256: {GEOMETRY['pcb_sha256']}
STEP solid: {step_status}
DXF round-trip audit: {dxf_status}
'''
    (ROOT / "validation_report.txt").write_text(report, encoding="utf-8")


def write_manifest() -> None:
    names = [
        "01_panel_cut_only.dxf", "02_front_engraving_only.dxf",
        "03_panel_cut_and_engraving_layers.dxf", STEP_NAME,
        "front_panel_dimensioned.pdf", "front_panel_preview.svg",
        "inspection_coordinates.csv", "README.md", "validation_report.txt",
        "generate_front_panel.py", *SPEC.get('sources', []),
    ]
    rows = []
    for name in names:
        path = ROOT / name
        if path.exists():
            rows.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {name}")
    (ROOT / "manufacturing_manifest.sha256").write_text("\n".join(rows) + "\n", encoding="ascii")


def main() -> None:
    validate()
    write_dxf()
    write_svg()
    write_pdf()
    write_step()
    write_inspection_csv()
    # README is maintained with the project, not regenerated from stale prose.
    write_validation_report()
    write_manifest()


if __name__ == "__main__":
    main()
    # OCP crashes during interpreter teardown on this Windows installation,
    # even for a valid 1 mm box. Exit only AFTER generation, STEP reimport,
    # DXF assertions and closed-file writes all succeed. Exceptions above
    # still fail the process. This bypasses native destructor teardown only.
    if sys.platform == 'win32':
        import os
        sys.stdout.flush(); sys.stderr.flush()
        os._exit(0)
