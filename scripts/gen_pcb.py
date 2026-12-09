"""Build hardware/pulse_gate_8ch_1u.kicad_pcb with pcbnew from the schematic netlist.

Run with KiCad's bundled interpreter (needs the netlist exported first):
    kicad-cli sch export netlist --format kicadxml -o docs/draft.net.xml hardware/pulse_gate_8ch_1u.kicad_sch
    "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" scripts/gen_pcb.py

Board: 385 x 40 mm, 4 layers, mounted vertically behind a 1U plate. F side faces
the plate and carries only the 16 BNCs; every other part is on B. KiCad's top
view is therefore the operator's front view.

Domains (y measured down from the top edge):
  islands   y < 20.95   one per channel, cell n spans x 38.1n + [2.475, 36.575]
  barrier   20.95-29.05 no copper (ISOW7721 pads are 8.1 mm apart across it)
  FPGA      y > 29.05   plus the whole end section x > 311.4 (8 mm from island 7)
Layer use:
  islands  F/B/In1 = ISO_GND, In2 = ISO_VCC
  FPGA     In1 = GND, B = GND pour + parts, F = +5V_EXT pour + PULSE bus,
           In2 = EN bus + +3V3 strip
"""
import json
import math
import os
import sys
import xml.etree.ElementTree as ET

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import router  # noqa: E402

PROJ = os.path.dirname(HERE)
HW = os.path.join(PROJ, 'hardware')
NETLIST = os.path.join(PROJ, 'docs', 'draft.net.xml')
OUT = os.path.join(HW, 'pulse_gate_8ch_1u.kicad_pcb')
EXTRA = os.path.join(HERE, 'assembly_extra.json')
FPBASE = os.path.join(os.environ['LOCALAPPDATA'], 'Programs', 'KiCad', '10.0', 'share', 'kicad', 'footprints')
MM = pcbnew.FromMM
LAYER = {'F.Cu': pcbnew.F_Cu, 'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu, 'B.Cu': pcbnew.B_Cu}
CU = list(LAYER)

W, H = 385.0, 40.0
NCH = 8
CELL, PITCH = 38.1, 19.05
BNC_Y = 9.0
UI_Y = 25.0
ISL_Y1 = 20.4            # island zones end here
BAR_Y0, BAR_Y1 = 20.95, 29.05
FP_Y0 = 29.6             # FPGA zones start here
END_X0 = 311.5           # end-section FPGA copper starts here (8.1 mm from island 7)
CM_X, CM_Y = 347.0, 21.0
LANE_Y0, LANE_P = 33.0, 0.3
LANE_VIA_Y = 31.55
V33_Y0 = 35.8
CLR, TRK, LANE_W = 0.15, 0.2, 0.15
BODY_CLR = 0.5           # BNC body posts/links may sit at panel potential
RCLR = 0.21             # router clearance: DRC CLR plus margin for 0.05 mm grid rounding
VIA_D, VIA_DRILL = 0.5, 0.25


# JLC/EasyEDA package model vs. the KiCad footprint, from the EasyEDA component data
# (easyeda.com/api/products/<LCSC>/components, read 2026-10-27, pads compared by scratch
# script). "rot" turns the EasyEDA model onto the KiCad footprint, CCW seen from the
# footprint's own side. Parts not listed match KiCad (2-pad parts with pad 1 / cathode
# at -X: 0603 R/C/LED, SMBJ, 1812 fuse, DPY0002A).
#   C5361954 ISOW7721 SOIC-20W: EasyEDA pin 1 bottom-left, pins along X; KiCad top-left, along Y.
#   C7836 / C7666 / C404027 SOT-23-5: EasyEDA pins 1-3 on +X; KiCad on -X.
#   C6076 Nexperia 74LVC1G17GV (UB/UL): same EasyEDA model as C7836; JLC's preview agreed (2026-12-02).
#   C15127 SOT-23: EasyEDA pins 1/2 on +X; KiCad on -X.
#   C123302 SN74LVC1G123 SSOP-8 (DCT): EasyEDA pins 1-4 on +X; KiCad on -X.
#   C176929 Diodes 74LVC1G08W5-7 SOT25: EasyEDA pins along X, pin 1 bottom-left (-BL); KiCad
#     DBV pins along Y, pins 1-3 on -X.
#   C8461 Kangnex 2EDGV: EasyEDA's plug-entry side is -Y and its origin is midway between
#     the pins; KiCad's open side is +Y with the origin on pin 1. The pins are identical.
#   C37208 1x6 header (J2): EasyEDA pins along X, pin 1 at -X, origin centred; KiCad pins
#     along +Y from pin 1 at the origin.
JLC = {'C5361954': {'rot': 270, 'origin': None},
       'C7836': {'rot': 180, 'origin': None}, 'C6076': {'rot': 180, 'origin': None}, 'C7666': {'rot': 180, 'origin': None},
       'C404027': {'rot': 180, 'origin': None}, 'C15127': {'rot': 180, 'origin': None},
       'C123302': {'rot': 180, 'origin': None},
       'C176929': {'rot': 270, 'origin': None},
       'C8461': {'rot': 180, 'origin': 'centroid'},
       'C37208': {'rot': 270, 'origin': 'centroid'}}


def cell_x(n):
    return CELL * n


def isl_rect(n):
    return (0.475 + CELL * n + 2.0, 0.5, 0.475 + CELL * (n + 1) - 2.0, ISL_Y1)


def vec(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


# ------------------------------------------------------------------ netlist
def read_netlist():
    root = ET.parse(NETLIST).getroot()
    comps = {}
    for c in root.find('components'):
        fields = {f.get('name'): (f.text or '') for f in c.find('fields')}
        sp = c.find('sheetpath')
        comps[c.get('ref')] = dict(
            value=c.find('value').text, fp=c.find('footprint').text, fields=fields,
            path=sp.get('tstamps') + c.find('tstamps').text,
            sheet=sp.get('names'), dnp=any(p.get('name') == 'dnp' for p in c.findall('property')))
    pinnet = {}
    for n in root.find('nets'):
        for nd in n.findall('node'):
            pinnet[(nd.get('ref'), nd.get('pin'))] = n.get('name')
    return comps, pinnet


# ------------------------------------------------------------------ placement
ISLAND = {  # prefix: (dx from cell origin, y, rotation)
    'JIN': (10.0, BNC_Y, 0), 'JOUT': (29.05, BNC_Y, 0),
    'DIN': (10.0, 11.6, 90), 'RIN': (13.4, 11.6, 0), 'RPD': (15.6, 14.1, 90),
    'UB': (17.9, 11.4, 0), 'CB': (17.9, 7.4, 0), 'UG': (21.9, 9.4, 0), 'CG': (21.9, 5.6, 0),
    'REN': (20.0, 13.6, 90), 'ROUT': (25.9, 9.4, 0), 'RPO': (27.4, 12.2, 90),
    'DOUT': (30.32, 10.55, 90),
    'CISA': (9.3, 17.3, 0), 'CISB': (13.1, 17.3, 0), 'CISC': (16.1, 17.3, 0),
    'CVIN': (19.1, 17.3, 0), 'RVH': (22.1, 17.3, 0), 'RVL': (25.1, 17.3, 0),
    'UI': (19.525, UI_Y, 90),
}
FPGA_SIDE = {  # prefix: (UI pin whose x to follow, dx from that pin, y, rotation)
    'RENF': ('2', -1.2, 37.0, 90),
    'CVIO': ('1', 0.0, 37.0, 90),
    'CVDA': ('9', 0.0, 37.0, 90), 'CVDB': ('9', 2.2, 37.0, 90), 'CVDC': ('9', -2.2, 37.0, 90),
}
FPGA_CELL = {  # prefix: (dx from cell origin, y, rotation, side): front-panel indicators
    'DLA': (10.0, 37.6, 0, 'F'), 'DLG': (29.05, 37.6, 0, 'F'),      # under IN / OUT jacks
    # drivers sit beside their LED, below the bus (y > 35.6) where plane vias are allowed
    # CUM sits 1.1 mm clear of UM's pin 5-8 pads (+-1.9 mm, TI DCT) for the RT -> pin 7 track
    'UM': (5.0, 37.4, 0, 'B'), 'CUM': (1.1, 37.4, 90, 'B'), 'RT': (5.0, 34.6, 0, 'B'),
    'CT': (7.5, 33.9, 90, 'B'), 'RLA': (10.0, 35.2, 0, 'B'),
    'UL': (33.6, 37.4, 0, 'B'), 'CUL': (36.6, 37.4, 90, 'B'), 'RLG': (31.0, 34.0, 90, 'B'),
}
END = {  # ref: (x, y, rotation)
    'U33': (322.0, 32.6, 0), 'C1': (318.2, 32.6, 90), 'C2': (325.8, 32.6, 90),
    'F1': (358.0, 5.0, 0), 'Q1': (350.5, 5.0, 0), 'RG1': (350.5, 8.6, 0),
    'D1': (343.0, 5.0, 0), 'CBULK1': (336.5, 5.0, 0),
}


def load_fp(fpid):
    lib, name = fpid.split(':')
    d = os.path.join(HW, lib + '.pretty') if lib == 'PulseGate8' else os.path.join(FPBASE, lib + '.pretty')
    fp = pcbnew.FootprintLoad(d, name)
    if fp is None:
        raise SystemExit(f'footprint not found: {fpid}')
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def pads_xy(fp):
    return {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in fp.Pads()}


def place(fp, x, y, rot, side):
    fp.SetPosition(vec(x, y))
    fp.SetOrientationDegrees(rot)
    if side == 'B':
        fp.Flip(vec(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)


def patch_project():
    import json
    pro_path = os.path.join(HW, 'pulse_gate_8ch_1u.kicad_pro')
    pro = json.load(open(pro_path, encoding='utf8'))
    rules = pro['board']['design_settings']['rules']
    rules.update(min_track_width=LANE_W, min_through_hole_diameter=VIA_DRILL, min_via_diameter=VIA_D,
                 min_copper_edge_clearance=0.3, min_clearance=CLR, min_hole_to_hole=0.25)
    ns = pro['net_settings']
    # Write the Default class explicitly: KiCad 10.0.8's SaveBoard writes the stock Default
    # (0.2 mm clearance, 0.6/0.3 mm via) instead of the one set on the board in build().
    default = next(c for c in ns['classes'] if c['name'] == 'Default')
    default.update(clearance=CLR, track_width=TRK, via_diameter=VIA_D, via_drill=VIA_DRILL)
    body = dict(default, name='BNC_BODY', clearance=BODY_CLR, priority=0)
    ns['classes'] = [c for c in ns['classes'] if c['name'] != 'BNC_BODY'] + [body]
    ns['netclass_patterns'] = [{'netclass': 'BNC_BODY', 'pattern': '/CH*/BNC_BODY'}]
    json.dump(pro, open(pro_path, 'w', encoding='utf8', newline=chr(10)), indent=2)


def build():
    comps, pinnet = read_netlist()
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(4)
    ds.m_TrackMinWidth = MM(LANE_W)
    ds.m_ViasMinSize = MM(VIA_D)
    ds.m_MinThroughDrill = MM(VIA_DRILL)
    ds.m_CopperEdgeClearance = MM(0.3)
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(CLR))
    nc.SetTrackWidth(MM(TRK))
    nc.SetViaDiameter(MM(VIA_D))
    nc.SetViaDrill(MM(VIA_DRILL))

    netnames = sorted(set(pinnet.values()))
    for nm in netnames:
        board.Add(pcbnew.NETINFO_ITEM(board, nm))
    net = {nm: board.FindNet(nm) for nm in netnames}
    code = {nm: net[nm].GetNetCode() for nm in netnames}

    fps = {}

    def add(ref, x, y, rot, side):
        c = comps[ref]
        fp = load_fp(c['fp'])
        board.Add(fp)
        place(fp, x, y, rot, side)
        fp.SetReference(ref)
        fp.SetValue(c['value'])
        fp.SetPath(pcbnew.KIID_PATH(c['path']))
        fp.SetDNP(c['dnp'])
        if c['dnp']:                     # not placed by JLC either
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        for k, v in c['fields'].items():
            if k not in ('Footprint', 'Description'):
                fp.SetField(k, v)
        for f in fp.GetFields():
            if f.GetName() != 'Reference':
                f.SetVisible(False)
        r = fp.Reference()
        r.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
        r.SetTextThickness(MM(0.12))
        r.SetVisible(ref.rstrip('0123456789') in ('UI', 'CM') or ref == 'J2')
        if ref.startswith(('DLA', 'DLG')):
            for f in fp.GetFields():
                f.SetVisible(False)
        for p in fp.Pads():
            nm = pinnet.get((ref, p.GetNumber()))
            # KiCad 10.0.8 parity wants every NC pad on its unconnected-(...) net (10.0.0
            # wanted the root-sheet ones netless)
            if nm:
                p.SetNet(net[nm])
        fps[ref] = fp
        return fp

    # ---- channels
    for n in range(NCH):
        X = cell_x(n)
        for pre, (dx, y, rot) in ISLAND.items():
            add(f'{pre}{n}', X + dx, y, rot, 'F' if pre in ('JIN', 'JOUT') else 'B')
        ui = pads_xy(fps[f'UI{n}'])
        assert ui['12'][1] < UI_Y < ui['1'][1], 'isolator side 2 must face the island'
        for pre, (pin, dx, y, rot) in FPGA_SIDE.items():
            add(f'{pre}{n}', ui[pin][0] + dx, y, rot, 'B')
        for pre, (dx, y, rot, side) in FPGA_CELL.items():
            add(f'{pre}{n}', X + dx, y, rot, side)

    # ---- Cmod: USB (pin 1/48 end) toward +x, pins 1-24 on the lower row
    best = None
    scratch = pcbnew.BOARD()
    for rot in (0, 90, 180, 270):
        fp = load_fp(comps['CM1']['fp'])
        scratch.Add(fp)
        place(fp, CM_X, CM_Y, rot, 'B')
        p = pads_xy(fp)
        if p['1'][0] > p['24'][0] and p['1'][1] > p['48'][1]:
            best = rot
    add('CM1', CM_X, CM_Y, best, 'B')
    cm = pads_xy(fps['CM1'])
    for ref, (x, y, rot) in END.items():
        add(ref, x, y, rot, 'B')
    # J1: pluggable 5 V terminal in the top-right corner, body clear of the Cmod outline
    # J1: the plug's wires leave from the header's open side, in the board plane. The board
    # stands vertically, so that side must face the board's right-hand end (+x): wires then
    # run sideways and back inside the 1U band instead of up/down into neighbouring units.
    # The footprint's open side is the deeper side of its courtyard; pins end up stacked in Y.
    for rot in (0, 90, 180, 270):
        fp = load_fp(comps['J1']['fp'])
        scratch.Add(fp)
        place(fp, 0, 0, rot, 'B')
        p = pads_xy(fp)
        cy = fp.GetCourtyard(pcbnew.B_CrtYd).BBox()
        cx = pcbnew.ToMM(cy.Centre().x) - (p['1'][0] + p['2'][0]) / 2
        if abs(p['1'][0] - p['2'][0]) < 0.01 and cx > 0.2 and p['1'][1] < p['2'][1]:
            add('J1', 380.0 - p['1'][0], 3.0 - p['1'][1], rot, 'B')
            break
    else:
        raise SystemExit('no J1 orientation with its open side toward +x')
    # J2: AUX header directly below Cmod pins 9-12 (pin 2..5 under them)
    for rot in (90, 270):
        fp = load_fp(comps['J2']['fp'])
        scratch.Add(fp)
        place(fp, 0, 0, rot, 'B')
        p = pads_xy(fp)
        if (p['3'][0] - p['2'][0]) * (cm['10'][0] - cm['9'][0]) > 0:
            dx, dy = cm['9'][0] - p['2'][0], 37.6 - p['2'][1]
            add('J2', dx, dy, rot, 'B')
            break

    # ---- JLC placement: rotation and origin against JLC's own (EasyEDA) package models
    for ref, fp in fps.items():
        lcsc = fp.GetFieldText('LCSC') if fp.HasField('LCSC') else ''
        if not lcsc.startswith('C'):
            continue
        corr = JLC.get(lcsc, {'rot': 0, 'origin': None})
        a = fp.GetOrientationDegrees()
        # JLC turns bottom parts as seen from below, unmirrored: 180 - (KiCad - c), which is
        # the rotation given to place() plus c (JLCKicadTools, JLC convention since 2022-07)
        jr = (180 - a + corr['rot']) if fp.IsFlipped() else (a + corr['rot'])
        fp.SetField('JLC Rotation', f'{jr % 360:g}')
        if corr['origin'] == 'centroid':
            # export_board.py rotates a footprint-local offset by the KiCad angle without
            # mirroring, so solve it from the world-space pad centroid
            pts = [p.GetPosition() for p in fp.Pads()]
            wx = pcbnew.ToMM(sum(p.x for p in pts) // len(pts) - fp.GetPosition().x)
            wy = pcbnew.ToMM(sum(p.y for p in pts) // len(pts) - fp.GetPosition().y)
            r = math.radians(a)
            fp.SetField('JLC Offset', f'{wx * math.cos(r) - wy * math.sin(r):.4f},'
                                      f'{wx * math.sin(r) + wy * math.cos(r):.4f}')
        for f in fp.GetFields():
            if f.GetName().startswith('JLC '):
                f.SetVisible(False)
    # The Cmod sockets are not footprints (CM1 carries both rows): their CPL rows sit on
    # the pin rows, origin at the row centre as in EasyEDA's HDR-TH_24P model
    rows = {}
    for num, (x, y) in cm.items():
        rows.setdefault('JS1' if int(num) <= 24 else 'JS2', []).append((x, y))
    extra = json.load(open(EXTRA, encoding='utf8'))
    for item in extra:
        pts = rows[item['designator']]
        assert len(pts) == 24 and max(y for _, y in pts) - min(y for _, y in pts) < 0.01
        item['x_mm'] = round(sum(x for x, _ in pts) / 24, 4)
        item['y_mm'] = round(-pts[0][1], 4)
    with open(EXTRA, 'w', encoding='utf8', newline='\n') as fh:
        json.dump(extra, fh, indent=2)
        fh.write('\n')

    # ---- outline
    for a, b in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(vec(*a)); s.SetEnd(vec(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        board.Add(s)

    # ---- raster model
    g = router.Grid(W, H, CU, edge_margin=0.3)
    for fp in fps.values():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            x0, y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
            x1, y1 = x0 + pcbnew.ToMM(bb.GetWidth()), y0 + pcbnew.ToMM(bb.GetHeight())
            nc_ = p.GetNetCode() or -1
            if p.GetNumber() == '3' and fp.GetReference().startswith(('JIN', 'JOUT')):
                x0, y0, x1, y1 = x0 - 0.4, y0 - 0.4, x1 + 0.4, y1 + 0.4
            for ln, lid in LAYER.items():
                if p.IsOnLayer(lid):
                    g.rect(ln, nc_, x0, y0, x1, y1)
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                for ln in CU:
                    g.rect(ln, -1, x0, y0, x1, y1)
    # barrier rule area (also the end-section gap next to island 7)
    BARRIER = [(0, BAR_Y0), (303.4, BAR_Y0), (303.4, 0), (END_X0 - 0.1, 0), (END_X0 - 0.1, BAR_Y1), (0, BAR_Y1)]
    for ln in CU:
        g.rect(ln, None, 0, BAR_Y0, END_X0 - 0.1, BAR_Y1)
        g.rect(ln, None, 303.4, 0, END_X0 - 0.1, BAR_Y1)
        for n in range(NCH - 1):   # 4 mm gaps between islands
            x1 = isl_rect(n)[2]
            g.rect(ln, None, x1 + 0.6, 0, x1 + 3.4, BAR_Y0)

    tracks = {}   # net -> list of (layer, x, y) points for multi-target routing

    def add_track(nm, layer, pts, w):
        for a, b in zip(pts, pts[1:]):
            if a == b:
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(vec(*a)); t.SetEnd(vec(*b)); t.SetWidth(MM(w))
            t.SetLayer(LAYER[layer]); t.SetNet(net[nm])
            board.Add(t)
            g.segment(layer, code[nm], a, b, w / 2)
            n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.1))
            tracks.setdefault(nm, []).extend((layer, a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                                             for k in range(n + 1))

    via_at = {}

    def add_via(nm, x, y):
        if any(math.hypot(x - a, y - b) < 0.6 for a, b in via_at.get(nm, [])):
            return                       # an overlapping same-net via already joins the layers
        via_at.setdefault(nm, []).append((x, y))
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(vec(x, y)); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL))
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(net[nm])
        board.Add(v)
        for ln in CU:
            g.disk(ln, code[nm], x, y, VIA_D / 2)
            tracks.setdefault(nm, []).append((ln, x, y))

    # ---- EN (In2) and PULSE (F.Cu) buses, laid out deterministically
    gap_top = cm['48'][1] + 2.2          # first EN lane inside the Cmod row gap
    for n in range(NCH):
        ui = pads_xy(fps[f'UI{n}'])
        k = NCH - 1 - n                  # channel 7 on the top lane
        ly = round(LANE_Y0 + LANE_P * k, 3)
        en, pu = f'/EN{n}', f'/PULSE{n}'
        # EN: via under UI pin 2, In2 down to its lane, right, rise left of the Cmod, into the row gap
        xe = round(ui['2'][0], 3)
        add_via(en, xe, LANE_VIA_Y)
        pin = cm[str(48 - n)]
        xr = round(END_X0 + 0.6 + LANE_P * k, 3)
        gy = round(gap_top + LANE_P * k, 3)
        add_track(en, 'In2.Cu', [(xe, LANE_VIA_Y), (xe, ly), (xr, ly), (xr, gy), (pin[0], gy), pin], LANE_W)
        # PULSE: via under UI pin 3, F.Cu down to its lane, right, up into the lower Cmod row
        xp = round(ui['3'][0], 3)
        add_via(pu, xp, LANE_VIA_Y)
        pin = cm[str(n + 1)]
        add_track(pu, 'F.Cu', [(xp, LANE_VIA_Y), (xp, ly), (pin[0], ly), pin], LANE_W)
        # Later taps (pulldown, indicator drivers) join at the via or the Cmod pin, never
        # mid-lane: keep only those two ends as routing targets.
        for nm, x0, p1 in ((en, xe, cm[str(48 - n)]), (pu, xp, pin)):
            tracks[nm] = [q for q in tracks[nm] if (abs(q[1] - x0) < 1e-6 and abs(q[2] - LANE_VIA_Y) < 1e-6)
                          or (abs(q[1] - p1[0]) < 1e-6 and abs(q[2] - p1[1]) < 1e-6)]

    # ---- signal routing
    def terminals(nm):
        out = []
        for ref, fp in fps.items():
            for p in fp.Pads():
                if p.GetNetname() == nm:
                    x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
                    ls = [ln for ln, lid in LAYER.items() if p.IsOnLayer(lid)]
                    out.append((ref, p.GetNumber(), x, y, ls))
        return out

    failures = []

    def route_net(nm, window, layers=('B.Cu',), w=TRK, clr=RCLR):
        terms = terminals(nm)
        if not terms:
            return
        tree = list(tracks.get(nm, []))
        pending = list(terms)
        if not tree:
            t0 = pending.pop(0)
            tree = [(l, t0[2], t0[3]) for l in t0[4]]
        else:
            # pads already touched by deterministic copper count as connected
            def touched(t):
                return any(abs(t[2] - x) < 0.05 and abs(t[3] - y) < 0.05 for _, x, y in tree)
            pending = [t for t in pending if not touched(t)]
        while pending:
            pending.sort(key=lambda t: min(math.hypot(t[2] - x, t[3] - y) for _, x, y in tree))
            t = pending.pop(0)
            res = None
            for lay in (layers, tuple(dict.fromkeys(layers + ('F.Cu',)))):
                starts = [(l, t[2], t[3]) for l in t[4] if l in lay]
                res = g.route(code[nm], starts, tree, list(lay), w / 2, clr, VIA_D / 2, window)
                if res:
                    break
            if not res:
                failures.append(f'{nm}: {t[0]}.{t[1]}')
                tree += [(l, t[2], t[3]) for l in t[4]]
                continue
            runs, vias = res
            for k, (l, pts) in enumerate(runs):
                seg_len = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
                if 0 < k < len(runs) - 1 and seg_len < VIA_D:
                    continue                   # hop shorter than a via: the merged via already joins it
                if k == 0:
                    pts = [(t[2], t[3])] + pts[1:] if len(pts) > 1 else [(t[2], t[3])] + pts
                if k == len(runs) - 1:
                    # end exactly on the existing copper it joins, not on the 0.05 mm grid cell
                    ex, ey = pts[-1]
                    near = min((p for p in tree if p[0] == l), key=lambda p: math.hypot(p[1] - ex, p[2] - ey),
                               default=None)
                    if near and math.hypot(near[1] - ex, near[2] - ey) < 0.12:
                        pts = pts[:-1] + [(near[1], near[2])]
                add_track(nm, l, pts, w)
            for x, y in vias:
                add_via(nm, x, y)
            tree += [(l, t[2], t[3]) for l in t[4]]

    # ---- plane connections (vias into the zone of the pad's net)
    def in_rects(x, y, rects, m=0.6):
        return any(r[0] + m <= x <= r[2] - m and r[1] + m <= y <= r[3] - m for r in rects)

    FPGA_RECTS = [(0.5, FP_Y0, W - 0.5, H - 0.5), (END_X0, 0.5, W - 0.5, H - 0.5)]
    P5_RECTS = [(0.5, FP_Y0, W - 0.5, H - 0.5), (378.0, 0.5, W - 0.5, H - 0.5), (END_X0, 0.5, W - 0.5, 10.3)]
    V33_RECTS = [(0.5, V33_Y0, W - 0.5, H - 0.5)]

    def plane_rects(nm):
        if nm.endswith('/ISO_GND') or nm.endswith('/ISO_VCC'):
            r = isl_rect(int(nm.split('/')[1][2:]))
            return [r]
        return {'/GND': FPGA_RECTS, '/+5V_EXT': P5_RECTS, '/+3V3': V33_RECTS}.get(nm)

    drop_fail = []

    def connect_to_plane(ref, p, nm, rects, radius=7.0):
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        lay = 'F.Cu' if p.IsOnLayer(pcbnew.F_Cu) and not p.IsOnLayer(pcbnew.B_Cu) else 'B.Cu'
        w = 0.5 if nm == '/+5V_EXT' else 0.3
        win = (max(px - radius, 0.3), max(py - radius, 0.3), min(px + radius, W - 0.3), min(py + radius, H - 0.3))
        i0, j0 = g.ij(win[0], win[1]); i1, j1 = g.ij(win[2], win[3])
        wn = (i0, i1, j0, j1)
        legal = None
        for ln in CU:
            b = ~g._blocked(ln, code[nm], wn, VIA_D / 2 + RCLR)
            legal = b if legal is None else legal & b
        targets = []
        for ii in range(0, i1 - i0, 4):
            for jj in range(0, j1 - j0, 4):
                if legal[ii, jj]:
                    x, y = g.xy(ii + i0, jj + j0)
                    if in_rects(x, y, rects, 0.5) and math.hypot(x - px, y - py) > 0.75:
                        targets.append((lay, x, y))
        own = [(l, x, y) for l, x, y in tracks.get(nm, []) if l == lay and win[0] <= x <= win[2] and win[1] <= y <= win[3]]
        for f2 in fps.values():            # same-net through-hole pads reach the planes directly
            for q in f2.Pads():
                if q.GetNetname() == nm and q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                    qx, qy = pcbnew.ToMM(q.GetPosition().x), pcbnew.ToMM(q.GetPosition().y)
                    if win[0] <= qx <= win[2] and win[1] <= qy <= win[3]:
                        own.append((lay, qx, qy))
        if not targets and not own:
            return False
        res = g.route(code[nm], [(lay, px, py)], targets + own, [lay], w / 2, RCLR, VIA_D / 2, win)
        if not res:
            return False
        runs, _ = res
        pts = runs[0][1]
        pts = [(px, py)] + pts[1:]
        end = pts[-1]
        add_track(nm, lay, pts, w)
        if not any(abs(end[0] - x) < 0.03 and abs(end[1] - y) < 0.03 for _, x, y in own):
            add_via(nm, end[0], end[1])
        return True


    for n in range(NCH):
        X = cell_x(n)
        isl = isl_rect(n)
        win = (isl[0] - 1.5, 0.4, isl[2] + 1.5, BAR_Y0 + 0.1)
        for s in ('PULSE_ISO', 'EN_ISO', 'BUF_A', 'IN_RAW', 'GATE_ISO', 'OUT_RAW', 'VSEL'):
            route_net(f'/CH{n}/{s}', win)
        fwin = (X + 0.6, BAR_Y1 - 0.1, X + 37.9, H - 0.4)
        route_net(f'/CH{n}/BNC_BODY', (isl[0] - 1.5, 0.4, isl[2] + 1.5, BAR_Y0 + 0.1), layers=('F.Cu', 'B.Cu'), clr=BODY_CLR + 0.06)
        # Fan out every FPGA-side power pin of this channel first (isolator side 1, decoupling,
        # indicator drivers), so the EN/PULSE/LED signals route around short plane stubs
        # instead of enclosing a pad that then has no room left for its via.
        for ref, fp in fps.items():
            if not ref.endswith(str(n)) or ref.rstrip('0123456789') + str(n) != ref:
                continue
            for p in fp.Pads():
                nm = p.GetNetname()
                py = pcbnew.ToMM(p.GetPosition().y)
                if nm in ('/+3V3', '/GND', '/+5V_EXT') and py > BAR_Y1 and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                    connect_to_plane(ref, p, nm, plane_rects(nm))
        fcell = (X + 0.6, BAR_Y1 - 0.1, X + 37.9, H - 0.4)
        for s in ('F_LEDA_A', 'F_LEDG_A', 'F_LEDA_DRV', 'F_LEDG_DRV', 'F_OS_C', 'F_OS_RC'):
            route_net(f'/CH{n}/{s}', fcell)          # short local links before the long ones
        route_net(f'/EN{n}', fwin)
        route_net(f'/PULSE{n}', fwin)
    ewin = (END_X0, 0.4, W - 0.4, H - 0.4)
    for nm, w in (('/VIN_RAW', 1.0), ('/VIN_F', 1.0), ('/Q1_G', TRK), ('/VU_5V', 0.4),
                  ('/AUX0', TRK), ('/AUX1', TRK), ('/AUX2', TRK), ('/AUX3', TRK)):
        route_net(nm, ewin, w=w)
    # ---- remaining plane drop vias
    for ref, fp in fps.items():
        for p in fp.Pads():
            nm = p.GetNetname()
            rects = plane_rects(nm)
            if not rects or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
            if any(abs(px - x) < 0.05 and abs(py - y) < 0.05 for _, x, y in tracks.get(nm, [])):
                continue                     # already connected earlier
            if not connect_to_plane(ref, p, nm, rects):
                if not connect_to_plane(ref, p, nm, rects, radius=14.0):
                    drop_fail.append(f'{ref}.{p.GetNumber()} {nm}')

    # ---- zones
    def zone(nm, layer, pts, prio=0):
        z = pcbnew.ZONE(board)
        z.SetLayer(LAYER[layer]); z.SetNet(net[nm]); z.SetAssignedPriority(prio)
        z.SetLocalClearance(MM(0.3)); z.SetMinThickness(MM(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        ol = z.Outline(); ol.NewOutline()
        for x, y in pts:
            ol.Append(MM(x), MM(y))
        board.Add(z)

    def rect_pts(r):
        return [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]

    for n in range(NCH):
        r = rect_pts(isl_rect(n))
        for ln in ('F.Cu', 'B.Cu', 'In1.Cu'):
            zone(f'/CH{n}/ISO_GND', ln, r)
        zone(f'/CH{n}/ISO_VCC', 'In2.Cu', r)
    fpga = [(0.5, FP_Y0), (END_X0, FP_Y0), (END_X0, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)]
    zone('/GND', 'In1.Cu', fpga)
    zone('/GND', 'B.Cu', fpga)
    zone('/+5V_EXT', 'F.Cu', [(0.5, FP_Y0), (378.0, FP_Y0), (378.0, 10.3), (END_X0, 10.3), (END_X0, 0.5),
                              (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)])
    zone('/+3V3', 'In2.Cu', rect_pts((0.5, V33_Y0, W - 0.5, H - 0.5)))

    ka = pcbnew.ZONE(board)
    ka.SetIsRuleArea(True)
    ka.SetDoNotAllowZoneFills(True); ka.SetDoNotAllowVias(True); ka.SetDoNotAllowTracks(True)
    ka.SetDoNotAllowPads(False); ka.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for lid in LAYER.values():
        ls.addLayer(lid)
    ka.SetLayerSet(ls)
    ol = ka.Outline(); ol.NewOutline()
    for x, y in BARRIER:
        ol.Append(MM(x), MM(y))
    ka.SetZoneName('ISOLATION_BARRIER')
    board.Add(ka)

    # ---- silkscreen. B (back) is the side you see in the rack: no chassis behind the plate.
    # F faces the plate and is only seen while bolting the jacks in. Text >= 1.0 mm high with
    # >= 0.16 mm strokes (JLC's legible minimum is about 1.0 / 0.15 mm).
    REV, REV_DATE, AUTHOR = 'A', '2026-11', 'O. Grasdijk'

    def silk(txt, x, y, size=1.0, side='B', bold=False, angle=0):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(txt); t.SetPosition(vec(x, y)); t.SetTextAngleDegrees(angle)
        t.SetLayer(pcbnew.B_SilkS if side == 'B' else pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        t.SetTextThickness(MM(max(0.16, size * (0.2 if bold else 0.15))))
        t.SetMirrored(side == 'B')
        board.Add(t)

    j1 = pads_xy(fps['J1'])
    silk('J1 5V IN', j1['1'][0] - 11.5, (j1['1'][1] + j1['2'][1]) / 2)
    silk('+5V', j1['1'][0] - 5.9, j1['1'][1])
    silk('0V', j1['2'][0] - 5.9, j1['2'][1])
    silk('BARRIER - NO COPPER', isl_rect(2)[2] + 2.0, 25, 1.2)
    for n in range(NCH):
        silk(f'CH{n}', isl_rect(n)[0] + 2.5, 19.6, 1.2, bold=True)
        # which jack is which: back labels sit above each jack's centre pin, front ones below its body
        for pre, lab in (('JIN', 'IN'), ('JOUT', 'OUT')):
            x = fps[f'{pre}{n}'].GetPosition().x / 1e6
            silk(f'{lab}{n}', x, 2.0, 1.2)
            silk(f'{lab}{n}', x, 19.0, 1.2, side='F')
    # title block, back of the end section beside the Cmod (y 1-9 is clear of the module body)
    silk('PULSE GATE 8CH 1U', 320.0, 2.2, 1.4, bold=True)
    silk(f'rev {REV}  {REV_DATE}', 314.5, 4.6)
    silk(AUTHOR, 314.5, 6.8)
    silk('S/N', 324.6, 4.6)
    sn = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)   # box to write a serial number in
    sn.SetStart(vec(322.6, 5.6)); sn.SetEnd(vec(332.6, 8.6))
    sn.SetLayer(pcbnew.B_SilkS); sn.SetWidth(MM(0.16)); board.Add(sn)
    silk(f'PULSE GATE 8CH rev {REV}', 334, 30.6, 1.2, side='F')
    j2 = pads_xy(fps['J2'])
    # pin names stand upright above each pin: 1.0 mm text side by side does not fit a 2.54 mm pitch
    for pin, lab in (('1', '3V3'), ('2', 'A0'), ('3', 'A1'), ('4', 'A2'), ('5', 'A3'), ('6', 'GND')):
        silk(lab, j2[pin][0], j2[pin][1] - 3.0, angle=90)
    silk('J2 AUX: FPGA 3.3V I/O, NOT ISOLATED', (j2['1'][0] + j2['6'][0]) / 2, j2['1'][1] - 5.4)

    board.BuildListOfNets()
    pcbnew.SaveBoard(OUT, board)
    # Design rules and netclasses live in the .kicad_pro, which SaveBoard rewrites, so
    # patch it after saving and reload before the final fill so the fill obeys it.
    patch_project()
    board = pcbnew.LoadBoard(OUT)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(OUT, board)
    patch_project()
    print(f'wrote {OUT}: {len(fps)} footprints')
    print(f'route failures: {len(failures)}', *failures[:40], sep='\n  ')
    print(f'drop-via failures: {len(drop_fail)}', *drop_fail[:40], sep='\n  ')


if __name__ == '__main__':
    build()
