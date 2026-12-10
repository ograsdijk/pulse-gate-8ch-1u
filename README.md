# Pulse Gate 8ch 1U

An 8-input / 8-output pulse gate built on a Digilent Cmod A7-35T, on a single
board behind a bare 1U front plate.

![Back of the board](docs/img/pcb_bottom.png)

- A single vertical board (385 × 40 mm, 4 layers) sits directly behind a bare 1U
  plate, with no chassis. Sixteen straight bulkhead BNCs go through a red-anodised
  1/8" aluminium plate, and the Cmod and logic are on the back face. The board was
  laid out for the isolated Amphenol 031-5539; the build uses the isolated Molex
  73131-5003, which has the same pin pattern, so the metal plate never joins the
  channels. (Rev A was ordered assuming the non-isolated 73131-5005 and a G10
  plate; that combination is superseded.)
- **Every channel is galvanically isolated** with its own ISOW7721F, which is a
  digital isolator with a built-in isolated DC-DC converter. Only EN and PULSE
  cross the isolation barrier.
- External 5 V (J1) powers only the isolators. The Cmod stays on USB. Its VU pin
  is never fed from outside.
- Two indicator LEDs per channel (GATE and ACT) shine through light pipes in the
  front plate.

**Status:**
- **Rev A:** ordered from JLCPCB in December 2026, with SMT assembly on both
  sides.
- **Build:** the PCB is generated and routed by script, and `build.ps1` passes
  every check: ERC, DRC with zones refilled, connectivity, schematic parity, the
  isolation audit, the JLC BOM/CPL audit and the fab-package check.
- **RTL:** the FPGA RTL is still the 16-channel version.
- **Since the order:** the outputs in `fab/` have pin-1 and cathode marks on the
  silkscreen, which the rev A boards lack. The placement file is identical to
  the order. The copper comes from the same scripts but wasn't compared
  against the uploaded files.
- **Open items:** see `DESIGN_NOTES.md`.

## Files

| Path | Contents |
|---|---|
| `hardware/` | KiCad 10 project: the root sheet plus `channel.kicad_sch`, used eight times as CH0–CH7, and the generated footprint and symbol libraries |
| `scripts/` | The generators and project checks (see Build). `from_16ch/` holds the Cmod footprint, the SOT-23-5 footprint, the symbol library and the project template from the earlier 16-channel design |
| `tools/` | Shared KiCad, JLCPCB and front-panel utilities used by the build |
| `fab/` | Gerbers, drills, STEP, JLC BOM/CPL, hand-fit list, audits and release manifest |
| `mechanical/` | 1U front plate: DXF cut and engraving files, STEP, dimensioned PDF |
| `docs/` | Schematic and PCB PDFs, renders, board geometry, footprint drawings |
| `datasheets/` | Datasheets and drawings for the key parts (vendor copyright, see `LICENSE.md`) |
| `BOM.md`, `DESIGN_NOTES.md` | Parts, sourcing, CPL orientation table; design decisions and open items |

## Build

Requirements (Windows, PowerShell):
- **KiCad 10.0:** the build finds it in the default user install, or set
  `KICAD_BIN` to its `bin` folder. The build uses KiCad's own Python and
  `kicad-cli`.
- **Python 3.12 environment:** with `tools/requirements-hardware.txt` installed
  (ezdxf, cadquery, reportlab, pymupdf), needed for the front plate only. The build
  uses the repository's `.venv-cad` (not committed), or `CAD_PYTHON` if set:

  ```powershell
  uv venv --python 3.12 .venv-cad
  uv pip install --python .venv-cad/Scripts/python.exe -r tools/requirements-hardware.txt
  ```

```powershell
./build.ps1                 # regenerate everything and validate
./build.ps1 -SkipRender     # skip the 3D renders
./build.ps1 -RefreshParts   # also re-query live JLC stock
```

Pipeline:

1. `scripts/gen_footprints.py` builds the footprint library.
2. `scripts/gen_schematic.py` builds the schematic.
3. The netlist is exported and `scripts/check_draft.py` checks it: the pin map,
   isolation of each channel, and that the external 5 V stays off VU.
4. `scripts/gen_pcb.py` places the parts and routes the board, using
   `scripts/router.py`.
5. `tools/kicad/validate.ps1` runs ERC, DRC and schematic parity. It fails on
   any violation, warnings included.
6. `scripts/check_isolation.py` audits the isolation gaps.
7. `tools/kicad/export_board.py` writes the BOM and CPL.
   `scripts/check_cpl.py` places JLC's own package models
   (`scripts/jlc_packages.json`) and checks that every pad lands on the board.
   `tools/jlcpcb/audit_bom.py` checks assembly coverage.
8. `tools/mechanical/front_panel.py` generates the 1U plate from
   `mechanical/front_panel_spec.json`.
9. `tools/kicad/export_release.ps1` exports the Gerbers, drills, STEP model and
   renders into a fresh folder, then `verify_fab_package.py` checks them.

The scripts are the source of truth: hand edits to the `.kicad_pcb` are lost
on the next build. Two builds give identical geometry; KiCad's object order and
IDs differ between runs.

## Ordering

- **PCB:** `fab/pulse_gate_8ch_1u_gerbers.zip` (4 layers, 1.6 mm).
- **Assembly:** `fab/BOM_jlcpcb.csv` and `fab/CPL_jlcpcb.csv`.
  - All SMD parts are on the back (Bottom), except the 16 indicator LEDs on
    the front (Top).
  - Rotations are corrected to JLC's package models (`BOM.md`, "CPL
    orientation").
  - JLC also fits J1, J2 and the two Cmod socket strips, which are through-hole.
- **Front plate:** `mechanical/front_panel/front_panel_manufacturing.zip`.
- **Hand-fit** (`fab/hand_fit.csv`, which still names the rev A 73131-5005): the
  16 isolated Molex 73131-5003 BNCs (front side,
  soldered after bolting to the plate) and the Cmod A7 module.
- **Mouser:** everything JLC doesn't assemble (the hand-fit parts, light pipes,
  the 5 V plug, spare isolators). Upload `order_mouser.csv` (2 boards) to
  Mouser's BOM Tool.

## License

Hardware and documentation: CERN-OHL-P-2.0. Build and generator code: MIT.
See [LICENSE.md](LICENSE.md) for the scope and the third-party material.
