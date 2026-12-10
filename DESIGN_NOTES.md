# Design notes (draft)

## Channel (one of eight, each on its own isolated island)

`BNC in → TPD1E10B06 clamp → 220 Ω → (100 kΩ pulldown) → LVC1G17 → LVC1G08 A`

`FPGA EN → ISOW7721F INA → OUTA → LVC1G08 B (10 kΩ pulldown)`

`LVC1G17 Y → ISOW7721F INB → OUTB → FPGA PULSE`

`LVC1G08 Y → 33 Ω → (100 kΩ pulldown, TPD1E10B06 clamp) → BNC out`

- **The gating path stays entirely on the isolated side,** so the isolator's
  8–16 ns delay only affects what the FPGA sees, not the pulse edges themselves.
- **Not 50 Ω:** the 33 Ω resistor back-terminates the coax for high-impedance
  loads. Inputs are high impedance with a 100 kΩ pulldown. The LVC1G17 tolerates
  5 V inputs, and the TPD1E10B06 has a 5.5 V working voltage.
- **Isolated rail voltage:** VISOOUT is 3.3 V with RVL fitted (the default).
  Moving the 0 Ω to RVH gives 5 V logic levels on that channel, but the Schmitt
  thresholds then scale up, so 3.3 V input signals would be marginal.
- **Isolator wiring:** VISOIN is tied directly to VISOOUT, and GISOIN directly
  to GND2 (the datasheet allows this). The ferrite beads TI suggests for lower
  emissions are left out.

## Front-panel indicators (per channel, FPGA side only)

- **GATE (yellow-green, under OUT):** EN → SN74LVC1G17 buffer → 390 Ω → LED, about 3 mA.
  The FPGA's EN pin only drives a CMOS input (a few pF, µA), so EN's level and
  edges are unchanged. EN only selects which pulses pass; the output edges are
  made by the AND gate on the isolated side.
- **ACT (orange, under IN):** PULSE (the isolator's output to the FPGA) →
  SN74LVC1G123 one-shot, retriggered on rising edges, about 50 ms (100 kΩ ×
  470 nF, K ≈ 1.0–1.1 at 3.3 V) → 390 Ω → LED. This is also a CMOS-input tap:
  every edge still reaches the FPGA unchanged, so pulse counting, BURST and
  WINDOW/TRIGGER work exactly as before.
- **No firmware involvement:** the LEDs show the hardware state directly.
- **Power:** from the USB-derived +3V3, so with USB unplugged both LEDs are off
  (and the gates are closed).
- **Isolation:** all indicator nets are named `F_*`. `check_draft.py` and
  `check_isolation.py` both confirm they never touch an island.
- **Mounting:** 0603 top-emitting LEDs on the board's front face, centred under
  each IN/OUT jack, and placed by JLC. They are the only front-side SMD parts, so
  the order needs two-sided assembly. A Bivar PLP2-625 light pipe in each 2.92 mm
  plate hole carries the light out. Its 15.9 mm body behind the 0.8 mm flange
  ends 0.9 mm above the board, about 0.3 mm over the LED, so nearly all the light
  enters the pipe.
- **LED choice:** Kento KT-0603YG (yellow-green, GATE) and KT-0603Y (amber,
  ACT), from one family, both about 2 V, and top-emitting so the light goes
  straight into the pipe (side-view parts would waste it). Blue, true green and
  white were rejected: their 2.7–3.2 V forward voltage needs 5 V drive and extra
  parts. Red reads as "fault". The amber is about 5× brighter, so RLA is 1.5 kΩ
  against 390 Ω for RLG; tune after the first board.

## Power and fail-safe behaviour

| Supply state | Result |
|---|---|
| USB only | Isolators get VIO but no VDD, so the channels are unpowered. PULSE defaults low and the outputs are held low by RPO. |
| External 5 V only | VIO is off and EN is tied to VIO, so the converters stay off. The channels are unpowered and nothing is fed back into the FPGA. |
| Both | Normal operation. Each EN is low (gate blocked) until the FPGA drives it, thanks to RENF/REN and the F-suffix default-low outputs. |

- **External 5 V path:** J1 (pluggable screw terminal) → F1 (3 A PTC) → Q1 (P-FET reverse-polarity
  protection) → D1 (SMBJ5.0A) → +5V_EXT → each isolator's VDD only. The supply
  ground is the FPGA/USB ground.
- **VU is never fed from outside.** Digilent warns against powering VU while a
  USB host is attached; the module has only one diode for protection.
- **Supply sizing:** the converter is 46% efficient at full load. At 70 mA of
  isolated load, TI lists 127 mA typical VDD current per isolator. Real channel
  loads are much lower and depend on pulse rate and cable capacitance. Use a
  5 V / 3 A adapter, then measure the actual draw on the first board.

## FPGA (not changed yet)

- **Pin map** keeps the 16ch assignments: PULSE0–7 on DIP 1–8 (M3, L3, A16, K3,
  C15, H1, A15, B15) and EN0–7 on DIP 48–41 (V8, U8, W7, U7, U3, W6, U2, U5).
- **AUX0–3** use DIP 9–12 (A14, J3, J1, K2) on J2.
- **RTL to do:** parameterise `pulse_gate_top.sv` for 8 channels, trim the
  `.xdc`, and make the serial commands reject channels 8–15.

## Footprints (from the drawings, 2026-10-26)

`scripts/gen_footprints.py` writes them into `hardware/PulseGate8.pretty`.

- **BNC_Amphenol_031-5539_Vertical:** KiCad's stock footprint, checked against
  Amphenol drawing 31-5539 rev H (`datasheets/amphenol_031-5539_drawing.pdf`).
  Mirroring the drawing's rear view gives the same pad pattern. Pad 1 is the
  centre contact, pad 2 the outer contact (ISO_GND), and the two steel posts are
  pad 3 (BNC_BODY). BNC_BODY is deliberately tied to nothing.
  - **Fitted jack (after the PCB order, 2026-10-27): Molex 73131-5005.** Its
    PCB pattern is the same (catalog page R-5, diagram 1; centre and ground pins
    0.89 mm holes 2.54 mm apart, 2.01 mm posts on a 10.2 mm diagonal), so it
    drops into this footprint. It is not isolated: its posts and shell are its
    outer contact, so on the ordered board each channel's BNC_BODY net simply
    becomes that channel's ISO_GND through the jack. BNC_BODY connects only the
    two jacks of one channel, so no channels are joined. Its 10.3 mm centre pin
    sticks out behind the board: trim it after soldering.
  - With the 73131-5005 the shell, thread and nut are channel ground, so its
    plate would have to be G10/FR4.
  - **Build jack (2026-12-10): Molex 73131-5003**, the isolated member of the
    same family (Molex sales drawing SD-73131-5003: black PBT housing between
    shell and outer contact, same PCB holes, 12.83 / 5.54 panel D-hole, 5.5 mm
    max panel, 5 in·lb max). Its posts and shell sit on BNC_BODY as the
    031-5539's would, so the plate is now 1/8" aluminium (red Type II anodise,
    white laser marking). Molex gives no isolation voltage: meter-check a sample.
    The schematic still names the 73131-5005 (rev A as ordered).
- **SOIC20W_DFM_ISOW7721:** built from TI's DFM0020A land pattern: 1.65 × 0.6 mm
  pads with 9.75 mm between row centres. KiCad's generic SOIC-20W uses 2.05 mm
  pads with 9.3 mm row spacing, so it isn't used. A rule area keeps all copper
  out of the 8.1 mm gap across the barrier on every layer.
- **Texas_DPY0002A_0.6x1mm_P0.65mm:** KiCad's stock footprint, which matches TI's
  0.3 × 0.5 mm pads at 0.7 mm pitch.
- **TerminalBlock_Kangnex_2EDGV_1x02_P5.08mm_Vertical:** built from Kangnex's
  WJ2EDGV customer drawing (LCSC C8461). Ø1.60 mm holes at 5.08 mm pitch, 3.70 mm
  from the back wall of the 10.16 × 8.30 mm housing, which is 12.20 mm tall.
  Pin 1 (square pad) is +5 V. The plug goes in perpendicular to the board, so
  on the back face the wires leave straight backwards into the rack.
- **Polarity marks (added 2026-12-08, after rev A was ordered):**
  - **Why:** the stock outlines are stripped (`strip_silk`) because the back is too
    dense. That left no polarity marks, so JLC held SMT order SMT026112065532 to
    ask about UM0–7, D1, DLA/DLG and J1. All of them were placed correctly, as
    their DFM images showed.
  - **The marks now generated:**
    - UM: a dot above pad 1
    - D1 and the LEDs: a bar beside pad 1, the cathode
  - **Sizes:** 0.15 mm lines, at least 0.15 mm from the pads.
  - **No mark needed:** SOT-23 and SOT-23-5 parts (their pad pattern fixes the
    orientation), and the ISOW7721 and J1, which already carry marks.
  - **Datasheet numbering:** KENTO's datasheet numbers the anode ① and the
    cathode ② (the end with the green mark), the reverse of KiCad's pad numbers.
    LED cathodes go on pad 1 (GND).
  - **Rev A boards:** they don't have these marks. Use this note and the
    assembly drawing to check polarity.

## Layout as built (`scripts/gen_pcb.py`)

The board is 385 × 40 mm, 4 layers, 1.6 mm thick, with 0.15 mm clearance,
0.2 mm signal tracks (0.15 mm on the bus), and 0.5/0.25 mm vias. The F side
faces the plate and carries only the 16 BNCs. Everything else, including the
Cmod sockets and J1/J2, is on B. KiCad's top view is therefore the operator's
front view.

**Channels.** Each channel occupies a 38.1 mm cell, with BNCs at 19.05 mm pitch
(IN0 OUT0 … IN7 OUT7) and their centres 9.0 mm from the top edge.

| Domain | F.Cu | In1 | In2 | B.Cu |
|---|---|---|---|---|
| Island n (y < 20.4) | ISO_GND | ISO_GND | ISO_VCC | ISO_GND pour + logic |
| FPGA band (y > 29.6) and end section (x > 311.5) | +5V_EXT pour + PULSE bus | GND | EN bus + +3V3 strip (y > 35.8) | GND pour + parts |

- **Barrier:** y 20.95–29.05 is a rule area with no tracks, vias or pours on
  any layer. It continues up the 8 mm gap between island 7 and the end
  section, and each ISOW7721 footprint carries its own barrier keepout.
- **EN/PULSE bus:** built deterministically. Each channel drops through a via
  under isolator pin 2 (EN, to In2) or pin 3 (PULSE, to F.Cu). The bus has 8
  lanes per layer at 0.3 mm pitch, with channel 7 on top so no lanes cross.
  - PULSE lanes rise straight into the lower Cmod row (pins 8…1).
  - EN lanes rise just left of the Cmod into the gap between its rows, then
    up into the upper row (pins 41…48).
- **Local routing:** the router (`scripts/router.py`, 0.05 mm grid A*)
  connects each channel's signals, the BNC body posts (BNC_BODY netclass,
  0.5 mm clearance), the end-section power and AUX nets, and every SMD pad on
  a plane net to a via inside that plane.
- **Indicators:** each channel's GATE and ACT LEDs are on the front face at
  board y 37.6, under the OUT and IN jacks. Their drivers sit beside them below
  the bus, where plane vias are allowed. Each channel's power pins are fanned
  out first, then the short LED links, then EN/PULSE. EN/PULSE taps join at the
  bus via, never partway along a lane.
- **End section:** the Cmod is on the back, with USB facing the right-hand
  board edge. J1 (5 V) is in the top-right corner. J2 sits directly below Cmod
  pins 9–12. The U33/C1/C2 LDO is below the Cmod's VU pin.

**Validation (from `build.ps1`, 2026-10-26):**

- ERC: 0. DRC with refilled zones: 0 violations of any severity, 0
  unconnected, 0 parity issues.
- Isolation audit: islands to FPGA side 8.16 mm, islands to each other ≥ 4.01 mm,
  BNC body to its own island 0.51 mm.
- Assembly audit: PASS. Live stock audit: PASS for all 20 LCSC parts.
- Fab package: verified 4-layer release.

## 5 V input orientation and 3D models

- **J1 orientation:** J1 is a vertical pluggable header. Its plug goes in
  perpendicular to the board, and the wires leave in the board plane from the
  header's open side. Because the board stands vertically, that side faces the
  board's right-hand end. The wires run sideways into the ~30 mm gap before the
  rack rail and then back, never up or down into neighbouring units. The Cmod's
  USB cable leaves the same way. `gen_pcb.py` picks the rotation from the
  footprint's courtyard and refuses any other.
- **3D models:** every footprint has one.
  - BNC: generated envelope from the Amphenol drawing (`scripts/gen_bnc_model.py`).
  - J1: Phoenix MSTBVA 2.5/2-G-5.08 (the header the Kangnex copies).
  - Cmod: two 1×24 socket strips.
  - ESD diodes and fuse: same-size 0402 and 1812 bodies, because KiCad ships no
    exact models for those packages.
  - LEDs: KiCad's stock 0603 LED. The light pipes are not modelled.

## Open items before ordering

1. **Molex sample:** measure the 73131-5003 body height (sets the light-pipe gap;
   the drawing doesn't dimension it), check which way its thread flat faces and
   meter its shell-to-outer-contact isolation before cutting the plates.
2. **Isolation level:** confirm the expected voltage between channels. The
   4.9 mm gap between islands assumes functional ground-loop breaking, not a
   safety rating.
3. **Plate:** generated in `mechanical/front_panel/` (see its README): 16 D-holes,
   flat up, Y = 33.225 mm, 1/8" aluminium, red anodise, white laser marking
   (`front_panel_laser_marking.pdf`). Settle item 1 and fit one jack in a
   sample hole first.
4. **Board length:** check JLC price and availability for 385 mm.
5. **Placement review:** CPL rotations and origins are now corrected to JLC's
   package models, and `check_cpl.py` checks them (see BOM.md, "CPL
   orientation"). The JS1/JS2 rows are generated from the Cmod pins. Still look
   over JLC's placement preview once when ordering.
   - 2026-11-18, JLC DFM: UM0–7 (SN74LVC1G123DCTR) did not fit their pads. The
     footprint read TI's DCT0008A "(3.8)" as the span across the pads' outer
     edges, but it is the distance between pad centres. The pads sat at ±1.35 mm,
     mostly under the body, while the lead feet are at ±1.65–2.05 mm. They are
     now at ±1.9 mm. JLC's model puts the lead centres at ±1.80 mm, so the
     placement check passes at its normal 0.3 mm tolerance; the 0.5 mm exception
     that had hidden this has been removed. CUM moved 0.7 mm outward to keep the
     RT → pin 7 track.
6. **Mounting:** the only support is the 16 BNC nuts. Decide whether a bracket
   at the end section is needed; that would mean adding mounting holes.
7. **FPGA:** parameterise the RTL for 8 channels and trim the `.xdc`.
8. **Isolator supply:** JLC had 19 ISOW7721F on 2026-10-27 and 67 on 2026-11-20
   (8 per board). Recheck with `./build.ps1 -RefreshParts`; if short, buy from
   DigiKey/Mouser and consign them.
9. **Light pipes:** check PLP2-625 retention in the 1/8" plate on a sample hole.
   Do not go thinner than about 3 mm: the fixed 15.9 mm pipe would move toward
   the LEDs (only about 0.3 mm clearance at 3 mm).
10. **Floating islands:** consider a do-not-fit bleed resistor footprint per
   island if static build-up on unplugged channels turns out to be a problem.
