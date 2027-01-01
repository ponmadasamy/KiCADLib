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
# Vendor STEPs (Mouser / Ultra Librarian) — do not overwrite with envelopes.
VENDOR_STEPS = {
    'Osram_SFH7074_12.0x4.1mm',
    'Osram_SFH7013_4P',
    'Maxim_OESIP-14_5.6x3.3mm_P0.8mm',
    'Vishay_VEMD5080X01_5x4mm',
    'Microchip_TDFN-8-1EP_2x3mm_P0.5mm',
    'Raytac_AN54LM-20A_9.9x13.3mm',
    'Raytac_AN7002Q_10.8x17.1mm',
}

HEIGHTS = {
    # Morecrafts B0513 (H=1.3) / B0524 (H=2.4); filenames keep legacy Allegro land tag
    'BTB_2x12_P0.5mm_BTB050024_Plug': 1.3,
    'BTB_2x12_P0.5mm_BTB050024_Receptacle': 2.4,
    'XUNPU_BTB0.540-24PLBSB1-GB42': 4.0,
    'XUNPU_BTB0.545-24PLBSB1-MB42': 4.5,
    'Battery_BT25001-003_1x03': 2.0,
    'Antenk_ABT28-03LCXD': 4.18,  # housing 3.0 mm; contact peak 4.18 mm
    'CUI_CMT-0525-75-SMT_5x5mm': 2.5,
    'FPC_1x06_P0.5mm_FPC05006-42203': 1.0,
    'FPC_1x10_P0.5mm_FPC05010-42201': 1.0,
    'Hamamatsu_G11193-03_2P': 1.5,  # KIRDA0210EC overall height (ceramic + resin)
    'Kingbright_APFA2507_RGB_4P': 0.8,
    'LED_SMC1550_PLCC-2': 1.1,  # SMC1550 datasheet 1.1 ± 0.15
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
    'PogoPin_1x02_P4.00mm_THT': 4.5,  # 2P magnetic: 2x2 gold pins, no housing over silk
    'Raytac_MDBT50Q_10.0x15.0mm': 2.2,
    'SW_TL3340AF160QG': 2.05,
    'Texas_X1SON-2_DPY_1.0x0.6mm_P0.65mm': 0.45,
    'USB-C_Receptacle_24P_Hybrid_SMD-THT': 3.26,
    'Vishay_VCNL3040_4.0x2.0mm': 1.1,
    'Vishay_VEMD5080X01_5x4mm': 0.9,
    'WiFi_Module_WE10_30P': 2.2,
    'onsemi_UQFN-12_1.7x2.0mm_P0.4mm': 0.55,
    'ST_LIS2DW12_LGA-12_2x2mm_P0.5mm': 0.70,
    'ST_LPS22HH_HLGA-10_2x2mm_P0.5mm': 0.80,
    'TI_HDC2080_WSON-6_3x3mm_P1.00mm_EP1.5x2.4mm': 0.80,
    'Melexis_MLX90632_SFN_3x3mm_P0.5mm': 1.00,
    'Infineon_IM69D130_3.0x4.0mm': 1.20,
    'TI_PCA9306_VSSOP-8_2.3x2.0mm_P0.5mm': 0.90,
    'TI_ADS1115_VSSOP-10_3x3mm_P0.5mm': 1.10,
    'TI_ADS1115_X2QFN-10_1.5x2mm': 0.40,
    'TI_LMP91000_WSON-14_4x4mm_P0.5mm_EP2.6x3.0mm': 0.80,
    'TI_TL331_SOT-23-5': 1.45,
    'TI_LMV321_SOT-23-5': 1.45,
    'TI_ADS1298_TQFP-64_10x10mm_P0.5mm': 1.20,
    'TI_ADS1298R_NFBGA-64_8x8mm_P0.8mm': 1.45,
    'TI_ADS1292R_TQFP-32_5x5mm_P0.5mm': 1.20,
    'ADI_MAX30009_WLP-25_2.03x2.03mm_Layout5x5_P0.4mm': 0.50,  # 21-100494 A max
    'ADI_MAX86176_WLP-36_2.728x2.708mm_Layout6x6_P0.4mm': 0.50,  # 21-100413 A max
}

C = {
    'black': (0.12, 0.12, 0.12), 'ic': (0.08, 0.08, 0.08), 'metal': (0.78, 0.78, 0.80), 'gold': (0.85, 0.70, 0.30),
    'beige': (0.90, 0.85, 0.72), 'white': (0.95, 0.95, 0.93), 'pcb': (0.10, 0.35, 0.20), 'lens': (0.85, 0.80, 0.45),
    'window': (0.30, 0.30, 0.45), 'ceramic': (0.92, 0.90, 0.85), 'dot': (0.85, 0.85, 0.85),
}

def style(name):
    n = name.lower()
    if 'mdbt50q' in n or 'we10' in n or 'an54lm' in n or 'an7002q' in n: return 'module'
    if 'usb-c' in n: return 'usbc'
    if 'pogo' in n: return 'pogo'
    if 'btb' in n or 'fpc' in n or 'molex' in n or 'xunpu' in n: return 'conn'
    if 'battery' in n or 'antenk' in n or 'abt28' in n: return 'battery'
    if 'tl3340' in n: return 'switch'
    if 'g11193' in n: return 'ceramic_window'
    if 'plcc' in n or 'sfh7013' in n or 'dblp' in n or 'apfa' in n: return 'led'
    if 'sfh7074' in n or 'oesip' in n or 'vcnl' in n or 'vemd' in n: return 'opto'
    return 'ic'

def parse(path):
    s = open(path).read()
    pts = []
    # Match graphics whose own layer is F.Fab (avoid courtyard→Fab bleed with re.S).
    for m in re.finditer(
            r'\((fp_line|fp_rect|fp_poly|fp_circle)\s*((?:\([^()]*(?:\([^()]*\)[^()]*)*\)\s*)+)\(layer "F\.Fab"\)',
            s):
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

def add_fpc_body(a, n_pins, y_half):
    """0.5 mm FPC housing from F.Fab / silk, not courtyard (was overlapping nearby C pads)."""
    x0, x1, y0, y1, H = -1.8, 1.8, -y_half, y_half, 1.0
    a.add(box(x0, y0, x1, y1, 0, H * 0.85), name='body', color=cq.Color(*C['beige']))
    a.add(box(x1 - 0.55, y0 + 0.25, x1 + 0.02, y1 - 0.25, H * 0.55, H),
          name='actuator', color=cq.Color(*C['black']))
    span = (n_pins - 1) * 0.5
    for i in range(n_pins):
        cy = span / 2 - i * 0.5
        a.add(box(0.5, cy - 0.1, 1.75, cy + 0.1, 0.02, 0.12),
              name='pin%d' % (i + 1), color=cq.Color(*C['metal']))

def add_cmt_body(a):
    """CUI CMT-0525 5x5x2.5 mm (F.Fab); previous STEP used the courtyard."""
    a.add(box(-2.5, -2.5, 2.5, 2.5, 0, 2.3), name='body', color=cq.Color(*C['black']))
    a.add(cq.Workplane('XY').circle(1.6).extrude(0.2).translate((0, 0, 2.3)),
          name='port', color=cq.Color(*C['metal']))

def add_battery_body(a):
    """BT25001 8x4 mm housing from F.Fab, not courtyard."""
    a.add(box(-4.0, -2.0, 4.0, 2.0, 0, 2.0), name='body', color=cq.Color(*C['beige']))
    a.add(box(-4.0, -2.0, -3.2, 2.0, 0.2, 2.0), name='latch', color=cq.Color(*C['black']))

def add_antenk_battery_body(a):
    """Antenk ABT28-03LCXD housing from F.Fab: 7.60 x 6.40 mm, H=3.0 mm.

    Contact springs peak at 4.18 mm. Footprint contact pads sit at KiCad
    y = +2.195, which is CadQuery y = -2.195 after the generator Y flip.
    """
    a.add(box(-3.8, -4.905, 3.8, 1.495, 0, 3.0), name='body', color=cq.Color(*C['black']))
    for i, x in enumerate((-2.5, 0.0, 2.5)):
        a.add(box(x - 0.45, -2.55, x + 0.45, -1.85, 3.0, 4.18),
              name='contact%d' % (i + 1), color=cq.Color(*C['gold']))
    # Pin 1 is the -X contact; keep the marker on the 3.0 mm housing top.
    a.add(cq.Workplane('XY').circle(0.22).extrude(0.02).translate((-3.36, -4.46, 3.0)),
          name='pin1', color=cq.Color(*C['dot']))

def add_km20_pack(a):
    """KM-20 pouch + 2.50 mm 3-pin plug. Body 30 x 22 x 5 mm is PROVISIONAL.

    Footprint Y grows south (plug at KiCad y = +11 .. +16.2). STEP models in
    this generator negate footprint Y, so the plug is built on CadQuery -Y.
    """
    pouch = (0.18, 0.20, 0.24)
    a.add(box(-15.0, -11.0, 15.0, 11.0, 0.0, 5.0), name='pouch', color=cq.Color(*pouch))
    a.add(box(-14.2, -10.2, 14.2, 10.2, 5.0, 5.15), name='label', color=cq.Color(0.75, 0.76, 0.78))
    # KiCad plug y = 11.0 .. 16.2 becomes CadQuery y = -16.2 .. -11.0.
    a.add(box(-3.8, -16.2, 3.8, -11.0, 0.6, 3.8), name='plug', color=cq.Color(*C['beige']))
    for i, x in enumerate((-2.5, 0.0, 2.5)):
        a.add(box(x - 0.45, -16.15, x + 0.45, -15.4, 1.3, 2.5),
              name='contact%d' % (i + 1), color=cq.Color(*C['gold']))
    a.add(box(-3.4, -16.05, -2.7, -15.55, 2.6, 3.3), name='pin1', color=cq.Color(0.85, 0.15, 0.12))

def add_magnetic_pogo_body(a):
    """Rev A J1: 2P magnetic pogo as four standing gold pins (2x2) in the silk box.
    Electrical tails on pads at x=±2, y=0. Pin grid 4.0 x 2.2 mm, centered, so the
    silk stays off R24. No housing — fabricated board shows outline + pins."""
    H = 4.2
    for i, x in enumerate((-2.0, 2.0)):
        a.add(cq.Workplane('XY').circle(0.4).extrude(2.0).translate((x, 0, -2.0)),
              name='tail%d' % i, color=cq.Color(*C['gold']))
    for i, (x, y) in enumerate(((-2.0, 0.95), (2.0, 0.95), (-2.0, -0.95), (2.0, -0.95))):
        a.add(cq.Workplane('XY').circle(0.48).extrude(H).translate((x, y, 0)),
              name='pin%d' % i, color=cq.Color(*C['gold']))


def emit_step(a, lib, name):
    out = os.path.join(ROOT, '3dmodels', lib + '.3dshapes', name + '.step')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    a.save(out, exportType='STEP')
    txt = open(out, encoding='utf-8', errors='replace').read()
    txt = re.sub(r"(FILE_NAME\('[^']*',)'[^']*'", r"\1'2026-01-01T00:00:00'", txt, count=1)
    open(out, 'w', encoding='utf-8', newline='\n').write(txt)
    return out

def hardcoded_models(only=None):
    """Footprints live on the PCB; still write silk-sized STEPs for those names."""
    outs = []
    def want(name):
        return not only or name in only
    for name, n_pins, y_half in (
        ('FPC_1x06_P0.5mm_FPC05006-42203', 6, 2.9),
        ('FPC_1x10_P0.5mm_FPC05010-42201', 10, 3.9),
    ):
        if not want(name):
            continue
        a = cq.Assembly(name=name)
        add_fpc_body(a, n_pins, y_half)
        outs.append(emit_step(a, 'KiCADLib_Connectors', name))
    if want('CUI_CMT-0525-75-SMT_5x5mm'):
        a = cq.Assembly(name='CUI_CMT-0525-75-SMT_5x5mm')
        add_cmt_body(a)
        outs.append(emit_step(a, 'KiCADLib_Opto_Audio', 'CUI_CMT-0525-75-SMT_5x5mm'))
    if want('Battery_BT25001-003_1x03'):
        a = cq.Assembly(name='Battery_BT25001-003_1x03')
        add_battery_body(a)
        outs.append(emit_step(a, 'KiCADLib_Connectors', 'Battery_BT25001-003_1x03'))
    if want('BatteryPack_KM-20'):
        a = cq.Assembly(name='BatteryPack_KM-20')
        add_km20_pack(a)
        outs.append(emit_step(a, 'KiCADLib_Connectors', 'BatteryPack_KM-20'))
    return outs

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
    if term is not None and st != 'pogo' and 'g11193' not in name.lower() and 'smc1550' not in name.lower() and 'fpc050' not in name.lower() and 'cmt-0525' not in name.lower() and 'bt25001' not in name.lower():
        a.add(term, name='terminals', color=cq.Color(*C['metal']))
    W, L = x1 - x0, y1 - y0
    if 'we10' in name.lower():
        # Celium WE10 form factor (product summary): 21 x 14 x 2.2 mm, black PCB,
        # metal shield, chip antenna + u.FL on the unshielded antenna end.
        # Hard-code body from product / F.Fab (14x21); do not use courtyard bleed from parse().
        # Footprint: antenna at KiCad y- → CadQuery +y after flip.
        x0, x1 = -7.0, 7.0
        y0, y1 = -10.5, 10.5  # cq: connector end -, antenna end +
        W, L = x1 - x0, y1 - y0
        pcb_h = 0.8
        a.add(box(x0, y0, x1, y1, 0, pcb_h), name='substrate', color=cq.Color(*C['black']))
        # Antenna keep-out ~6.5 mm (product photo ~1/3 of 21 mm length)
        ant_len = 6.5
        shield_y1 = y1 - ant_len
        a.add(box(x0 + 0.35, y0 + 0.35, x1 - 0.35, shield_y1, pcb_h, H),
              name='shield', color=cq.Color(*C['metal']))
        # Pin-1 dimple on shield (product photo: near connector / pad-1 corner)
        p1 = next((p for p in pads if p['num'] == '1'), None)
        if p1 is not None:
            dx = 1.2 if p1['x'] < 0 else -1.2
            a.add(cq.Workplane('XY').circle(0.35).extrude(0.05)
                  .translate((p1['x'] + dx, y0 + 1.4, H)),
                  name='shield_dimple', color=cq.Color(0.55, 0.55, 0.58))
        # Chip antenna (white ceramic) — antenna end, pad-1 side
        ant_w, ant_d, ant_h = 3.2, 1.6, 1.1
        ax = x0 + 1.0 + ant_w / 2
        ay = y1 - 1.2 - ant_d / 2
        a.add(cq.Workplane('XY').box(ant_w, ant_d, ant_h, centered=(True, True, False))
              .translate((ax, ay, pcb_h)),
              name='chip_antenna', color=cq.Color(*C['white']))
        a.add(cq.Workplane('XY').circle(0.25).extrude(0.02)
              .translate((ax - 0.6, ay, pcb_h + ant_h)),
              name='ant_mark', color=cq.Color(*C['gold']))
        # u.FL / IPEX (square base + barrel) — antenna end, center-right
        ufl_x = (x0 + x1) / 2 + 1.8
        ufl_y = y1 - 2.2
        a.add(cq.Workplane('XY').box(2.6, 2.6, 0.35, centered=(True, True, False))
              .translate((ufl_x, ufl_y, pcb_h)),
              name='ufl_base', color=cq.Color(0.2, 0.2, 0.2))
        a.add(cq.Workplane('XY').circle(1.0).extrude(0.9)
              .translate((ufl_x, ufl_y, pcb_h + 0.35)),
              name='ufl_barrel', color=cq.Color(*C['metal']))
        a.add(cq.Workplane('XY').circle(0.45).extrude(0.15)
              .translate((ufl_x, ufl_y, pcb_h + 1.25)),
              name='ufl_dielectric', color=cq.Color(*C['white']))
        # Small passives between shield and antenna (product photo)
        a.add(cq.Workplane('XY').box(0.6, 0.3, 0.25, centered=(True, True, False))
              .translate(((x0 + x1) / 2, shield_y1 + 0.8, pcb_h)),
              name='ant_passives', color=cq.Color(*C['beige']))
        # Castellated half-pads as gold edge fillets (visual only; copper stays on footprint)
        cast = None
        for i, p in enumerate(pads):
            px, py = p['x'], -p['y']
            r = min(p['w'], p['h']) * 0.35
            c = (cq.Workplane('XY').circle(r).extrude(pcb_h)
                 .translate((px, py, 0)))
            cast = c if cast is None else cast.union(c)
        if cast is not None:
            a.add(cast, name='castellations', color=cq.Color(*C['gold']))
    elif st == 'module':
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
        add_magnetic_pogo_body(a)
    elif st == 'switch':
        a.add(box(x0, y0, x1, y1, 0, H), name='body', color=cq.Color(*C['black']))
        a.add(box(x0 - 0.05, y0, x1 + 0.05, y0 + 0.4, 0, H + 0.05), name='bracket', color=cq.Color(*C['metal']))
        cx = (x0 + x1) / 2
        a.add(cq.Workplane('XZ').center(cx, H / 2).rect(1.2, 0.9).extrude(-0.9).translate((0, y1, 0)), name='actuator', color=cq.Color(*C['black']))
    elif 'fpc05006' in name.lower():
        add_fpc_body(a, n_pins=6, y_half=2.9)
    elif 'fpc05010' in name.lower():
        add_fpc_body(a, n_pins=10, y_half=3.9)
    elif 'cmt-0525' in name.lower():
        add_cmt_body(a)
    elif 'bt25001' in name.lower():
        add_battery_body(a)
    elif 'abt28' in name.lower() or 'antenk' in name.lower():
        add_antenk_battery_body(a)
    elif st == 'conn':
        a.add(box(x0, y0, x1, y1, 0, H), name='body', color=cq.Color(*C['beige']))
        if 'fpc' in name.lower() or 'molex' in name.lower():
            a.add(box(x0, y0, x1, y0 + min(W, L) * 0.35, H * 0.6, H + 0.05), name='actuator', color=cq.Color(*C['black']))
    elif st == 'battery':
        a.add(box(x0, y0, x1, y1, 0, H), name='body', color=cq.Color(*C['black']))
    elif 'g11193' in name.lower():
        # Hamamatsu G11193 series (drawing KIRDA0210EC): ceramic SMD 5.0 x 4.0,
        # resin window, φ0.3 active area (-03). Pin 1 = cathode at -X.
        x0, x1 = -2.5, 2.5
        y0, y1 = -2.0, 2.0
        cer_h, resin_h, H = 0.60, 0.90, 1.50
        term_w, term_l, term_t = 1.20, 1.80, 0.60
        a.add(box(x0, y0, x1, y1, 0, cer_h), name='ceramic', color=cq.Color(*C['ceramic']))
        # Resin window: 0.7 mm walls on the 4.0 mm axis → 3.0 opening (KIRDA0210EC)
        a.add(box(-1.5, -1.5, 1.5, 1.5, cer_h, cer_h + resin_h),
              name='resin', color=cq.Color(0.72, 0.78, 0.82))
        a.add(cq.Workplane('XY').circle(0.15).extrude(0.04)
              .translate((0, 0, cer_h + resin_h)),
              name='active', color=cq.Color(0.05, 0.05, 0.08))
        # Wrap terminals, 1.2 x 1.8 x 0.6, cathode at -X
        for i, sx in enumerate((-1, 1)):
            tx0 = (x0 if sx < 0 else x1 - term_w)
            a.add(box(tx0, -term_l / 2, tx0 + term_w, term_l / 2, 0, term_t),
                  name='term%d' % i, color=cq.Color(*C['gold']))
        a.add(cq.Workplane('XY').circle(0.18).extrude(0.03)
              .translate((x0 + 0.45, y0 + 0.45, cer_h)),
              name='cathode_dot', color=cq.Color(*C['dot']))
    elif 'smc1550' in name.lower():
        # SMC1550 1550 nm IR LED: 3.0 x 2.0 x 1.1 mm PLCC, silicone window,
        # cathode bar on pin-1 (left / -X). Land is larger; body uses datasheet.
        x0, x1 = -1.5, 1.5
        y0, y1 = -1.0, 1.0
        H = 1.10
        a.add(box(x0, y0, x1, y1, 0.05, H * 0.92), name='body', color=cq.Color(*C['white']))
        # End terminals (0.5 wide, ~1.5 long) sitting on the PCB
        for i, sx in enumerate((-1, 1)):
            tx0 = (x0 if sx < 0 else x1 - 0.50)
            a.add(box(tx0, -0.75, tx0 + 0.50, 0.75, 0, 0.12),
                  name='led_term%d' % i, color=cq.Color(*C['gold']))
        # Silicone resin 2.0 mm along length, inset on the 2.0 mm axis
        a.add(box(-1.0, -0.75, 1.0, 0.75, H * 0.92, H),
              name='silicone', color=cq.Color(0.85, 0.88, 0.90))
        # Cathode mark (black bar on the silicone, pin 1 / -X)
        a.add(box(-0.95, -0.70, -0.70, 0.70, H, H + 0.03),
              name='cathode_bar', color=cq.Color(0.08, 0.08, 0.08))
    elif st == 'led':
        a.add(box(x0, y0, x1, y1, 0, H * 0.85), name='body', color=cq.Color(*C['white']))
        r = min(W, L) * 0.35
        a.add(cq.Workplane('XY').circle(r).extrude(H * 0.15).translate(((x0 + x1) / 2, (y0 + y1) / 2, H * 0.85)), name='lens', color=cq.Color(*C['lens']))
    elif st == 'ceramic_window':
        a.add(box(x0, y0, x1, y1, 0, H * 0.9), name='body', color=cq.Color(*C['ceramic']))
        a.add(box(x0 + W * 0.25, y0 + L * 0.2, x1 - W * 0.25, y1 - L * 0.2, H * 0.9, H), name='window', color=cq.Color(*C['window']))
    elif 'sfh7074' in name.lower():
        # ams OSRAM BIOFY SFH 7074: 12.0 x 4.1 x 0.8 mm, black mold, optical
        # barrier, 3 photodiodes + green/red/IR LEDs (product / datasheet image).
        # Footprint: length along KiCad Y (±6), width along X (±2.05); pin 1 at +Y.
        # CadQuery Y is flipped, so pin-1 end is CQ y-.
        x0, x1 = -2.05, 2.05
        y0, y1 = -6.0, 6.0
        H = 0.8
        a.add(box(x0, y0, x1, y1, 0, H * 0.92), name='body', color=cq.Color(*C['black']))
        # Raised optical barrier across width, between PD bank and LED bank
        a.add(box(x0 + 0.15, -0.35, x1 - 0.15, 0.35, H * 0.92, H),
              name='barrier', color=cq.Color(0.06, 0.06, 0.06))
        # PD1 / PD2 (IR-cut, ~3.27 mm²) at pin-1 end — two large windows
        pd_w, pd_h = 1.55, 2.15
        a.add(box(-1.80, -5.55, -1.80 + pd_w, -5.55 + pd_h, H * 0.92, H),
              name='pd1', color=cq.Color(*C['window']))
        a.add(box(0.25, -5.55, 0.25 + pd_w, -5.55 + pd_h, H * 0.92, H),
              name='pd2', color=cq.Color(*C['window']))
        # PD3 (broadband) just before the barrier
        a.add(box(-1.55, -2.55, 1.55, -0.55, H * 0.92, H),
              name='pd3', color=cq.Color(0.22, 0.22, 0.38))
        # LED bank at the far end: green (phosphor), red, IR
        a.add(cq.Workplane('XY').circle(0.55).extrude(H * 0.08)
              .translate((-0.85, 2.2, H * 0.92)),
              name='led_green', color=cq.Color(*C['lens']))
        a.add(box(0.15, 1.55, 1.55, 2.85, H * 0.92, H),
              name='led_red', color=cq.Color(0.55, 0.12, 0.12))
        a.add(box(-1.55, 3.35, 0.05, 5.35, H * 0.92, H),
              name='led_ir', color=cq.Color(0.18, 0.10, 0.22))
        a.add(box(0.25, 3.35, 1.55, 5.35, H * 0.92, H),
              name='led_ir2', color=cq.Color(0.14, 0.14, 0.20))
        # Pin-1 chamfer mark (matches F.Fab)
        a.add(cq.Workplane('XY').circle(0.18).extrude(0.03)
              .translate((x0 + 0.45, y0 + 0.45, H)),
              name='pin1_sfh', color=cq.Color(*C['dot']))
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
    if p1 is not None and st not in ('pogo', 'usbc') and 'we10' not in name.lower() and 'sfh7074' not in name.lower() and 'g11193' not in name.lower() and 'smc1550' not in name.lower() and 'fpc050' not in name.lower() and 'cmt-0525' not in name.lower() and 'bt25001' not in name.lower() and 'abt28' not in name.lower() and 'antenk' not in name.lower():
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
            if name in VENDOR_STEPS:
                print('skip vendor STEP', name); continue
            if name not in HEIGHTS:
                if name != 'BatteryPack_KM-20':
                    print('no height for', name)
                continue
            print(build(name, os.path.join(ROOT, 'footprints', d, f))); n += 1
    for p in hardcoded_models(only or None):
        print(p); n += 1
    print('models:', n)

if __name__ == '__main__':
    main()
