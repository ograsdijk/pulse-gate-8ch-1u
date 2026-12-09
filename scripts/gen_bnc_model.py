"""Envelope STEP model of the Amphenol RF 031-5539 for 3D checks (KiCad ships none).

    tools/.venv-cad/Scripts/python.exe scripts/gen_bnc_model.py

Dimensions from Amphenol customer drawing 31-5539 rev H, in the footprint's frame
(origin on the centre contact, KiCad Y down, Z up out of the F side):
  housing   14.5 wide, Y -7.42..+8.18 (feet toward +Y), Z 0..13.8 (incl. 0.65 standoff)
  thread    1/2"-28 as a 12.7 mm cylinder, Z 13.8..22.7, D-flat 11.7 across, flat toward -Y
  bayonet   9.6 mm cylinder with two lugs, Z 22.7..34.7
It is an envelope for clearance checks, not a manufacturer model.
"""
import os
import sys

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'hardware', '3d', 'BNC_Amphenol_031-5539_envelope.step')


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    # cadquery's Y is up; KiCad's model Y is the footprint's -Y, so build with y -> -y.
    housing = cq.Workplane('XY').box(14.5, 15.6, 13.8, centered=(True, False, False)).translate((0, -8.18, 0))
    thread = cq.Workplane('XY').workplane(offset=13.8).circle(6.35).extrude(8.9)
    flat_cut = cq.Workplane('XY').workplane(offset=13.8).center(0, 6.35 + 11.7 - 12.7 + 5).rect(14, 10).extrude(8.9)
    thread = thread.cut(flat_cut)            # flat on +y here = -Y in the footprint (opposite the feet)
    bayonet = cq.Workplane('XY').workplane(offset=22.7).circle(4.8).extrude(12.0)
    lugs = (cq.Workplane('XY').workplane(offset=22.7 + 7.0).center(5.2, 0).box(1.2, 1.4, 1.6, centered=(True, True, False))
            .union(cq.Workplane('XY').workplane(offset=22.7 + 7.0).center(-5.2, 0).box(1.2, 1.4, 1.6, centered=(True, True, False))))
    body = housing.union(thread).union(bayonet).union(lugs)
    cq.exporters.export(body, OUT)
    solid = cq.importers.importStep(OUT).val()
    assert solid.isValid()
    print('wrote', OUT)


if __name__ == '__main__':
    main()
    if sys.platform == 'win32':      # OCP teardown crash on this machine; see tools/mechanical/README.md
        sys.stdout.flush()
        os._exit(0)
