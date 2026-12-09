#!/usr/bin/env python3
"""Draw the proposed 1U plate / board outline as docs/outline_proposal.svg (front view, mm).

    python scripts/outline_proposal.py

Front view = looking at the plate from the operator side. Board coordinates: x from the
board's left edge, y down from its top edge. This is a proposal sketch, not fab geometry.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'docs', 'outline_proposal.svg')

PLATE_W, PLATE_H = 482.6, 43.66      # EIA 19" 1U plate
RACK_OPEN = 450.85                   # clear opening between rails (17.75")
BOARD_W, BOARD_H = 385.0, 40.0
PITCH = 19.05                        # 0.75" BNC pitch
BNC_X0, BNC_Y = 10.0, 9.0            # first BNC center, BNC row centerline (board coords)
BODY_W, BODY_UP, BODY_DN = 14.5, 8.18, 7.42   # 031-5539 housing, from the drawing
POST = 5.08 + 2.0                    # mounting-post pad extent from center
ISO_Y = 25.0                         # isolator body center line
BARRIER = (21.0, 29.0)               # copper-free band (8 mm, ISOW7721 pads are 8.1 apart)


def main():
    bx = (PLATE_W - BOARD_W) / 2
    by = (PLATE_H - BOARD_H) / 2
    s = 3.0
    W, H = PLATE_W * s + 40, PLATE_H * s + 150
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
         f'viewBox="0 0 {W:.0f} {H:.0f}" font-family="sans-serif" font-size="11">',
         f'<rect width="100%" height="100%" fill="white"/>', f'<g transform="translate(20,20) scale({s})">']
    o.append(f'<rect x="0" y="0" width="{PLATE_W}" height="{PLATE_H}" fill="#eee" stroke="#333" stroke-width="0.3"/>')
    ox = (PLATE_W - RACK_OPEN) / 2
    for x in (ox, ox + RACK_OPEN):
        o.append(f'<line x1="{x}" y1="-3" x2="{x}" y2="{PLATE_H + 3}" stroke="#c00" stroke-width="0.3" stroke-dasharray="2,1"/>')
    for x in (7.95, PLATE_W - 7.95):   # EIA ear slots, hole spacing 465.1
        for y in (6.35, PLATE_H - 6.35):
            o.append(f'<circle cx="{x}" cy="{y}" r="3.2" fill="white" stroke="#333" stroke-width="0.3"/>')
    o.append(f'<g transform="translate({bx},{by})">')
    o.append(f'<rect x="0" y="0" width="{BOARD_W}" height="{BOARD_H}" fill="#cfe8cf" stroke="#060" stroke-width="0.4"/>')
    row_end = BNC_X0 + 15 * PITCH + PITCH / 2
    o.append(f'<rect x="0" y="{BARRIER[0]}" width="{row_end}" height="{BARRIER[1] - BARRIER[0]}" '
             f'fill="#fff" stroke="#999" stroke-width="0.2" stroke-dasharray="1,1"/>')
    o.append(f'<rect x="0" y="{BARRIER[1]}" width="{BOARD_W}" height="{BOARD_H - BARRIER[1]}" fill="#bcd7f0" opacity="0.7"/>')
    o.append(f'<rect x="{row_end}" y="0" width="{BOARD_W - row_end}" height="{BOARD_H}" fill="#bcd7f0" opacity="0.7"/>')
    for ch in range(8):
        x0 = BNC_X0 - PITCH / 2 + ch * 2 * PITCH
        o.append(f'<rect x="{x0 + 0.4}" y="0.4" width="{2 * PITCH - 0.8}" height="{BARRIER[0] - 0.4}" '
                 f'fill="#f6d9a8" stroke="#a60" stroke-width="0.25"/>')
        o.append(f'<rect x="{x0 + PITCH - 6.65}" y="{ISO_Y - 5.2}" width="13.3" height="10.4" fill="#555"/>')
        o.append(f'<text x="{x0 + PITCH}" y="{ISO_Y + 1.2}" font-size="3" fill="white" text-anchor="middle">UI{ch}</text>')
        for k, lab in enumerate((f'IN{ch}', f'OUT{ch}')):
            cx = BNC_X0 + (2 * ch + k) * PITCH
            o.append(f'<rect x="{cx - BODY_W / 2}" y="{BNC_Y - BODY_UP}" width="{BODY_W}" height="{BODY_UP + BODY_DN}" '
                     f'fill="none" stroke="#333" stroke-width="0.25"/>')
            o.append(f'<circle cx="{cx}" cy="{BNC_Y}" r="6.415" fill="white" stroke="#000" stroke-width="0.3"/>')
            o.append(f'<circle cx="{cx}" cy="{BNC_Y}" r="2" fill="#000"/>')
            o.append(f'<text x="{cx}" y="{BNC_Y + BODY_DN + 2.6}" font-size="2.6" text-anchor="middle">{lab}</text>')
    o.append(f'<rect x="{row_end + 5}" y="11" width="61" height="18" fill="#555"/>')
    o.append(f'<text x="{row_end + 35}" y="21" font-size="3.5" fill="white" text-anchor="middle">Cmod A7 (back)</text>')
    o.append(f'<rect x="{BOARD_W - 12}" y="3" width="10.16" height="8.3" fill="#3a7"/>')
    o.append(f'<text x="{BOARD_W - 7}" y="15" font-size="2.4" text-anchor="middle">5V in</text>')
    o.append('</g></g>')
    ty = PLATE_H * s + 40
    notes = [
        f'Plate {PLATE_W} x {PLATE_H} mm (19" 1U). Red dashed = {RACK_OPEN} mm rack opening. Board {BOARD_W} x {BOARD_H} mm, centered.',
        f'16 x Amphenol 031-5539 at {PITCH} mm (0.75") pitch, ordered IN0 OUT0 ... IN7 OUT7. Orange = one isolated island per channel.',
        f'White band y {BARRIER[0]}-{BARRIER[1]} mm: no copper (ISOW7721 barrier). Blue = FPGA/USB/5 V domain. Min copper gap between islands '
        f'{PITCH - 2 * POST:.2f} mm (post pads).',
        'PCB-to-plate spacing 13.8 mm (fixed by the BNC). Plate cutout per BNC: 12.83 mm D-hole, 11.7 mm across the flat.',
    ]
    for i, t in enumerate(notes):
        o.append(f'<text x="20" y="{ty + i * 16}">{t}</text>')
    o.append('</svg>')
    with open(OUT, 'w', encoding='utf8', newline='\n') as f:
        f.write('\n'.join(o))
    print('wrote', OUT)


if __name__ == '__main__':
    main()
