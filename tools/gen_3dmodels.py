#!/usr/bin/env python3
"""Generate simplified STEP models for the custom footprints in this library.

Each model is a coloured envelope: the body box is taken from the footprint's F.Fab
outline, the height from HEIGHTS below (datasheet values, or a stated approximation in
the footprint description), plus terminals at the pad locations and a pin-1 dot.
They are meant for collision checks and assembly renders, not for photo-real output.

The footprint stores a path relative to its .pretty directory:

    ../../3dmodels/<FootprintLib>.3dshapes/<Footprint>.step

KiCad resolves that from the footprint library named in the library table, so the
model is found for a submodule checkout and for a fixed checkout registered with
KICADLIB_DIR. The model path itself does not use KICADLIB_DIR.

Usage (needs CadQuery >= 2.4):
    python tools/gen_3dmodels.py            # writes 3dmodels/<lib>.3dshapes/<footprint>.step
"""
import math, os, re, sys
import cadquery as cq

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEIGHTS = {
    'BTB_2x12_P0.5mm_BTB050024_Plug': 0.6,
    'BTB_2x12_P0.5mm_BTB050024_Receptacle': 0.9,
    'Battery_BT25001-003_1x03': 2.0,
    'CUI_CMT-0525-75-SMT_5x5mm': 2.5,
    'FPC_1x06_P0.5mm_FPC05006-42203': 1.0,
    'FPC_1x10_P0.5mm_FPC05010-42201': 1.0,
    'Hamamatsu_G11193-03_2P': 1.8,
    'Kingbright_APFA2507_RGB_4P': 0.8,
    'LED_SMC1550_PLCC-2': 1.9,
    'Maxim_LGA-10_2x2mm': 0.75,
    'Maxim_OESIP-14_5.6x3.3mm_P0.8mm': 1.55,
    'Maxim_WLP-16_1.6x1.6mm_Layout4x4_P0.35mm': 0.5,
    'Maxim_WLP-20_2.05x1.85mm_Layout5x4_P0.4mm': 0.64,
    'Maxim_WLP-72_4.88x4.19mm_Layout9x8_P0.5mm': 0.64,
    'Microchip_TDFN-8-1EP_2x3mm_P0.5mm': 0.75,
    'Molex_051281-0594_1x05_P0.5mm': 0.9,
    'Osram_CT_DBLP31.12_3P': 0.6,
    'Osram_SFH7013_4P': 0.6,
    'Osram_SFH7074_12.0x4.1mm': 0.8,
    'PogoPin_1x02_P4.00mm_THT': 1.6,
    'Raytac_MDBT50Q_10.0x15.0mm': 2.2,
    'SW_TL3340AF160QG': 2.05,
    'Texas_X1SON-2_DPY_1.0x0.6mm_P0.65mm': 0.45,
    'USB-C_Receptacle_24P_Hybrid_SMD-THT': 3.26,
    'Vishay_VCNL3040_4.0x2.0mm': 1.1,
    'Vishay_VEMD5080X01_5x4mm': 0.9,
    'WiFi_Module_WE10_30P': 2.2,
    'onsemi_UQFN-12_1.7x2.0mm_P0.4mm': 0.55,
}

C = {
    'black': (0.12, 0.12, 0.12), 'ic': (0.08, 0.08, 0.08), 'metal': (0.78, 0.78, 0.80), 'gold': (0.85, 0.70, 0.30),
    'beige': (0.90, 0.85, 0.72), 'white': (0.95, 0.95, 0.93), 'pcb': (0.10, 0.35, 0.20), 'lens': (0.85, 0.80, 0.45),
    'window': (0.30, 0.30, 0.45), 'ceramic': (0.92, 0.90, 0.85), 'dot': (0.85, 0.85, 0.85),
}

def style(name):
    n = name.lower()
    if 'mdbt50q' in n or 'we10' in n: return 'module'
    if 'usb-c' in n: return 'usbc'
    if 'pogo' in n: return 'pogo'
    if 'btb' in n or 'fpc' in n or 'molex' in n: return 'conn'
    if 'battery' in n: return 'battery'
    if 'tl3340' in n: return 'switch'
    if 'g11193' in n: return 'ceramic_window'
    if 'plcc' in n or 'sfh7013' in n or 'dblp' in n or 'apfa' in n: return 'led'
    if 'sfh7074' in n or 'oesip' in n or 'vcnl' in n or 'vemd' in n: return 'opto'
    return 'ic'

def parse(path):
    s = open(path).read()
    pts = []
    for m in re.finditer(r'\((fp_line|fp_rect|fp_poly|fp_circle)(.*?)\(layer "F\.Fab"\)', s, re.S):
        body = m.group(2)
        for x, y in re.findall(r'\((?:start|end|xy|center) ([-\d.]+) ([-\d.]+)\)', body):
            pts.append((float(x), float(y)))
    pads = []
    for m in re.finditer(r'\(pad "([^"]*)" (smd|thru_hole|np_thru_hole) (\w+)\s*\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)\s*\(size ([-\d.]+) ([-\d.]+)\)(.*?)\(layers', s, re.S):
        num, kind, shape, x, y, rot, w, h, rest = m.groups()
        d = re.search(r'\(drill (?:oval )?([-\d.]+)', rest)
        pads.append(dict(num=num, kind=kind, shape=shape, x=float(x), y=float(y), rot=float(rot or 0),
                         w=float(w), h=float(h), drill=float(d.group(1)) if d else 0.0))
    lib = os.path.basename(os.path.dirname(path))[:-len('.pretty')]
    return lib, pts, pads

def box(x0, y0, x1, y1, z0, z1):
    return cq.Workplane('XY').box(abs(x1 - x0), abs(y1 - y0), z1 - z0, centered=False).translate((min(x0, x1), min(y0, y1), z0))

def build(name, path):
    lib, pts, pads = parse(path)
    H = HEIGHTS[name]
    xs = [p[0] for p in pts] or [p['x'] for p in pads]; ys = [-p[1] for p in pts] or [-p['y'] for p in pads]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    st = style(name)
    a = cq.Assembly(name=name)
    # terminals
    term = None
    for i, p in enumerate(pads):
        px, py = p['x'], -p['y']
        if p['kind'] == 'smd':
            w, h = p['w'] * 0.8, p['h'] * 0.8
            t = cq.Workplane('XY').box(w, h, min(0.12, H * 0.3), centered=(True, True, False))
            if p['rot']: t = t.rotate((0, 0, 0), (0, 0, 1), p['rot'])
            t = t.translate((px, py, 0))
        elif p['kind'] == 'thru_hole':
            t = cq.Workplane('XY').circle(max(p['drill'] * 0.4, 0.1)).extrude(min(H, 1.0) + 2.0).translate((px, py, -2.0))
        else:
            if st in ('conn', 'switch', 'usbc', 'ic'):
                peg = cq.Workplane('XY').circle(p['drill'] * 0.45).extrude(1.0).translate((px, py, -1.0))
                a.add(peg, name='peg%d' % i, color=cq.Color(*C['black' if st != 'conn' else 'beige']))
            continue
        term = t if term is None else term.union(t)
    if term is not None and st != 'pogo':
        a.add(term, name='terminals', color=cq.Color(*C['metal']))
    W, L = x1 - x0, y1 - y0
    if st == 'module':
        a.add(box(x0, y0, x1, y1, 0, 0.8), name='substrate', color=cq.Color(*C['pcb']))
        shy1 = y1 - (3.6 if 'mdbt50q' in name.lower() else 5.6)  # antenna end (y- in footprint = +y here) not shielded
        a.add(box(x0 + 0.4, y0 + 0.4, x1 - 0.4, shy1, 0.8, H), name='shield', color=cq.Color(*C['metal']))
    elif st == 'usbc':
        shell = cq.Workplane('XY').box(W, L, H, centered=False).edges('|Y').fillet(min(H, W) * 0.45).translate((x0, y0, 0))
        mouth = cq.Workplane('XY').box(W - 0.5, 1.0, H - 0.5, centered=False).edges('|Y').fillet((H - 0.5) * 0.45)
        mouth = mouth.translate((x0 + 0.25, y1 - 0.99, 0.25))
        a.add(shell.cut(mouth), name='shell', color=cq.Color(*C['metal']))
        a.add(box(x0 + 1.2, y1 - 3.0, x1 - 1.2, y1 - 1.0, H / 2 - 0.35, H / 2 + 0.35), name='tongue', color=cq.Color(*C['black']))
    elif st == 'pogo':
        for p in pads:
            if p['kind'] != 'thru_hole': continue
            px, py = p['x'], -p['y']
            a.add(cq.Workplane('XY').circle(p['drill'] * 0.45).extrude(2.6).translate((px, py, -2.6)), name='tail' + p['num'], color=cq.Color(*C['gold']))
            a.add(cq.Workplane('XY').circle(p['w'] * 0.5).extrude(H * 0.6).translate((px, py, 0)), name='barrel' + p['num'], color=cq.Color(*C['gold']))
            a.add(cq.Workplane('XY').circle(p['w'] * 0.3).extrude(H).translate((px, py, 0)), name='plunger' + p['num'], color=cq.Color(*C['gold']))
    elif st == 'switch':
        a.add(box(x0, y0, x1, y1, 0, H), name='body', color=cq.Color(*C['black']))
        a.add(box(x0 - 0.05, y0, x1 + 0.05, y0 + 0.4, 0, H + 0.05), name='bracket', color=cq.Color(*C['metal']))
        cx = (x0 + x1) / 2
        a.add(cq.Workplane('XZ').center(cx, H / 2).rect(1.2, 0.9).extrude(-0.9).translate((0, y1, 0)), name='actuator', color=cq.Color(*C['black']))
    elif st == 'conn':
        a.add(box(x0, y0, x1, y1, 0, H), name='body', color=cq.Color(*C['beige']))
        if 'fpc' in name.lower() or 'molex' in name.lower():
            a.add(box(x0, y0, x1, y0 + min(W, L) * 0.35, H * 0.6, H + 0.05), name='actuator', color=cq.Color(*C['black']))
    elif st == 'battery':
        a.add(box(x0, y0, x1, y1, 0, H), name='body', color=cq.Color(*C['black']))
    elif st == 'led':
        a.add(box(x0, y0, x1, y1, 0, H * 0.85), name='body', color=cq.Color(*C['white']))
        r = min(W, L) * 0.35
        a.add(cq.Workplane('XY').circle(r).extrude(H * 0.15).translate(((x0 + x1) / 2, (y0 + y1) / 2, H * 0.85)), name='lens', color=cq.Color(*C['lens']))
    elif st == 'ceramic_window':
        a.add(box(x0, y0, x1, y1, 0, H * 0.9), name='body', color=cq.Color(*C['ceramic']))
        a.add(box(x0 + W * 0.25, y0 + L * 0.2, x1 - W * 0.25, y1 - L * 0.2, H * 0.9, H), name='window', color=cq.Color(*C['window']))
    elif st == 'opto':
        a.add(box(x0, y0, x1, y1, 0, H * 0.9), name='body', color=cq.Color(*C['black']))
        if W >= L:
            n = 2; ww = W / 5
            for k in range(n):
                cx = x0 + W * (0.3 + 0.4 * k)
                a.add(box(cx - ww / 2, y0 + L * 0.25, cx + ww / 2, y1 - L * 0.25, H * 0.9, H), name='win%d' % k, color=cq.Color(*C['window']))
        else:
            n = 2; hh = L / 5
            for k in range(n):
                cy = y0 + L * (0.3 + 0.4 * k)
                a.add(box(x0 + W * 0.25, cy - hh / 2, x1 - W * 0.25, cy + hh / 2, H * 0.9, H), name='win%d' % k, color=cq.Color(*C['window']))
    else:
        a.add(box(x0, y0, x1, y1, max(0.05, min(0.12, H * 0.3)) if 'wlp' in name.lower() else 0, H), name='body', color=cq.Color(*C['ic']))
    # pin-1 dot on the top face, in the body corner nearest pad 1
    p1 = next((p for p in pads if p['num'] in ('1', 'A1', '1A')), None)
    if p1 is not None and st not in ('pogo', 'usbc'):
        px, py = p1['x'], -p1['y']
        r = max(0.08, min(W, L) * 0.06)
        cx = x0 + 2 * r if abs(px - x0) <= abs(px - x1) else x1 - 2 * r
        cy = y0 + 2 * r if abs(py - y0) <= abs(py - y1) else y1 - 2 * r
        a.add(cq.Workplane('XY').circle(r).extrude(0.02).translate((cx, cy, H)), name='pin1', color=cq.Color(*C['dot']))
    out = os.path.join(ROOT, '3dmodels', lib + '.3dshapes', name + '.step')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    a.save(out, exportType='STEP')
    # reproducible output: fixed timestamp in the STEP header
    txt = open(out, encoding='utf-8', errors='replace').read()
    txt = re.sub(r"(FILE_NAME\('[^']*',)'[^']*'", r"\1'2026-01-01T00:00:00'", txt, count=1)
    open(out, 'w', encoding='utf-8', newline='\n').write(txt)
    write_model_path(path, footprint_model_path(lib, name + '.step'))
    return out

def fallback_models():
    """Models for stock KiCad footprints that ship without a 3D model (KiCad 10.0.x)."""
    out = os.path.join(ROOT, '3dmodels', 'KiCADLib_Fallback.3dshapes', 'Crystal_SMD_2012-2Pin_2.0x1.2mm.step')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    a = cq.Assembly(name='Crystal_SMD_2012-2Pin_2.0x1.2mm')
    a.add(box(-1.0, -0.6, 1.0, 0.6, 0.0, 0.2), name='base', color=cq.Color(*C['ceramic']))
    a.add(box(-0.9, -0.5, 0.9, 0.5, 0.2, 0.6), name='lid', color=cq.Color(*C['metal']))
    for i, x in enumerate((-0.7, 0.7)):
        a.add(box(x - 0.3, -0.45, x + 0.3, 0.45, -0.001, 0.05), name='t%d' % i, color=cq.Color(*C['gold']))
    a.save(out, exportType='STEP')
    fp = os.path.join(ROOT, 'footprints', 'KiCADLib_Passives.pretty', 'CM8V32768TA020125.kicad_mod')
    if os.path.exists(fp):
        write_model_path(fp, footprint_model_path('KiCADLib_Fallback', 'Crystal_SMD_2012-2Pin_2.0x1.2mm.step'))
    return out

def footprint_model_path(shapes_lib, filename):
    """Model path stored on the footprint, relative to the .pretty directory."""
    return '../../3dmodels/%s.3dshapes/%s' % (shapes_lib, filename)

def write_model_path(fp_path, rel):
    """Point the footprint's KiCADLib model at ``rel``. Stock KiCad models are left alone."""
    text = open(fp_path, encoding='utf-8').read()
    def repl(m):
        return m.group(1) + rel + m.group(2)
    new, n = re.subn(
        r'(\(model\s+")(?:\$\{KICADLIB_DIR\}/3dmodels/|\.\./\.\./3dmodels/)[^"]+(")',
        repl, text, count=1)
    if n != 1:
        raise SystemExit('model path not updated in %s' % fp_path)
    if new != text:
        open(fp_path, 'w', encoding='utf-8', newline='\n').write(new)

def main():
    only = set(sys.argv[1:])
    if only == {'--fallback'}:
        print(fallback_models()); return
    n = 0
    for d in sorted(os.listdir(os.path.join(ROOT, 'footprints'))):
        for f in sorted(os.listdir(os.path.join(ROOT, 'footprints', d))):
            name = f[:-len('.kicad_mod')]
            if only and name not in only: continue
            text = open(os.path.join(ROOT, 'footprints', d, f), encoding='utf-8').read()
            if '${KICADLIB_DIR}/3dmodels/' not in text and '../../3dmodels/' not in text:
                continue  # no model, or a stock KiCad model is referenced
            if name not in HEIGHTS:
                print('no height for', name); continue
            print(build(name, os.path.join(ROOT, 'footprints', d, f))); n += 1
    print('models:', n)

if __name__ == '__main__':
    main()
