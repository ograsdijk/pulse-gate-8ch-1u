#!/usr/bin/env python3
"""Generate the project-local footprints that KiCad does not ship as-is.

    python scripts/gen_footprints.py

Writes into hardware/PulseGate8.pretty/:
  BNC_Amphenol_031-5539_Vertical   stock KiCad footprint, the two mounting posts numbered "3"
                                   (BNC body) so they get an intentional net, not a netless pad
  Texas_DPY0002A_0.6x1mm_P0.65mm   stock copy (pads match TI DPY0002A: 0.3 x 0.5 at 0.7 pitch)
  SOIC20W_DFM_ISOW7721             from TI DFM0020A land pattern (ISOW7721 datasheet p46),
                                   with a no-copper rule area across the isolation barrier
  TerminalBlock_Kangnex_2EDGV_...  from the Kangnex WJ2EDGV drawing (LCSC C8461)

Cmod_A7_DIP48 and SOT23_5_DBV are copied unchanged from scripts/from_16ch/ (taken from the
pulse_gate_16ch_a2b project).
"""
import os, re, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'hardware', 'PulseGate8.pretty')
KICAD_FP = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'KiCad', '10.0',
                        'share', 'kicad', 'footprints')


def uid(*k):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'pulse_gate_8ch_1u/fp/' + '/'.join(map(str, k))))


def stock(lib, name):
    return open(os.path.join(KICAD_FP, lib + '.pretty', name + '.kicad_mod'), encoding='utf8').read()


def write(name, text):
    with open(os.path.join(OUT, name + '.kicad_mod'), 'w', encoding='utf8', newline='\n') as f:
        f.write(text)


def strip_silk(s, new_name=None, old_name=None):
    """Drop the silkscreen graphics of a stock footprint: these parts sit too densely on the
    back for legible outlines, and generating the copy keeps library and board identical."""
    out, block, depth = [], [], 0
    for ln in s.split('\n'):
        if depth == 0 and ln.lstrip().startswith('(') and ln.split()[0].lstrip('\t (') in ('fp_line', 'fp_rect', 'fp_poly', 'fp_arc', 'fp_circle'):
            block = [ln]
            depth = ln.count('(') - ln.count(')')
            if depth == 0:
                out += [] if '"F.SilkS"' in ln else block
            continue
        if depth > 0:
            block.append(ln)
            depth += ln.count('(') - ln.count(')')
            if depth == 0 and not any('"F.SilkS"' in b for b in block):
                out += block
            continue
        out.append(ln)
    s = '\n'.join(out)
    if new_name:
        s = s.replace(f'(footprint "{old_name}"', f'(footprint "{new_name}"', 1)
    return s


def bnc():
    s = stock('Connector_Coaxial', 'BNC_Amphenol_031-5539_Vertical')
    s = re.sub(r'\(descr "[^"]*"\)',
               '(descr "Amphenol RF 031-5539 50 ohm isolated straight PCB BNC jack, rear bulkhead. '
               'Checked against Amphenol customer drawing 31-5539 rev H (pad pattern, 14.5 x 15.6 body, '
               'center 7.42 above body base). Pad 1 = center contact, pad 2 = outer contact (signal return), '
               'pads 3 = steel grounding posts (body). Panel face is 13.8 mm from the PCB.")', s, count=1)
    n = s.count('(pad "" thru_hole circle')
    assert n == 2, n
    s = s.replace('(pad "" thru_hole circle', '(pad "3" thru_hole circle')
    # the body posts may sit at panel potential: keep other copper 0.5 mm away
    s = s.replace('(pad "3" thru_hole circle', '(pad "3" thru_hole circle\n\t\t(clearance 0.5)')
    return s


def text_prop(kind, value, x, y, layer, hide=False):
    return (f'\t(property "{kind}" "{value}"\n\t\t(at {x:g} {y:g} 0)\n\t\t(layer "{layer}")\n'
            f'{"		(hide yes)" + chr(10) if hide else ""}'
            f'\t\t(uuid "{uid(kind, value, x, y)}")\n'
            f'\t\t(effects (font (size 1 1) (thickness 0.15)))\n\t)\n')


def line(x1, y1, x2, y2, layer, w=0.12):
    return (f'\t(fp_line (start {x1:g} {y1:g}) (end {x2:g} {y2:g}) (stroke (width {w}) (type solid)) '
            f'(layer "{layer}") (uuid "{uid("l", x1, y1, x2, y2, layer)}"))\n')


def rect(x1, y1, x2, y2, layer, w=0.05):
    return (f'\t(fp_rect (start {x1:g} {y1:g}) (end {x2:g} {y2:g}) (stroke (width {w}) (type solid)) '
            f'(fill no) (layer "{layer}") (uuid "{uid("r", x1, y1, x2, y2, layer)}"))\n')


# Polarity marks: the parts sit too densely on the back for full outlines (strip_silk), but
# every polarised part keeps one mark so the assembler and the person checking the board can
# confirm orientation: a bar beside the cathode pad of diodes/LEDs, a dot beside IC pin 1.
# Not needed where the pad pattern alone fixes orientation (SOT-23, SOT-23-5) or the part is
# unpolarised (TPD1E10B06, R, C, fuse).
# 0.15 mm wide (JLC's minimum silk line) and >= 0.15 mm clear of the pads.
MARK_W = 0.15


def dot(x, y, layer='F.SilkS', r=0.1):
    return (f'\t(fp_circle (center {x:g} {y:g}) (end {x + r:g} {y:g}) (stroke (width {MARK_W}) (type solid)) '
            f'(fill yes) (layer "{layer}") (uuid "{uid("c", x, y, layer)}"))\n')


def add_graphics(s, extra):
    """Insert footprint graphics before the closing parenthesis."""
    s = s.rstrip()
    assert s.endswith(')')
    return s[:-1].rstrip() + '\n' + extra + ')\n'


def header(name, descr, tags, attr):
    return (f'(footprint "{name}"\n\t(version 20260206)\n\t(generator "gen_footprints.py")\n'
            f'\t(generator_version "10.0")\n\t(layer "F.Cu")\n\t(descr "{descr}")\n\t(tags "{tags}")\n')


def isow7721():
    name = 'SOIC20W_DFM_ISOW7721'
    px, pw, ph, pitch = 4.875, 1.65, 0.6, 1.27  # TI DFM0020A: 20X (1.65) x (0.6), rows (9.75) apart
    s = header(name, 'TI DFM0020A 20-pin SOIC, 7.5 x 12.83 mm body, 3.55 mm max height, per ISOW7721 '
               'datasheet SLLSFP4A p45-46. 8.1 mm pad-to-pad clearance/creepage across the barrier; '
               'the rule area keeps all copper out of that gap on every layer.',
               'SOIC isolator ISOW7721 DFM0020A', 'smd')
    s += text_prop('Reference', 'REF**', 0, -7.6, 'F.SilkS')
    s += text_prop('Value', name, 0, 7.6, 'F.Fab')
    s += text_prop('Datasheet', 'https://www.ti.com/lit/gpn/isow7721', 0, 0, 'F.Fab', hide=True)
    s += '\t(attr smd)\n'
    bx, by = 3.75, 6.415  # 7.5 x 12.83 body
    s += rect(-bx, -by, bx, by, 'F.Fab', 0.1)
    s += line(-bx + 1, -by, -bx, -by + 1, 'F.Fab', 0.1)
    s += line(-bx, -by - 0.11, bx, -by - 0.11, 'F.SilkS')
    s += line(-bx, by + 0.11, bx, by + 0.11, 'F.SilkS')
    s += line(-px - pw / 2, -by - 0.11, -bx, -by - 0.11, 'F.SilkS')  # pin-1 lead-in
    cy = 6.415 + 0.25
    cx = px + pw / 2 + 0.25
    s += rect(-cx, -cy, cx, cy, 'F.CrtYd')
    for k in range(10):
        y = round((k - 4.5) * pitch, 3)
        for num, x in ((k + 1, -px), (20 - k, px)):
            s += (f'\t(pad "{num}" smd roundrect\n\t\t(at {x:g} {y:g})\n\t\t(size {pw} {ph})\n'
                  f'\t\t(layers "F.Cu" "F.Mask" "F.Paste")\n\t\t(roundrect_rratio 0.25)\n'
                  f'\t\t(uuid "{uid(name, "pad", num)}")\n\t)\n')
    gap = px - pw / 2  # 4.05 = half of TI's 8.1 mm clearance
    s += (f'\t(zone\n\t\t(layers "*.Cu")\n\t\t(uuid "{uid(name, "barrier")}")\n\t\t(name "ISOLATION_BARRIER")\n'
          f'\t\t(hatch edge 0.5)\n\t\t(connect_pads (clearance 0))\n\t\t(min_thickness 0.25)\n'
          f'\t\t(keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) '
          f'(copperpour not_allowed) (footprints allowed))\n'
          f'\t\t(placement (enabled no) (sheetname ""))\n'
          f'\t\t(fill (thermal_gap 0.5) (thermal_bridge_width 0.5) (island_removal_mode 0))\n'
          f'\t\t(polygon (pts (xy {-gap + 0.05:g} {-cy:g}) (xy {gap - 0.05:g} {-cy:g}) '
          f'(xy {gap - 0.05:g} {cy:g}) (xy {-gap + 0.05:g} {cy:g})))\n\t)\n')
    s += '\t(embedded_fonts no)\n)\n'
    return s


def terminal_2p():
    """Kangnex WJ2EDGV-5.08-02P-14-00A vertical pluggable header (LCSC C8461), an MSTBVA-style
    header; the screw plug is Phoenix MSTB 2,5/2-ST-5,08 (1757019) from Mouser/DigiKey.
    From the Kangnex customer drawing: 5.08 mm pitch, 1.60 mm holes 3.70 mm from the back wall, body N x 5.08 = 10.16 long x 8.30 deep,
    12.20 tall. Origin = pin 1; +Y is the open (plug-entry) side of the housing."""
    name = 'TerminalBlock_Kangnex_2EDGV_1x02_P5.08mm_Vertical'
    s = header(name, 'Kangnex WJ2EDGV-5.08-02P-14-00A 2-pin 5.08 mm vertical pluggable terminal header, '
               'LCSC C8461; plug Phoenix MSTB 2,5/2-ST-5,08 (1757019). Holes 1.6 mm, 3.70 mm from the back wall.',
               'terminal block pluggable 2EDGV 5.08', 'through_hole')
    s += text_prop('Reference', 'REF**', 2.54, -5.0, 'F.SilkS')
    s += text_prop('Value', name, 2.54, 6.0, 'F.Fab')
    s += '\t(attr through_hole)\n'
    x0, x1, y0, y1 = -2.54, 7.62, -3.70, 4.60
    s += rect(x0, y0, x1, y1, 'F.Fab', 0.1)
    s += rect(x0 - 0.11, y0 - 0.11, x1 + 0.11, y1 + 0.11, 'F.SilkS', 0.12)
    s += line(-1.5, y1 + 0.6, 1.5, y1 + 0.6, 'F.SilkS')  # pin-1 side mark on the open face
    s += rect(x0 - 0.5, y0 - 0.5, x1 + 0.5, y1 + 0.5, 'F.CrtYd')
    for num, x in (('1', 0.0), ('2', 5.08)):
        shape = 'roundrect' if num == '1' else 'circle'
        rr = '\t\t(roundrect_rratio 0.25)\n' if num == '1' else ''
        s += (f'\t(pad "{num}" thru_hole {shape}\n\t\t(at {x:g} 0)\n\t\t(size 3 3)\n\t\t(drill 1.6)\n'
              f'\t\t(layers "*.Cu" "*.Mask")\n\t\t(remove_unused_layers no)\n{rr}'
              f'\t\t(uuid "{uid(name, "pad", num)}")\n\t)\n')
    s += '\t(embedded_fonts no)\n)\n'
    return s


def ssop8_dct():
    """TI DCT0008A (SN74LVC1G123DCTR): example board layout 8X 1.1 x 0.4 mm pads, 0.65 mm
    pitch. TI's (3.8) is pad centre to pad centre, so the centres are at +-1.9 mm (pads
    1.35..2.45 mm), around the lead feet at +-1.65..2.05 mm (span 3.95-4.25 mm). JLC's
    EasyEDA model has the lead centres at +-1.80 mm."""
    name = 'SSOP8_DCT_TI'
    s = header(name, 'TI DCT0008A 8-pin SSOP, 2.95 x 2.8 mm body, 0.65 mm pitch, per SN74LVC1G123 '
               'datasheet SCES586E example board layout', 'SSOP DCT TI', 'smd')
    s += text_prop('Reference', 'REF**', 0, -2.4, 'F.SilkS')
    s += text_prop('Value', name, 0, 2.4, 'F.Fab')
    s += '\t(attr smd)\n'
    s += rect(-1.4, -1.475, 1.4, 1.475, 'F.Fab', 0.1)
    s += rect(-2.7, -1.75, 2.7, 1.75, 'F.CrtYd')
    s += dot(-1.9, -1.55)          # pin 1 mark, above pad 1 (pad edge at y -1.175)
    for k in range(4):
        y = round(-0.975 + 0.65 * k, 3)
        for num, x in ((k + 1, -1.9), (8 - k, 1.9)):
            s += (f'\t(pad "{num}" smd roundrect\n\t\t(at {x:g} {y:g})\n\t\t(size 1.1 0.4)\n'
                  f'\t\t(layers "F.Cu" "F.Mask" "F.Paste")\n\t\t(roundrect_rratio 0.25)\n'
                  f'\t\t(uuid "{uid(name, "pad", num)}")\n\t)\n')
    s += '\t(embedded_fonts no)\n)\n'
    return s


def led_3mm_centered():
    """3 mm through-hole LED with its origin on the lens axis, so the front panel can place the
    hole straight from the footprint position. Pad 1 = cathode (square), 2.54 mm lead pitch."""
    name = 'LED_D3.0mm_Centered'
    s = header(name, '3 mm round THT LED, origin on the lens axis; pad 1 = K (flat side), pad 2 = A. '
               'Mounted on a spacer so the lens sits in the front-plate hole.', 'LED 3mm THT', 'through_hole')
    s += text_prop('Reference', 'REF**', 0, -2.8, 'F.SilkS')
    s += text_prop('Value', name, 0, 2.8, 'F.Fab')
    s += '\t(attr through_hole)\n'
    s += (f'\t(fp_circle (center 0 0) (end 1.5 0) (stroke (width 0.1) (type solid)) (fill no) '
          f'(layer "F.Fab") (uuid "{uid(name, "body")}"))\n')
    s += line(-1.95, -1.0, -1.95, 1.0, 'F.Fab', 0.1)   # flange flat on the cathode side
    s += rect(-2.4, -2.2, 2.4, 2.2, 'F.CrtYd')
    for num, x, shape in (('1', -1.27, 'rect'), ('2', 1.27, 'circle')):
        s += (f'\t(pad "{num}" thru_hole {shape}\n\t\t(at {x:g} 0)\n\t\t(size 1.8 1.8)\n\t\t(drill 0.9)\n'
              f'\t\t(layers "*.Cu" "*.Mask")\n\t\t(remove_unused_layers no)\n'
              f'\t\t(uuid "{uid(name, "pad", num)}")\n\t)\n')
    s += '\t(embedded_fonts no)\n)\n'
    return s


KM = '${KICAD10_3DMODEL_DIR}'


def with_models(s, models):
    """Replace any (model ...) blocks with the given (path, offset xyz, rotate xyz) list.
    Offsets are in mm in the footprint frame (model Y = footprint -Y), Z up from the
    footprint's own side."""
    out, depth, skip = [], 0, False
    for ln in s.split('\n'):
        st = ln.strip()
        if not skip and st.startswith('(model '):
            skip, depth = True, 0
        if skip:
            depth += ln.count('(') - ln.count(')')
            if depth <= 0:
                skip = False
            continue
        out.append(ln)
    s = '\n'.join(out).rstrip()
    assert s.endswith(')')
    blocks = ''.join(
        f'\t(model "{p}"\n\t\t(offset (xyz {o[0]:g} {o[1]:g} {o[2]:g}))\n\t\t(scale (xyz 1 1 1))\n'
        f'\t\t(rotate (xyz {r[0]:g} {r[1]:g} {r[2]:g}))\n\t)\n' for p, o, r in models)
    return s[:-1].rstrip() + '\n' + blocks + ')\n'


def main():
    os.makedirs(OUT, exist_ok=True)
    write('BNC_Amphenol_031-5539_Vertical', with_models(bnc(), [
        ('${KIPRJMOD}/3d/BNC_Amphenol_031-5539_envelope.step', (0, 0, 0), (0, 0, 0))]))
    # KiCad ships no DPY0002A model; an 0402 body (1.0 x 0.5 mm) stands in for 3D views
    write('Texas_DPY0002A_0.6x1mm_P0.65mm', with_models(
        strip_silk(stock('Package_SON', 'Texas_DPY0002A_0.6x1mm_P0.65mm')),
        [(f'{KM}/Resistor_SMD.3dshapes/R_0402_1005Metric.step', (0, 0, 0), (0, 0, 0))]))
    for lib, name in (('Resistor_SMD', 'R_0603_1608Metric'), ('Capacitor_SMD', 'C_0603_1608Metric'),
                      ('Capacitor_SMD', 'C_1206_3216Metric'), ('Diode_SMD', 'D_SMB'),
                      ('Fuse', 'Fuse_1812_4532Metric'), ('Package_TO_SOT_SMD', 'SOT-23')):
        s = strip_silk(stock(lib, name))
        if name == 'D_SMB':              # cathode bar: KiCad's stock bracket, pad-1 side only
            s = add_graphics(s, line(-3.66, -2.15, -3.66, 2.15, 'F.SilkS', MARK_W))
        if name.startswith('Fuse_'):     # KiCad ships no fuse STEP; same-size 1812 body for 3D views
            s = with_models(s, [(f'{KM}/Resistor_SMD.3dshapes/R_1812_4532Metric.step', (0, 0, 0), (0, 0, 0))])
        write(name, s)
    src = os.path.join(HERE, 'from_16ch', 'SOT23_5_DBV.kicad_mod')
    write('SOT23_5_DBV', with_models(strip_silk(open(src, encoding='utf8').read()), [
        (f'{KM}/Package_TO_SOT_SMD.3dshapes/SOT-23-5.step', (0, 0, 0), (0, 0, 0))]))
    write('SSOP8_DCT_TI', with_models(ssop8_dct(), [
        (f'{KM}/Package_SO.3dshapes/SSOP-8_2.95x2.8mm_P0.65mm.step', (0, 0, 0), (0, 0, 0))]))
    # front-panel indicators: 0603 top-emitting LEDs under Bivar PLP2-625 light pipes
    # pad 1 = cathode; bar = KiCad's stock bracket, pad-1 side only
    write('LED_0603_1608Metric', add_graphics(strip_silk(stock('LED_SMD', 'LED_0603_1608Metric')),
                                              line(-1.485, -0.735, -1.485, 0.735, 'F.SilkS', MARK_W)))
    write('SOIC20W_DFM_ISOW7721', with_models(isow7721(), [
        (f'{KM}/Package_SO.3dshapes/SOIC-20W_7.5x12.8mm_P1.27mm.step', (0, 0, 0), (0, 0, 0))]))
    # Representative model: Phoenix MSTBVA 2,5/2-G-5,08 (the header the Kangnex 2EDGV copies),
    # turned so its deeper side matches the Kangnex open side (+Y here)
    write('TerminalBlock_Kangnex_2EDGV_1x02_P5.08mm_Vertical', with_models(terminal_2p(), [
        (f'{KM}/Connector_Phoenix_MSTB.3dshapes/PhoenixContact_MSTBVA_2,5_2-G-5,08_1x02_P5.08mm_Vertical.step',
         (5.08, 0, 0), (0, 0, 180))]))
    cmod = os.path.join(HERE, 'from_16ch', 'Cmod_A7_DIP48.kicad_mod')
    write('Cmod_A7_DIP48', with_models(open(cmod, encoding='utf8').read(), [   # the two socket strips
        (f'{KM}/Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x24_P2.54mm_Vertical.step', (-7.62, 29.21, 0), (0, 0, 0)),
        (f'{KM}/Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x24_P2.54mm_Vertical.step', (7.62, 29.21, 0), (0, 0, 0))]))
    print('wrote', OUT)


if __name__ == '__main__':
    main()
