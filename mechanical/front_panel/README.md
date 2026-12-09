# 1U front plate (16 × BNC)

Current package: front_panel_manufacturing.zip.

- 01_panel_cut_only.dxf: finished through-cuts in mm; waterjet/laser CAM input.
- 02_front_engraving_only.dxf: front-face engraving as single-stroke vector lines.
- 03_panel_cut_and_engraving_layers.dxf: combined review file. Process the CUT and
  ENGRAVE_FRONT layers separately.
- front_panel_dimensioned.pdf: dimensions, tolerance, datums and assembly notes.
- front_panel_3mm.step: one reimported, validated solid.
- inspection_coordinates.csv, validation_report.txt, manufacturing_manifest.sha256:
  coordinates, CAD checks and traceability.

**Plate:** 482.6 × 44.45 × 3 mm. Datum: front view, left and bottom edges.

**PCB position:** the 385 × 40 mm PCB sits parallel behind the plate and is
centred on it. Its top edge is at plate Y 42.225, and its component face is
about 14.1–14.8 mm behind the plate's rear face (the Molex 73131 body height is
not dimensioned on its catalog page; measure a sample).

**BNC holes:**
- 16 jacks at X = 58.80 to 344.55, 19.05 mm pitch, Y = 33.225, ordered
  IN0 OUT0 … IN7 OUT7.
- Jack: **Molex 73131-5005** (non-isolated; drops into the board's 031-5539
  footprint, same pin and post pattern).
- D-cuts: 13.00 mm diameter, 12.14 mm across the flat, **flat up**. That is
  Molex catalog page R-5, diagram 1 (12.8 / 5.54 centre-to-flat) plus 0.10 mm
  per edge. The page doesn't say which way the flat faces relative to the
  pins, so fit one jack in a sample hole first.

**Light-pipe holes:** 16 × 2.92 mm (+0.08/−0.05; Bivar's recommended hole for
the PLP2) at Y = 4.625: ACT under each IN jack and GATE under each OUT jack.
Their centres come straight from the 0603 LED footprints. Bivar PLP2-625 pipes
press in from the front; check retention in the 3 mm plate on a sample.

**Engraving:** IN/OUT under each jack, CH0–CH7 under each pair, ACT/GATE above
each LED, and the title on the right.

**Material and isolation:**
- **G10/FR4 only.** The 73131-5005 is not isolated: its shell, thread and nut
  are that channel's ground, so a metal plate would join all 8 channels (and
  tie them to the rack).
- The plate may be at most about 4 mm thick (8.64 mm thread: plate, washer and
  nut). Molex supplies the nut and washer with each jack.

**Before cutting:** test one D-hole with a real jack. The fit allowance is not
kerf compensation; apply kerf in CAM.

**Assembly:** tighten all 16 nuts before soldering the BNC pins. The PCB is
supported only by the jacks, and no load rating is claimed.

Rebuild with ../../build.ps1. The spec is ../front_panel_spec.json, and the
generator is ../../../tools/mechanical/front_panel.py (both paths relative to
this folder). The geometry comes from the finished PCB, whose SHA256 the output
records. The Molex catalog page is kept in sources/.
