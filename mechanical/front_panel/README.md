# 1U front plate (16 × BNC)

Current package: front_panel_manufacturing.zip.

- 01_panel_cut_only.dxf: finished through-cuts in mm; waterjet/laser CAM input.
- 02_front_engraving_only.dxf: front-face marking artwork as single-stroke vector
  lines (same datum as the cut file).
- 03_panel_cut_and_engraving_layers.dxf: combined review file. Process the CUT and
  ENGRAVE_FRONT layers separately.
- front_panel_dimensioned.pdf: dimensions, tolerance, datums and assembly notes.
- front_panel_laser_marking.pdf: marking drawing for the vendor: finish, mark
  colour, and every string's text, cap height, centre X and baseline Y.
- front_panel.step: one reimported, validated solid.
- inspection_coordinates.csv, validation_report.txt, manufacturing_manifest.sha256:
  coordinates, CAD checks and traceability.

**Plate:** 482.6 × 44.45 × 3.175 mm (1/8") aluminium, 5052-H32 or 6061-T6.
Datum: front view, left and bottom edges.

**Finish and marking:** anodise per MIL-A-8625 Type II, Class 2 (dyed), red;
colour match between lots not required. Laser-mark the front face only, white
(anodise removed to bare metal), from 02_front_engraving_only.dxf. See
front_panel_laser_marking.pdf.

**PCB position:** the 385 × 40 mm PCB sits parallel behind the plate and is
centred on it. Its top edge is at plate Y 42.225, and its component face is
about 14.1–14.8 mm behind the plate's rear face (the Molex 73131 body height is
not dimensioned on its drawings; measure a sample).

**BNC holes:**
- 16 jacks at X = 58.80 to 344.55, 19.05 mm pitch, Y = 33.225, ordered
  IN0 OUT0 … IN7 OUT7.
- Jack: **Molex 73131-5003**, the isolated member of the 73131 family (black
  PBT housing between the shell and the outer contact). It drops into the
  board's 031-5539 footprint: same pin and post pattern as the 73131-5005.
- D-cuts: 13.03 mm diameter, 12.155 mm across the flat, **flat up**. That is
  Molex sales drawing SD-73131-5003 (12.83 +0.13/0 hole, flat 5.54 +0.08/0 from
  centre) plus 0.10 mm per edge. The drawing doesn't say which way the flat
  faces relative to the pins, so fit one jack in a sample hole first.
- 1/2"-28 UNEF thread, 5.5 mm maximum panel, jam nut and lock washer supplied,
  **5 in·lb maximum** tightening torque.

**Light-pipe holes:** 16 × 2.92 mm (+0.08/−0.05; Bivar's recommended hole for
the PLP2) at Y = 4.625: ACT under each IN jack and GATE under each OUT jack.
Their centres come straight from the 0603 LED footprints. Bivar PLP2-625 pipes
(15.9 mm) press in from the front. Bivar rates them for 1.2–2.4 mm panels, but
**do not thin the plate**: the pipe length is fixed, so a 2.3 mm plate moves the
tips up to 0.7 mm closer to the board, and the 3 mm design left only about
0.3 mm over the LEDs. Check retention in the 1/8" plate on a sample.

**Isolation:** with the 73131-5003 the shells, threads and nuts touch the
aluminium plate (and the rack), while each channel's ground stays on its own
outer contact. Molex gives no isolation voltage on the drawing: on a sample jack,
check with a meter that the shell and thread do not connect to the outer contact
or the posts. Do not fit the non-isolated 73131-5005 in a metal plate; it would
join all 8 channels.

**Before cutting:** test one D-hole with a real jack. The fit allowance is not
kerf compensation; apply kerf in CAM.

**Assembly:** tighten all 16 nuts (5 in·lb max) before soldering the BNC pins.
The PCB is supported only by the jacks, and no load rating is claimed.

Rebuild with ../../build.ps1. The spec is ../front_panel_spec.json, the
generator is ../../tools/mechanical/front_panel.py and the marking drawing comes
from ../../scripts/panel_marking_drawing.py (paths relative to this folder). The
geometry comes from the finished PCB, whose SHA256 the output records. The Molex
catalog page (73131-5005) is kept in sources/; the 73131-5003 sales drawing is at
https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/731/73131/731315003_sd.pdf
