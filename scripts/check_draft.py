#!/usr/bin/env python3
"""Netlist assertions for the pulse_gate_8ch_1u schematic draft.

    kicad-cli sch export netlist --format kicadxml -o docs/draft.net.xml hardware/pulse_gate_8ch_1u.kicad_sch
    python scripts/check_draft.py docs/draft.net.xml

Checks the FPGA pin map, that each channel's ISO_* domain touches only that
channel's parts and only side 2 of its isolator, and that the external 5 V never
reaches Cmod VU. Prints each failure; exits nonzero if any.
"""
import sys
import xml.etree.ElementTree as ET

NCH = 8
ISO_LOCAL = ('BNC_BODY', 'IN_RAW', 'OUT_RAW', 'BUF_A', 'PULSE_ISO', 'EN_ISO', 'GATE_ISO', 'VSEL')


def main(path):
    root = ET.parse(path).getroot()
    nets = {n.get('name'): {(x.get('ref'), x.get('pin')) for x in n.findall('node')}
            for n in root.find('nets')}
    fail = []

    def chk(cond, msg):
        if not cond:
            fail.append(msg)

    for n in range(NCH):
        chk(nets.get(f'/EN{n}') == {('CM1', str(48 - n)), (f'UI{n}', '2'), (f'RENF{n}', '1'), (f'UL{n}', '2')},
            f'EN{n}: {nets.get(f"/EN{n}")}')
        chk(nets.get(f'/PULSE{n}') == {('CM1', str(n + 1)), (f'UI{n}', '3'), (f'UM{n}', '2')},
            f'PULSE{n}: {nets.get(f"/PULSE{n}")}')
        g = nets.get(f'/CH{n}/ISO_GND', set())
        chk({f'JIN{n}', f'JOUT{n}', f'UI{n}', f'UB{n}', f'UG{n}'} <= {r for r, _ in g},
            f'CH{n} ISO_GND missing parts')

    for name, nodes in nets.items():
        parts = name.strip('/').split('/')
        if len(parts) == 2 and parts[0].startswith('CH') and (parts[1].startswith('ISO_') or parts[1] in ISO_LOCAL):
            ch = parts[0][2:]
            for ref, pin in nodes:
                if ref.startswith('#'):
                    continue
                chk(ref.endswith(ch), f'{name} reaches another channel via {ref}.{pin}')
                if ref.startswith('UI'):
                    chk(int(pin) >= 11, f'{name} reaches isolator side 1 at {ref}.{pin}')

    for n in range(NCH):
        body = nets.get(f'/CH{n}/BNC_BODY', set())
        chk(body == {(f'JIN{n}', '3'), (f'JOUT{n}', '3')}, f'CH{n} BNC_BODY must touch only the BNC posts: {body}')
    chk(nets.get('/VIN_RAW') == {('J1', '1'), ('F1', '1')}, f'VIN_RAW: {nets.get("/VIN_RAW")}')
    chk(('J1', '2') in nets.get('/GND', set()), 'J1 pin 2 must be GND')
    chk(('CM1', '24') not in nets.get('/+5V_EXT', set()), 'Cmod VU is on +5V_EXT')
    chk(nets.get('/VU_5V') == {('CM1', '24'), ('U33', '1'), ('U33', '3'), ('C1', '1')},
        f'VU_5V: {nets.get("/VU_5V")}')
    chk({x for x in nets.get('/+5V_EXT', set()) if x[0].startswith('UI')} ==
        {(f'UI{n}', '9') for n in range(NCH)}, '+5V_EXT must feed only isolator VDD pins')
    for name, nodes in nets.items():   # indicator nets stay on the FPGA side
        if '/F_' in name:
            chk(not any(r.startswith(('UI', 'UB', 'UG', 'JIN', 'JOUT')) for r, _ in nodes), f'{name} touches the island')
    chk({x for x in nets.get('/+3V3', set()) if x[0].startswith('UI')} ==
        {(f'UI{n}', p) for n in range(NCH) for p in ('1', '4', '5')}, '+3V3 isolator pins')

    print(f'{len(nets)} nets checked')
    for m in fail:
        print('FAIL', m)
    print('FAIL' if fail else 'PASS')
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'docs/draft.net.xml'))
