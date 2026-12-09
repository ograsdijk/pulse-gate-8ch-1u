#!/usr/bin/env python3
"""Generate the pulse_gate_8ch_1u schematic draft and project-local symbol library.

    python scripts/gen_schematic.py

Writes into hardware/:
  PulseGate8.kicad_sym      project-local symbols (reused PulseGate symbols + new parts)
  pulse_gate_8ch_1u.kicad_sch  root sheet: power input, Cmod A7, 3V3 LDO, aux header
  channel.kicad_sch         one isolated channel, instantiated 8x as CH0..CH7
  pulse_gate_8ch_1u.kicad_pro, sym-lib-table

This generator is the source of truth for the schematic DRAFT only. Once layout
starts, switch to editing the native KiCad files and stop running this script.

Connectivity style: every used pin gets a short wire stub ending in a net label
(local label, or hierarchical label for nets that cross into the root sheet).
Unused non-NC pins get no-connect markers. There are no part-to-part wires.
"""
import os, re, uuid, json, textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
HW = os.path.join(PROJ, 'hardware')
SRC_LIB = os.path.join(PROJ, 'scripts', 'from_16ch', 'PulseGate.kicad_sym')
LIB = 'PulseGate8'
PROJECT = 'pulse_gate_8ch_1u'
NCH = 8


def uid(*key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'pulse_gate_8ch_1u/' + '/'.join(map(str, key))))


FONT = '(effects (font (size 1.27 1.27)))'
HIDE = '(effects (font (size 1.27 1.27)) hide)'

# ---------------------------------------------------------------- symbols

def reused_symbols():
    """Copy unchanged symbols from the 16ch PulseGate library."""
    text = open(SRC_LIB, encoding='utf8').read()
    out = {}
    for name in ['CMOD_A7', 'SN74LVC1G17', 'SN74LVC1G08', 'TLV75533', 'R', 'C', 'PWR_FLAG']:
        i = text.find(f'\n  (symbol "{name}"')
        j = text.find('\n  (symbol "', i + 5)
        if j < 0:
            j = text.rfind('\n)')
        out[name] = text[i + 1:j].rstrip()
    return out


def box(name, ref, value, desc, left=(), right=(), top=(), bottom=(), w=15.24, pitch=2.54,
        fp='', pin_names=True):
    """Rectangle symbol. Each side is a list of (name, number, etype) or None for a gap."""
    rows = max(len(left), len(right), 1)
    h = max(rows * pitch + pitch, 5.08)
    h = round(h / 2.54) * 2.54
    hw = w / 2
    lines = []
    def pin(etype, x, y, ang, nm, num):
        style = 'line'
        lines.append(f'      (pin {etype} {style} (at {x:g} {y:g} {ang}) (length 2.54) '
                     f'(name "{nm}" {FONT}) (number "{num}" {FONT}))')
    top_y = (rows - 1) * pitch / 2
    for k, p in enumerate(left):
        if p: pin(p[2], -hw - 2.54, round(top_y - k * pitch, 2), 0, p[0], p[1])
    for k, p in enumerate(right):
        if p: pin(p[2], hw + 2.54, round(top_y - k * pitch, 2), 180, p[0], p[1])
    for k, p in enumerate(top):
        if p: pin(p[2], round(-(len(top) - 1) * pitch / 2 + k * pitch, 2), h / 2 + 2.54, 270, p[0], p[1])
    for k, p in enumerate(bottom):
        if p: pin(p[2], round(-(len(bottom) - 1) * pitch / 2 + k * pitch, 2), -h / 2 - 2.54, 90, p[0], p[1])
    pn = '(pin_names (offset 1.016))' if pin_names else '(pin_names (offset 1.016) hide)'
    return (f'(symbol "{name}" {pn} (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
            f'    (property "Reference" "{ref}" (at 0 {h/2+1.27:g} 0) {FONT})\n'
            f'    (property "Value" "{value}" (at 0 {-h/2-1.27:g} 0) {FONT})\n'
            f'    (property "Footprint" "{fp}" (at 0 0 0) {HIDE})\n'
            f'    (property "Datasheet" "~" (at 0 0 0) {HIDE})\n'
            f'    (property "Description" "{desc}" (at 0 0 0) {HIDE})\n'
            f'    (symbol "{name}_0_1" (rectangle (start {-hw:g} {h/2:g}) (end {hw:g} {-h/2:g}) '
            f'(stroke (width 0.254) (type default)) (fill (type background))))\n'
            f'    (symbol "{name}_1_1"\n' + '\n'.join(lines) + '\n    )\n  )')


def new_symbols():
    s = {}
    s['ISOW7721'] = box(
        'ISOW7721', 'U', 'ISOW7721FDFMR',
        'Reinforced 1/1 digital isolator with integrated isolated DC-DC, F = default-low outputs',
        left=[('VIO', '1', 'power_in'), ('INA', '2', 'input'), ('OUTB', '3', 'output'),
              ('EN_IO1', '4', 'input'), ('EN', '5', 'input'), ('GNDIO', '6', 'power_in'),
              ('LF', '7', 'input'), ('CC', '8', 'bidirectional'), ('VDD', '9', 'power_in'),
              ('GND1', '10', 'power_in')],
        right=[('VISOIN', '20', 'power_in'), ('OUTA', '19', 'output'), ('INB', '18', 'input'),
               ('EN_IO2', '17', 'input'), ('NC', '16', 'no_connect'), ('GISOIN', '15', 'power_in'),
               ('NC', '14', 'no_connect'), ('VSEL', '13', 'input'), ('VISOOUT', '12', 'power_out'),
               ('GND2', '11', 'power_in')],
        w=20.32)
    s['BNC'] = box('BNC', 'J', 'BNC', 'Coaxial jack: 1 = center, 2 = outer contact, 3 = body/grounding posts',
                   left=[('In', '1', 'passive')], bottom=[('Ext', '2', 'passive'), ('Body', '3', 'passive')], w=7.62)
    s['ESD_BIDIR'] = box('ESD_BIDIR', 'D', 'TPD1E10B06', 'Bidirectional single-line ESD clamp',
                         top=[('A1', '1', 'passive')], bottom=[('A2', '2', 'passive')], w=5.08,
                         pin_names=False)
    s['TVS_UNI'] = box('TVS_UNI', 'D', 'SMBJ5.0A', 'Unidirectional TVS: 1 = K, 2 = A',
                       top=[('K', '1', 'passive')], bottom=[('A', '2', 'passive')], w=5.08)
    s['POLYFUSE'] = box('POLYFUSE', 'F', 'PTC', 'Resettable fuse',
                        left=[('~', '1', 'passive')], right=[('~', '2', 'passive')], w=5.08,
                        pin_names=False)
    s['PMOS_GSD'] = box('PMOS_GSD', 'Q', 'AO3401A', 'P-channel MOSFET, SOT-23: 1 = G, 2 = S, 3 = D',
                        left=[('D', '3', 'passive')], right=[('S', '2', 'passive')],
                        bottom=[('G', '1', 'input')], w=7.62)
    s['TERM_2P'] = box('TERM_2P', 'J', '5V IN', 'Pluggable 2-pin terminal: 1 = +5 V, 2 = 0 V',
                       right=[('+', '1', 'passive'), ('-', '2', 'passive')], w=7.62)
    s['LED'] = box('LED', 'D', 'LED', 'Indicator LED: 1 = K, 2 = A',
                   left=[('A', '2', 'passive')], right=[('K', '1', 'passive')], w=5.08)
    s['SN74LVC1G123'] = box(
        'SN74LVC1G123', 'U', 'SN74LVC1G123', 'Retriggerable monostable multivibrator',
        left=[('A', '1', 'input'), ('B', '2', 'input'), ('~{CLR}', '3', 'input'), ('GND', '4', 'power_in')],
        right=[('VCC', '8', 'power_in'), ('Rext/Cext', '7', 'passive'), ('Cext', '6', 'passive'), ('Q', '5', 'output')],
        w=12.7)
    s['HDR_1x06'] = box('HDR_1x06', 'J', 'HDR 1x06', '1x6 2.54 mm pin header',
                        right=[(str(i), str(i), 'passive') for i in range(1, 7)], w=5.08)
    return s


def pins_of(symtext):
    """[(name, number, etype, x, y, angle)] from symbol text (library coordinates)."""
    out = []
    for m in re.finditer(r'\(pin (\w+) \w+ \(at ([-\d.]+) ([-\d.]+) (\d+)\) \(length [\d.]+\)'
                         r'[^\n]*?\(name "([^"]*)"[^\n]*?\(number "([^"]*)"', symtext):
        et, x, y, a, nm, num = m.groups()
        out.append((nm, num, et, float(x), float(y), int(a)))
    return out


# ---------------------------------------------------------------- sheet writer

STUB = 2.54
OUTWARD = {0: (-1, 0, 180), 180: (1, 0, 0), 90: (0, 1, 270), 270: (0, -1, 90)}
# lib pin angle -> (dx, dy in schematic coords, label angle)


class Sheet:
    def __init__(self, name, paper='A3'):
        self.name, self.paper = name, paper
        self.items, self.used = [], set()

    def place(self, lib, symtext, ref, value, x, y, nets, fp='', fields=None, dnp=False,
              instances=None, hier=()):
        """nets: {pin number: net name | None (no-connect marker)}. Pins absent from nets
        must be no_connect type. hier: net names that use hierarchical labels."""
        self.used.add(lib)
        key = (self.name, ref)
        props = [('Reference', ref, True), ('Value', value, True), ('Footprint', fp, False),
                 ('Datasheet', '~', False)] + [(k, v, False) for k, v in (fields or {}).items()]
        txt = [f'  (symbol (lib_id "{LIB}:{lib}") (at {x:g} {y:g} 0) (unit 1) (in_bom {"no" if dnp else "yes"}) '
               f'(on_board yes) (dnp {"yes" if dnp else "no"}) (uuid {uid(*key)})']
        for k, (pname, pval, vis) in enumerate(props):
            dy = {0: -1, 1: 1}.get(k, 0) * 0  # fields stacked near symbol origin
            py = y + (-2.54 if pname == 'Reference' else 2.54 if pname == 'Value' else 0)
            txt.append(f'    (property "{pname}" "{pval}" (at {x:g} {py:g} 0) '
                       f'{FONT if vis else HIDE})')
        pins = pins_of(symtext)
        for nm, num, et, px, py, a in pins:
            txt.append(f'    (pin "{num}" (uuid {uid(*key, "pin", num)}))')
        if instances:
            txt.append(f'    (instances (project "{PROJECT}"')
            for path, r in instances:
                txt.append(f'      (path "{path}" (reference "{r}") (unit 1))')
            txt.append('    ))')
        txt.append('  )')
        self.items.append('\n'.join(txt))
        seen = set()
        for nm, num, et, px, py, a in pins:
            if num in seen:
                continue
            seen.add(num)
            ex, ey = round(x + px, 2), round(y - py, 2)
            if num not in nets:
                if et != 'no_connect':
                    raise SystemExit(f'{self.name}:{ref} pin {num} ({nm}) unassigned')
                continue
            net = nets[num]
            if net is None:
                if et != 'no_connect':
                    self.items.append(f'  (no_connect (at {ex:g} {ey:g}) (uuid {uid(*key, "nc", num)}))')
                continue
            dx, dy, la = OUTWARD[a]
            lx, ly = round(ex + dx * STUB, 2), round(ey + dy * STUB, 2)
            self.items.append(f'  (wire (pts (xy {ex:g} {ey:g}) (xy {lx:g} {ly:g})) '
                              f'(stroke (width 0) (type default)) (uuid {uid(*key, "w", num)}))')
            if net in hier:
                shape = 'input' if net == 'EN' else 'output' if net == 'PULSE' else 'passive'
                self.items.append(f'  (hierarchical_label "{net}" (shape {shape}) (at {lx:g} {ly:g} {la}) '
                                  f'{FONT} (uuid {uid(*key, "hl", num)}))')
            else:
                self.items.append(f'  (label "{net}" (at {lx:g} {ly:g} {la}) {FONT} '
                                  f'(uuid {uid(*key, "l", num)}))')

    def text(self, s, x, y):
        s = '\\n'.join(textwrap.wrap(s.replace('"', "'"), 120))
        self.items.append(f'  (text "{s}" (exclude_from_sim no) (at {x:g} {y:g} 0) '
                          f'(effects (font (size 1.524 1.524)) (justify left top)) (uuid {uid(self.name, "t", s[:40])}))')

    def render(self, symbols, extra='', root_uuid=None):
        libs = []
        for name in sorted(self.used):
            t = symbols[name].replace(f'(symbol "{name}"', f'(symbol "{LIB}:{name}"', 1)
            libs.append('    ' + t.replace('\n', '\n  '))
        su = root_uuid or uid(self.name, 'sheet')
        body = [f'(kicad_sch (version 20250114) (generator "gen_schematic.py") (generator_version "10.0")',
                f'  (uuid {su})', f'  (paper "{self.paper}")',
                f'  (title_block (title "pulse_gate_8ch_1u") (date "2026-11-20") (rev "A") '
                f'(comment 1 "8 in / 8 out, per-channel isolated, 1U front plate"))', '  (lib_symbols', *libs, '  )',
                *self.items, extra]
        if root_uuid:
            body.append('  (sheet_instances (path "/" (page "1")))')
        body.append('  (embedded_fonts no)\n)')
        return '\n'.join(b for b in body if b) + '\n'


# ---------------------------------------------------------------- design

LCSC = {
    'ISOW7721FDFMR': ('Texas Instruments', 'C5361954'),
    # TI SN74LVC1G17DBVR (C7836) was down to 1 at JLC on 2026-12-02; same pinout
    # (1 n.c., 2 A, 3 GND, 4 Y, 5 VCC) and SOT-23-5 (Nexperia SOT753)
    "74LVC1G17GV,125": ('Nexperia', 'C6076'),
    'SN74LVC1G123DCTR': ('Texas Instruments', 'C123302'),
    'KT-0603YG': ('Hubei KENTO Elec', 'C2289'),
    'KT-0603Y': ('Hubei KENTO Elec', 'C2287'),
    '0603WAF1501T5E': ('UNI-ROYAL', 'C22843'),
    'CL10B474KA8NNNC': ('Samsung', 'C1623'),
    '0603WAF3900T5E': ('UNI-ROYAL', 'C23151'),
    # TI SN74LVC1G08DBVR (C7666) ran down to 22 at JLC on 2026-11-20; same pinout
    '74LVC1G08W5-7': ('Diodes Incorporated', 'C176929'),
    'TLV75533PDBVR': ('Texas Instruments', 'C404027'),
    'TPD1E10B06DPYR': ('Texas Instruments', 'C48260'),
    '73131-5005': ('Molex', ''),   # on the Amphenol 031-5539 footprint (same pin pattern)
    '2.54-1x6P': ('Generic (LCSC C37208)', 'C37208'),   # straight 1x6 2.54 mm pin header
    'AO3401A': ('Alpha & Omega Semicon', 'C15127'),
    'SMBJ5.0A': ('Brightking', 'C78423'),
    'SMD1812P300TF': ('RUILON', 'C21004'),
    'WJ2EDGV-5.08-02P-14-00A': ('Ningbo Kangnex', 'C8461'),
    'CL31A476MPHNNNE': ('Samsung', 'C96123'),
    'CL10A105KB8NNNC': ('Samsung', 'C15849'),
    'CC0603KRX7R9BB104': ('YAGEO', 'C14663'),
    '0603B103K500NT': ('FH (Fenghua)', 'C57112'),
    '0603WAF1003T5E': ('UNI-ROYAL', 'C25803'),
    '0603WAF1002T5E': ('UNI-ROYAL', 'C25804'),
    '0603WAF2200T5E': ('UNI-ROYAL', 'C22962'),
    '0603WAF330JT5E': ('UNI-ROYAL', 'C23140'),
    '0603WAF0000T5E': ('UNI-ROYAL', 'C21189'),
    '0603WAF1001T5E': ('UNI-ROYAL', 'C21190'),
}

FP = {
    'R': 'PulseGate8:R_0603_1608Metric', 'C': 'PulseGate8:C_0603_1608Metric',
    'C1206': 'PulseGate8:C_1206_3216Metric', 'SOT23_5': 'PulseGate8:SOT23_5_DBV',
    'ISO': 'PulseGate8:SOIC20W_DFM_ISOW7721', 'BNC': 'PulseGate8:BNC_Amphenol_031-5539_Vertical',
    'ESD': 'PulseGate8:Texas_DPY0002A_0.6x1mm_P0.65mm', 'SMB': 'PulseGate8:D_SMB', 'PTC': 'PulseGate8:Fuse_1812_4532Metric',
    'SOT23': 'PulseGate8:SOT-23', 'TB2': 'PulseGate8:TerminalBlock_Kangnex_2EDGV_1x02_P5.08mm_Vertical',
    'CMOD': 'PulseGate8:Cmod_A7_DIP48', 'DCT': 'PulseGate8:SSOP8_DCT_TI',
    'LED': 'PulseGate8:LED_0603_1608Metric', 'HDR6': 'Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical',
}


def f(mpn):
    man, lcsc = LCSC[mpn]
    return {'Manufacturer': man, 'MPN': mpn, 'LCSC': lcsc}


def channel_sheet(S, sheet_paths):
    """sheet_paths: list of (instance path, channel index)."""
    sh = Sheet('channel', 'A3')
    H = ('EN', 'PULSE', '+5V_EXT', '+3V3', 'GND')

    def inst(prefix):
        return [(p, f'{prefix}{n}') for p, n in sheet_paths]

    def put(lib, prefix, value, x, y, nets, fp, mpn=None, dnp=False):
        sh.place(lib, S[lib], prefix + '0', value, x, y, nets, fp, f(mpn) if mpn else None,
                 dnp=dnp, instances=inst(prefix), hier=H)

    # --- isolated input front end (left)
    put('BNC', 'JIN', '73131-5005 IN', 30.48, 60.96, {'1': 'IN_RAW', '2': 'ISO_GND', '3': 'BNC_BODY'}, FP['BNC'], '73131-5005')
    put('ESD_BIDIR', 'DIN', 'TPD1E10B06', 50.8, 76.2, {'1': 'IN_RAW', '2': 'ISO_GND'}, FP['ESD'], 'TPD1E10B06DPYR')
    put('R', 'RIN', '220R', 63.5, 60.96, {'1': 'IN_RAW', '2': 'BUF_A'}, FP['R'], '0603WAF2200T5E')
    put('R', 'RPD', '100k', 63.5, 76.2, {'1': 'BUF_A', '2': 'ISO_GND'}, FP['R'], '0603WAF1003T5E')
    put('SN74LVC1G17', 'UB', '74LVC1G17', 88.9, 60.96,
        {'1': None, '2': 'BUF_A', '3': 'ISO_GND', '4': 'PULSE_ISO', '5': 'ISO_VCC'}, FP['SOT23_5'], '74LVC1G17GV,125')
    put('C', 'CB', '100n', 88.9, 81.28, {'1': 'ISO_VCC', '2': 'ISO_GND'}, FP['C'], 'CC0603KRX7R9BB104')
    # --- gate and isolated output (right)
    put('SN74LVC1G08', 'UG', '74LVC1G08', 132.08, 60.96,
        {'1': 'PULSE_ISO', '2': 'EN_ISO', '3': 'ISO_GND', '4': 'GATE_ISO', '5': 'ISO_VCC'}, FP['SOT23_5'], '74LVC1G08W5-7')
    put('C', 'CG', '100n', 132.08, 81.28, {'1': 'ISO_VCC', '2': 'ISO_GND'}, FP['C'], 'CC0603KRX7R9BB104')
    put('R', 'REN', '10k', 114.3, 76.2, {'1': 'EN_ISO', '2': 'ISO_GND'}, FP['R'], '0603WAF1002T5E')
    put('R', 'ROUT', '33R', 157.48, 60.96, {'1': 'GATE_ISO', '2': 'OUT_RAW'}, FP['R'], '0603WAF330JT5E')
    put('R', 'RPO', '100k', 157.48, 76.2, {'1': 'OUT_RAW', '2': 'ISO_GND'}, FP['R'], '0603WAF1003T5E')
    put('ESD_BIDIR', 'DOUT', 'TPD1E10B06', 177.8, 76.2, {'1': 'OUT_RAW', '2': 'ISO_GND'}, FP['ESD'], 'TPD1E10B06DPYR')
    put('BNC', 'JOUT', '73131-5005 OUT', 198.12, 60.96, {'1': 'OUT_RAW', '2': 'ISO_GND', '3': 'BNC_BODY'}, FP['BNC'], '73131-5005')
    # --- isolator (bottom)
    put('ISOW7721', 'UI', 'ISOW7721FDFMR', 114.3, 139.7, {
        '1': '+3V3', '2': 'EN', '3': 'PULSE', '4': '+3V3', '5': '+3V3', '6': 'GND', '7': 'GND',
        '8': None, '9': '+5V_EXT', '10': 'GND',
        '11': 'ISO_GND', '12': 'ISO_VCC', '13': 'VSEL', '15': 'ISO_GND', '17': 'ISO_VCC',
        '18': 'PULSE_ISO', '19': 'EN_ISO', '20': 'ISO_VCC'}, FP['ISO'], 'ISOW7721FDFMR')
    put('R', 'RENF', '10k', 63.5, 116.84, {'1': 'EN', '2': 'GND'}, FP['R'], '0603WAF1002T5E')
    put('R', 'RVL', '0R', 160.02, 116.84, {'1': 'VSEL', '2': 'ISO_GND'}, FP['R'], '0603WAF0000T5E')
    put('R', 'RVH', '0R DNP', 160.02, 129.54, {'1': 'VSEL', '2': 'ISO_VCC'}, FP['R'], '0603WAF0000T5E', dnp=True)
    # side 1 decoupling (GND domain)
    put('C', 'CVDA', '47u', 50.8, 154.94, {'1': '+5V_EXT', '2': 'GND'}, FP['C1206'], 'CL31A476MPHNNNE')
    put('C', 'CVDB', '1u', 60.96, 154.94, {'1': '+5V_EXT', '2': 'GND'}, FP['C'], 'CL10A105KB8NNNC')
    put('C', 'CVDC', '10n', 71.12, 154.94, {'1': '+5V_EXT', '2': 'GND'}, FP['C'], '0603B103K500NT')
    put('C', 'CVIO', '100n', 81.28, 154.94, {'1': '+3V3', '2': 'GND'}, FP['C'], 'CC0603KRX7R9BB104')
    # side 2 decoupling (ISO domain)
    put('C', 'CISA', '47u', 147.32, 154.94, {'1': 'ISO_VCC', '2': 'ISO_GND'}, FP['C1206'], 'CL31A476MPHNNNE')
    put('C', 'CISB', '1u', 157.48, 154.94, {'1': 'ISO_VCC', '2': 'ISO_GND'}, FP['C'], 'CL10A105KB8NNNC')
    put('C', 'CISC', '10n', 167.64, 154.94, {'1': 'ISO_VCC', '2': 'ISO_GND'}, FP['C'], '0603B103K500NT')
    put('C', 'CVIN', '100n', 177.8, 154.94, {'1': 'ISO_VCC', '2': 'ISO_GND'}, FP['C'], 'CC0603KRX7R9BB104')
    # --- front-panel indicators, FPGA side (F_ nets), never on the isolated island
    # GATE: EN buffered by a Schmitt buffer so the LED never loads the FPGA's EN line
    put('SN74LVC1G17', 'UL', '74LVC1G17', 223.52, 116.84,
        {'1': None, '2': 'EN', '3': 'GND', '4': 'F_LEDG_DRV', '5': '+3V3'}, FP['SOT23_5'], '74LVC1G17GV,125')
    put('C', 'CUL', '100n', 236.22, 132.08, {'1': '+3V3', '2': 'GND'}, FP['C'], 'CC0603KRX7R9BB104')
    put('R', 'RLG', '390R', 246.38, 116.84, {'1': 'F_LEDG_DRV', '2': 'F_LEDG_A'}, FP['R'], '0603WAF3900T5E')
    put('LED', 'DLG', 'GATE yellow-green', 266.7, 116.84, {'2': 'F_LEDG_A', '1': 'GND'}, FP['LED'],
        'KT-0603YG')
    # ACT: rising PULSE edge retriggers a ~50 ms one-shot (tw ~ K*RT*CT, K ~ 1.0-1.1 at 3.3 V)
    put('SN74LVC1G123', 'UM', 'SN74LVC1G123', 223.52, 154.94,
        {'1': 'GND', '2': 'PULSE', '3': '+3V3', '4': 'GND', '5': 'F_LEDA_DRV', '6': 'F_OS_C',
         '7': 'F_OS_RC', '8': '+3V3'}, FP['DCT'], 'SN74LVC1G123DCTR')
    put('C', 'CUM', '100n', 223.52, 172.72, {'1': '+3V3', '2': 'GND'}, FP['C'], 'CC0603KRX7R9BB104')
    put('R', 'RT', '100k', 246.38, 139.7, {'1': '+3V3', '2': 'F_OS_RC'}, FP['R'], '0603WAF1003T5E')
    put('C', 'CT', '470n', 256.54, 154.94, {'1': 'F_OS_RC', '2': 'F_OS_C'}, FP['C'], 'CL10B474KA8NNNC')
    put('R', 'RLA', '1k5', 246.38, 172.72, {'1': 'F_LEDA_DRV', '2': 'F_LEDA_A'}, FP['R'], '0603WAF1501T5E')
    put('LED', 'DLA', 'ACT amber', 266.7, 172.72, {'2': 'F_LEDA_A', '1': 'GND'}, FP['LED'],
        'KT-0603Y')
    sh.place('PWR_FLAG', S['PWR_FLAG'], '#FLG0', 'PWR_FLAG', 198.12, 154.94, {'1': 'ISO_GND'},
             instances=inst('#FLG1'), hier=H)

    sh.text('One galvanically isolated channel. ISO_* nets are local to each CHn instance, so '
            'every channel is its own floating island; only EN and PULSE cross the ISOW7721F barrier. '
            'ISOW7721F (F suffix): outputs default LOW when the opposite side is unpowered, so the gate '
            'blocks if the FPGA side is off. EN tied to VIO: the isolated converter runs only while the '
            'USB-powered 3V3 rail is up. RVL fitted = VISOOUT 3.3 V (default); swap to RVH for 5 V logic. '
            'Input: 220R + TPD1E10B06 clamp, 100k pulldown, LVC1G17 is 5 V tolerant. Output: 33R back-'
            'termination for high-Z loads (NOT 50 ohm), 100k keeps the jack low when unpowered. '
            'BNC 031-5539: pad 2 (outer contact) = ISO_GND; pads 3 (steel body posts) = BNC_BODY, deliberately tied to nothing.',
            25.4, 20.32)
    return sh


def root_sheet(S, root_uuid, ch_uuids):
    sh = Sheet('root', 'A3')
    # Cmod A7: PULSE0..7 on DIP 1..8, EN0..7 on DIP 48..41 (same end of the module)
    cm = {str(i + 1): f'PULSE{i}' for i in range(NCH)}
    cm.update({str(48 - i): f'EN{i}' for i in range(NCH)})
    cm.update({'9': 'AUX0', '10': 'AUX1', '11': 'AUX2', '12': 'AUX3', '24': 'VU_5V', '25': 'GND'})
    for p in ['13', '14', '17', '19'] + [str(i) for i in range(33, 41)]:
        cm[p] = None
    sh.place('CMOD_A7', S['CMOD_A7'], 'CM1', 'Cmod A7-35T', 63.5, 88.9, cm, FP['CMOD'],
             {'Manufacturer': 'Digilent', 'MPN': '410-328-35', 'LCSC': ''})
    # 3V3 for isolator side-1 logic, from USB VU only
    sh.place('TLV75533', S['TLV75533'], 'U33', 'TLV75533', 63.5, 152.4,
             {'1': 'VU_5V', '2': 'GND', '3': 'VU_5V', '5': '+3V3'}, FP['SOT23_5'], f('TLV75533PDBVR'))
    sh.place('C', S['C'], 'C1', '1u', 45.72, 165.1, {'1': 'VU_5V', '2': 'GND'}, FP['C'], f('CL10A105KB8NNNC'))
    sh.place('C', S['C'], 'C2', '1u', 81.28, 165.1, {'1': '+3V3', '2': 'GND'}, FP['C'], f('CL10A105KB8NNNC'))
    sh.place('HDR_1x06', S['HDR_1x06'], 'J2', 'AUX', 106.68, 152.4,
             {'1': '+3V3', '2': 'AUX0', '3': 'AUX1', '4': 'AUX2', '5': 'AUX3', '6': 'GND'}, FP['HDR6'],
             f('2.54-1x6P'))
    # external 5 V input (pluggable screw terminal) -> PTC -> reverse-polarity PMOS -> TVS -> +5V_EXT (isolator VDD only)
    sh.place('TERM_2P', S['TERM_2P'], 'J1', '5V IN', 25.4, 203.2, {'1': 'VIN_RAW', '2': 'GND'},
             FP['TB2'], dict(f('WJ2EDGV-5.08-02P-14-00A'),
                             Mating='Phoenix Contact MSTB 2,5/2-ST-5,08 (1757019) screw plug, Mouser/DigiKey'))
    sh.place('POLYFUSE', S['POLYFUSE'], 'F1', '3A hold', 50.8, 200.66, {'1': 'VIN_RAW', '2': 'VIN_F'},
             FP['PTC'], f('SMD1812P300TF'))
    sh.place('PMOS_GSD', S['PMOS_GSD'], 'Q1', 'AO3401A', 76.2, 200.66,
             {'3': 'VIN_F', '2': '+5V_EXT', '1': 'Q1_G'}, FP['SOT23'], f('AO3401A'))
    sh.place('R', S['R'], 'RG1', '1k', 76.2, 218.44, {'1': 'Q1_G', '2': 'GND'}, FP['R'], f('0603WAF1001T5E'))
    sh.place('TVS_UNI', S['TVS_UNI'], 'D1', 'SMBJ5.0A', 101.6, 210.82, {'1': '+5V_EXT', '2': 'GND'},
             FP['SMB'], f('SMBJ5.0A'))
    sh.place('C', S['C'], 'CBULK1', '47u', 116.84, 210.82, {'1': '+5V_EXT', '2': 'GND'}, FP['C1206'],
             f('CL31A476MPHNNNE'))
    sh.place('PWR_FLAG', S['PWR_FLAG'], '#FLG01', 'PWR_FLAG', 132.08, 205.74, {'1': '+5V_EXT'})
    sh.place('PWR_FLAG', S['PWR_FLAG'], '#FLG02', 'PWR_FLAG', 132.08, 223.52, {'1': 'GND'})

    # channel sheet instances
    extra = []
    for n in range(NCH):
        x, y = 228.6 + (n % 2) * 76.2, 30.48 + (n // 2) * 40.64
        su = ch_uuids[n]
        pins = [('EN', 'input', 0, f'EN{n}'), ('+5V_EXT', 'passive', 1, '+5V_EXT'),
                ('+3V3', 'passive', 2, '+3V3'), ('GND', 'passive', 3, 'GND'),
                ('PULSE', 'output', 0, f'PULSE{n}')]
        extra.append(f'  (sheet (at {x:g} {y:g}) (size 38.1 15.24)\n'
                     f'    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n'
                     f'    (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000))\n'
                     f'    (uuid {su})\n'
                     f'    (property "Sheetname" "CH{n}" (at {x:g} {y-0.71:g} 0) (effects (font (size 1.27 1.27)) (justify left bottom)))\n'
                     f'    (property "Sheetfile" "channel.kicad_sch" (at {x:g} {y+15.95:g} 0) (effects (font (size 1.27 1.27)) (justify left top)))')
        for nm, shape, k, net in pins:
            right = nm == 'PULSE'
            px = x + 38.1 if right else x
            py = y + 2.54 + k * 2.54 * (1 if not right else 0) + (0 if not right else 0)
            if right:
                py = y + 2.54
            extra.append(f'    (pin "{nm}" {shape} (at {px:g} {py:g} {0 if right else 180}) '
                         f'(uuid {uid("sheetpin", n, nm)}) (effects (font (size 1.27 1.27)) (justify {"right" if right else "left"})))')
            lx = px + (5.08 if right else -5.08)
            sh.items.append(f'  (wire (pts (xy {px:g} {py:g}) (xy {lx:g} {py:g})) (stroke (width 0) (type default)) '
                            f'(uuid {uid("sheetwire", n, nm)}))')
            sh.items.append(f'  (label "{net}" (at {lx:g} {py:g} {0 if right else 180}) {FONT} '
                            f'(uuid {uid("sheetlabel", n, nm)}))')
        extra.append(f'    (instances (project "{PROJECT}" (path "/{root_uuid}" (page "{n + 2}"))))\n  )')

    sh.text('pulse_gate_8ch_1u rev A. 8 in / 8 out, vertical board behind a bare 1U plate. '
            'Power: Cmod A7 runs from USB only. +5V_EXT (J1) feeds ONLY the ISOW7721F converters (VDD); '
            'it must never touch Cmod VU (Digilent: no external supply on VU with a USB host attached). '
            'U33 makes +3V3 from VU for isolator side-1 logic, so the isolators talk to the FPGA only while '
            'it is powered. Pin map keeps the 16ch board assignments: PULSE0-7 = DIP 1-8, EN0-7 = DIP 48-41. '
            'J2 exposes spare DIP 9-12 for LEDs or a trigger. External supply ground = FPGA/USB ground.',
            25.4, 20.32)
    return sh, '\n'.join(extra)


def main():
    S = reused_symbols()
    S.update(new_symbols())
    root_uuid = uid('root', 'sheet')
    ch_uuids = [uid('chsheet', n) for n in range(NCH)]
    paths = [(f'/{root_uuid}/{ch_uuids[n]}', n) for n in range(NCH)]
    ch = channel_sheet(S, paths)
    root, extra = root_sheet(S, root_uuid, ch_uuids)
    os.makedirs(HW, exist_ok=True)
    open(os.path.join(HW, 'channel.kicad_sch'), 'w', encoding='utf8', newline='\n').write(
        ch.render(S, root_uuid=None))
    open(os.path.join(HW, f'{PROJECT}.kicad_sch'), 'w', encoding='utf8', newline='\n').write(
        root.render(S, extra, root_uuid=root_uuid))
    lib = '(kicad_symbol_lib (version 20241209) (generator "gen_schematic.py") (generator_version "10.0")\n'
    lib += '\n'.join('  ' + S[k] for k in sorted(S)) + '\n)\n'
    open(os.path.join(HW, f'{LIB}.kicad_sym'), 'w', encoding='utf8', newline='\n').write(lib)
    open(os.path.join(HW, 'sym-lib-table'), 'w', encoding='utf8', newline='\n').write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "PulseGate8")(type "KiCad")'
        '(uri "${KIPRJMOD}/PulseGate8.kicad_sym")(options "")(descr "pulse_gate_8ch_1u symbols"))\n)\n')
    src = os.path.join(PROJ, 'scripts', 'from_16ch', 'pulse_gate_16ch_a2b.kicad_pro')
    pro = json.load(open(src, encoding='utf8'))
    pro['meta']['filename'] = f'{PROJECT}.kicad_pro'
    pro['sheets'] = [[root_uuid, 'Root']] + [[u, f'CH{n}'] for n, u in enumerate(ch_uuids)]
    pro.pop('boards', None)
    json.dump(pro, open(os.path.join(HW, f'{PROJECT}.kicad_pro'), 'w', encoding='utf8', newline='\n'), indent=2)
    print('wrote', HW)


if __name__ == '__main__':
    main()
