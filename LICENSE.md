# License scope

Copyright © 2026 Olivier Grasdijk.

- **Hardware, fab files and documentation:** the original hardware design, the
  generated design and fabrication files, and the project documentation are
  available under the [CERN Open Hardware Licence Version 2 – Permissive](LICENSES/CERN-OHL-P-2.0.txt).
- **Code:** the original build and generator code in `build.ps1`, `scripts/` and
  `tools/` is available under the [MIT License](LICENSES/MIT.txt).

## Third-party material

- **Footprints from KiCad's library:** these project-local footprints in
  `hardware/PulseGate8.pretty` are copies of footprints from the KiCad library:
  - `R_0603_1608Metric`
  - `C_0603_1608Metric`
  - `C_1206_3216Metric`
  - `LED_0603_1608Metric`
  - `D_SMB`
  - `Fuse_1812_4532Metric`
  - `SOT-23`
  - `Texas_DPY0002A_0.6x1mm_P0.65mm`
  - `BNC_Amphenol_031-5539_Vertical`

  `scripts/gen_footprints.py` strips their silkscreen outlines and adds polarity
  marks. The BNC footprint has its mounting posts renumbered. The upstream
  library contributors retain copyright. These footprints are distributed under
  [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt) with the KiCad library exception.
  [Upstream library](https://gitlab.com/kicad/libraries/kicad-footprints) ·
  [KiCad library license and exception](https://www.kicad.org/libraries/license/)
- **3D models:** the board references 3D models from the KiCad installation
  by path. Those models are not included in this repository.
- **Datasheets, drawings and catalogue pages:** these files in `datasheets/`
  and `mechanical/front_panel/sources/` are copies of documents published by
  their manufacturers:
  - Texas Instruments
  - Diodes Incorporated
  - Amphenol
  - Molex
  - Hubei KENTO
  - Kangnex
  - Bourns

  They remain the property of those manufacturers, are subject to their terms
  and are not covered by the licences above. They are included for reference
  only.
