# Bill of materials (draft)

Stock figures are **JLCPCB assembly stock observed on 2026-10-26** with
`tools/jlcpcb/jlc_search.py` (Amphenol stock from its distributor table on the
same day). They are dated observations, not guarantees. Rerun before ordering.

## New parts for this board

| Function | Refs (per board) | Part | LCSC | Stock 2026-10-26 | Notes |
|---|---|---|---|---|---|
| Isolator + isolated DC-DC | UI0–7 (8) | TI **ISOW7721FDFMR** | C5361954 | **19 at JLC** (Extended) | 1/1 channels, 100 Mbps, separate VIO/VDD, F = outputs default low. 19 is only about two boards: buy extra from DigiKey/Mouser or consign. |
| BNC jack | JIN0–7, JOUT0–7 (16) | Molex **73131-5003** (footprint drawn for Amphenol 031-5539) | none | DigiKey 0731315003: non-stock, about 10 wk factory lead time (2026-12-09); check Mouser. Alternative: Amphenol 031-5539, DigiKey about $7.14 at 10+ | 50 Ω, straight PCB through-hole, bulkhead; jam nut and lock washer included. **Isolated** (black PBT housing between shell and outer contact), so the plate can be aluminium. Same pin pattern as the 031-5539 and the 73131-5005. Hand-fitted. The rev A schematic, `fab/hand_fit.csv` and `docs/draft.net.xml` still name the non-isolated 73131-5005 chosen at order time (2026-10-27); it must **not** be fitted in a metal plate. |
| Signal ESD | DIN0–7, DOUT0–7 (16) | TI **TPD1E10B06DPYR** | C48260 | 299,077 | 5.5 V working, about 12 pF, bidirectional. The SOD-523 variant C3013901 (TPD1E10B06DYARQ1) is easier to hand-solder. |
| 5 V input header | J1 | Kangnex **WJ2EDGV-5.08-02P-14-00A** | C8461 | 50,004 | 2-pin 5.08 mm vertical pluggable header, 10 A / 300 V. Pin 1 = +5 V, pin 2 = 0 V. Through-hole: JLC can fit it, or solder it by hand. |
| 5 V input plug | (loose, not on the board) | Phoenix Contact **MSTB 2,5/2-ST-5,08** (1757019) | none | Mouser/DigiKey | Screw plug, 12–24 AWG. The Kangnex header copies Phoenix's MSTBVA, so this is the standard mate, but try the first plug on a header before ordering more. |
| Input PTC | F1 | RUILON **SMD1812P300TF** | C21004 | 3,813 | 3 A hold / 5 A trip, 8 V, 1812 |
| Reverse-polarity FET | Q1 | AOS **AO3401A** | C15127 | 711,210 (Basic) | P-channel, about 60 mΩ at 4.5 V |
| 5 V TVS | D1 | Brightking **SMBJ5.0A** | C78423 | 107,909 | Unidirectional, SMB |
| Gate resistor | RG1 | 1 kΩ 0603 0603WAF1001T5E | C21190 | Basic | |
| 47 µF bulk | CBULK1, CVDA0–7, CISA0–7 | Samsung CL31A476MPHNNNE 10 V X5R 1206 | C96123 | 588,773 (Basic) | TI recommends 47 µF on VDD and VISOOUT |
| 10 nF | CVDC0–7, CISC0–7 | FH 0603B103K500NT | C57112 | Basic | |
| 220 Ω input series | RIN0–7 | 0603WAF2200T5E | C22962 | Basic | |
| 33 Ω back-termination | ROUT0–7 | 0603WAF330JT5E | C23140 | Basic | |
| VSEL straps | RVL0–7 fitted, RVH0–7 DNP | 0 Ω 0603WAF0000T5E | C21189 | | RVL = 3.3 V isolated logic (default) |
| GATE LED (yellow-green) | DLG0–7 | Hubei KENTO **KT-0603YG**, 0603, top-emitting, 567–573 nm, 2.0–2.2 V | C2289 | 70,073 | JLC places it on the **front (Top)** side under a light pipe |
| ACT LED (amber) | DLA0–7 | Hubei KENTO **KT-0603Y**, 0603, top-emitting, 584–594 nm, 2.4 V | C2287 | 121,702 | Same family; much brighter, hence RLA 1.5 kΩ |
| AND gate | UG0–7 | Diodes **74LVC1G08W5-7** (SOT25) | C176929 | 1,476 (2026-11-20) | Replaces TI SN74LVC1G08DBVR (C7666: 22 left at JLC). Same pinout (1 A, 2 B, 3 GND, 4 Y, 5 VCC), ±24 mA at 3 V, tpd ≤ 4.5 ns at 3.3 V / 50 pF, −40…125 °C; SOT25 fits the DBV footprint (Diodes land pattern ±1.2 mm). Datasheet DS32199 rev 11-2. |
| ACT one-shot | UM0–7 | TI **SN74LVC1G123DCTR** | C123302 | 42,376 | Retriggerable, about 50 ms with RT/CT |
| Input / GATE buffer | UB0–7, UL0–7 | Nexperia **74LVC1G17GV,125** (SOT753 = SOT-23-5) | C6076 | 1,569 (2026-12-02) | Replaces TI SN74LVC1G17DBVR (C7836: 1 left at JLC). Same pinout (1 n.c., 2 A, 3 GND, 4 Y, 5 VCC). UL isolates EN from the LED load. |
| One-shot timing | RT0–7, CT0–7 | 100 kΩ C25803; 470 nF CL10B474KA8NNNC C1623 | | | |
| LED resistors | RLG0–7 390 Ω, RLA0–7 1.5 kΩ | 0603WAF3900T5E / 0603WAF1501T5E | C23151 / C22843 | Basic | About 3 mA (GATE) and 0.6 mA (ACT); tune after the first board |
| Aux header | J2 | 1×6 2.54 mm straight pin header | C37208 | 84,614 (2026-11-18) | Spare Cmod DIP 9–12 (LEDs or trigger). Through-hole, fitted by JLC. |

## CPL orientation (JLCPCB placement)

The CPL rotations and origins are corrected to JLCPCB's own package models. On
2026-10-27 I read the EasyEDA pad data for every polarised part
(`scripts/jlc_packages.json`) and compared it with the KiCad footprints. The
corrections live in `JLC` in `scripts/gen_pcb.py`.

JLC turns bottom-side parts as seen from below, without mirroring. For those
parts the CPL angle is 180° − (KiCad angle − correction). Writing KiCad's raw
angle put the isolators 90° off and reversed D1 and J1.

| Part | Correction | Why |
|---|---|---|
| 74LVC1G08W5-7 (UG0–7) | +270° | EasyEDA's SOT25 model has the pins along X with pin 1 bottom-left; KiCad's DBV has them along Y |
| ISOW7721 (UI0–7) | +270° | EasyEDA has pin 1 bottom-left with the pins along X; KiCad has pin 1 top-left with the pins along Y |
| SOT-23-5 (UB, UL, U33), SOT-23 (Q1), SSOP-8 (UM) | +180° | EasyEDA puts pins 1… on +X; KiCad puts them on −X |
| J1 (2EDGV) | +180°, origin on the pad centroid | EasyEDA has the plug side at −Y and its origin between the pins |
| LEDs, D1, ESD, fuse, R/C | none | Pad 1 (the cathode, for the polarised ones) is at −X in both libraries |
| JS1/JS2 sockets | none | Written by `gen_pcb.py` on the Cmod pin rows (Y 28.62 / 13.38) |
| J2 (1×6 header) | +270°, origin on the pad centroid | EasyEDA has the pins along X with the origin centred; KiCad has them along +Y from pin 1 |

`scripts/check_cpl.py` places each JLC model where JLC would and fails the build
if any pad misses its board pad. This also catches a reversed diode, LED or IC.
Still compare the result with JLC's placement preview before confirming the
order.

## Ordered separately (Mouser)

For 2 boards, upload `order_mouser.csv` to Mouser's BOM Tool (first column =
Mfr. Part #, third = Quantity).

Everything JLC does not assemble is bought from Mouser or DigiKey. The links
search by part number; the JLC stock audit does not cover these, so check stock
when ordering.

| Item | Qty / board | Part | Links | Notes |
|---|---|---|---|---|
| BNC jack | 16 | Molex **73131-5003** (isolated) | [Mouser](https://www.mouser.com/c/?q=73131-5003) · [DigiKey](https://www.digikey.com/en/products/detail/molex/0731315003/2755895) | Jam nut and lock washer included; 5 in·lb max. Hand-soldered after bolting to the plate; trim the long centre pin. Check one sample with a meter: shell/thread must not connect to the outer contact. |
| FPGA module | 1 | Digilent **Cmod A7-35T** (410-328-35) | [Mouser](https://www.mouser.com/c/?q=410-328-35) · [DigiKey](https://www.digikey.com/en/products/result?keywords=410-328-35) | Plugs into the JLC-fitted sockets. |
| Light pipe | 16 | Bivar **PLP2-625** | [Mouser](https://www.mouser.com/c/?q=PLP2-625) · [DigiKey](https://www.digikey.com/en/products/result?keywords=PLP2-625) | Press-fits from the front into the 2.92 mm plate holes. Bivar rates 1.2–2.4 mm panels and the plate is 1/8" (3.175 mm), kept that thick so the pipe tips clear the LEDs; check retention on a sample. |
| 5 V screw plug | 1 | Phoenix Contact **MSTB 2,5/2-ST-5,08** (1757019) | [Mouser](https://www.mouser.com/c/?q=1757019) · [DigiKey](https://www.digikey.com/en/products/result?keywords=1757019) | Mates with J1. |
| Spare isolators | 8 per board short | TI **ISOW7721FDFMR** | [Mouser](https://www.mouser.com/c/?q=ISOW7721FDFMR) · [DigiKey](https://www.digikey.com/en/products/result?keywords=ISOW7721FDFMR) | Only if JLC's stock (19) is short; send to JLC as consigned parts. Must be the **F** grade. |

Not from a distributor: the front plate (`mechanical/front_panel/front_panel_manufacturing.zip`,
482.6 × 44.45 × 3.175 mm (1/8") aluminium, red Type II anodise, white laser marking per
`front_panel_laser_marking.pdf`; aluminium only because the 73131-5003 jacks are isolated)
and the external 5 V supply.

## Carried over from the 16ch board

TLV75533PDBVR
(C404027), 100 nF C14663, 1 µF C15849, 100 kΩ C25803, 10 kΩ C25804,
2 × 1×24 Cmod sockets C41376163, and the Digilent Cmod A7-35T (410-328-35),
which is fitted by hand.

## Rejected candidates

- **ADuM5211:** only 150 mW of isolated power, and the in-stock grade is the 1 Mbps "A" grade, too slow to watch the pulses.
- **ISOW7721 (no F):** its outputs default high, so it would enable the gates when the FPGA side is unpowered.
- **BWBNC-KE / BNC-KY (JLC stock):** not isolated, and no drawing was available.
