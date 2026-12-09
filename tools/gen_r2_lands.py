#!/usr/bin/env python3
"""Generate footprint variants whose lands/drills follow the Rev A (customer R2) Allegro production layout
(WEARABLE_MB-V2-R2 / WEARABLE-SNR-V2_R2) instead of the stock KiCad IPC lands.

Run with KiCad's python (pcbnew), e.g.
    kc python3 tools/gen_r2_lands.py            (box wrapper)
    "C:/Program Files/KiCad/10.0/bin/python.exe" tools/gen_r2_lands.py
Stock libraries are read from $KICAD_FP_DIR (default: KICAD10_FOOTPRINT_DIR or the Flatpak path).
"""
import os, sys, pcbnew
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
FP = Path(os.environ.get('KICAD_FP_DIR') or os.environ.get('KICAD10_FOOTPRINT_DIR') or '/app/extensions/Library/footprints')
OUT = HERE / 'footprints'
_IO = pcbnew.PCB_IO_KICAD_SEXPR()
M = pcbnew.FromMM
V = pcbnew.VECTOR2I

def load(lib, name):
    return pcbnew.FootprintLoad(str(FP / f'{lib}.pretty'), name)

def save(libname, fp, name, descr, tags=None):
    fp.SetFPID(pcbnew.LIB_ID('', name))
    fp.SetLibDescription(descr)
    if tags: fp.SetKeywords(tags)
    fp.SetValue(name)
    _IO.FootprintSave(str(OUT / f'{libname}.pretty'), fp)
    postprocess(OUT / f'{libname}.pretty' / f'{name}.kicad_mod', fp)
    print('wrote', libname, name)

def pad(fp, num):
    return next(p for p in fp.Pads() if p.GetNumber() == str(num))

def blocks(text, head):
    """yield (start,end) of every top-level-in-footprint s-expression starting with head"""
    i = 0
    while True:
        i = text.find('\n\t(' + head, i)
        if i < 0: return
        j = i + 2; d = 0
        while True:
            c = text[j]
            if c == '(': d += 1
            elif c == ')':
                d -= 1
                if d == 0: break
            j += 1
        yield i, j + 1
        i = j

def pad_bbox(fp, margin):
    x0 = y0 = 1e9; x1 = y1 = -1e9
    for p in fp.Pads():
        b = p.GetBoundingBox()
        x0 = min(x0, pcbnew.ToMM(b.GetX())); y0 = min(y0, pcbnew.ToMM(b.GetY()))
        x1 = max(x1, pcbnew.ToMM(b.GetRight())); y1 = max(y1, pcbnew.ToMM(b.GetBottom()))
    return x0 - margin, y0 - margin, x1 + margin, y1 + margin

def courtyard(fp, margin=0.25):
    fp._cy = pad_bbox(fp, margin)

def strip_silk(fp):
    fp._strip = True

def postprocess(path, fp):
    t = Path(path).read_text()
    rm = []
    for i, j in blocks(t, 'fp_'):
        blk = t[i:j]
        if getattr(fp, '_cy', None) and '"F.CrtYd"' in blk: rm.append((i, j))
        elif getattr(fp, '_strip', False) and '"F.SilkS"' in blk and ('fp_line' in blk[:12] or 'fp_arc' in blk[:12] or 'fp_circle' in blk[:14] or 'fp_rect' in blk[:12]): rm.append((i, j))
    for i, j in sorted(rm, reverse=True): t = t[:i] + t[j:]
    if getattr(fp, '_cy', None):
        x0, y0, x1, y1 = fp._cy
        cy = ('\n\t(fp_rect\n\t\t(start %.3f %.3f)\n\t\t(end %.3f %.3f)\n\t\t(stroke\n\t\t\t(width 0.05)\n\t\t\t(type solid)\n\t\t)\n\t\t(fill no)\n\t\t(layer "F.CrtYd")\n\t)' % (x0, y0, x1, y1))
        k = t.index('\n\t(pad ')
        t = t[:k] + cy + t[k:]
    Path(path).write_text(t)

def two_pad(lib, stock, name, pitch, w, h, descr, shapeargs=None):
    fp = load(lib, stock)
    for n, s in (('1', -1), ('2', 1)):
        p = pad(fp, n); p.SetPosition(V(M(s * pitch / 2), 0)); p.SetSize(V(M(w), M(h)))
    strip_silk(fp); courtyard(fp)
    save('KiCADLib_Passives', fp, name, descr, 'Rev A Allegro land')

# --- passives with the Rev A land -------------------------------------------------------------
two_pad('Capacitor_SMD', 'C_0805_2012Metric', 'C_0805_2012Metric_R2land', 2.2047, 1.4986, 1.0998,
        'Capacitor 0805, Rev A production land 1.4986 (along pitch) x 1.0998 mm @ 2.2047 mm (stock IPC land is 1.0x1.45 @ 1.9)')
two_pad('Capacitor_SMD', 'C_0603_1608Metric', 'C_0603_1608Metric_R2land', 1.6, 0.9982, 1.1989,
        'Capacitor 0603, Rev A production land 0.9982x1.1989 mm @ 1.6 mm')
two_pad('Capacitor_SMD', 'C_0402_1005Metric', 'C_0402_1005Metric_R2land', 1.0, 0.6096, 0.6096,
        'Capacitor 0402, Rev A production land 0.6096 mm square @ 1.0 mm')
two_pad('Resistor_SMD', 'R_0402_1005Metric', 'R_0402_1005Metric_NTC_R2land', 0.914, 0.635, 0.635,
        'NTC thermistor 0402, Rev A production land 0.635 mm square @ 0.914 mm')

fp = load('TestPoint', 'TestPoint_Pad_1.0x1.0mm')
p = pad(fp, 1); p.SetSize(V(M(1.2), M(1.2)))
courtyard(fp, 0.25)
save('KiCADLib_Passives', fp, 'TestPoint_Pad_1.2x1.2mm', 'SMD test point 1.2x1.2 mm square pad (Rev A production land)', 'test point')

# --- SOT-363 / SC-70-6 with the Rev A land ----------------------------------------------------
fp = load('Package_TO_SOT_SMD', 'SOT-363_SC-70-6')
for n, (x, y) in {'1': (-1, -1), '2': (-1, 0), '3': (-1, 1), '4': (1, 1), '5': (1, 0), '6': (1, -1)}.items():
    p = pad(fp, n); p.SetPosition(V(M(x * 1.0998), M(y * 0.65))); p.SetSize(V(M(0.8992), M(0.3988)))
courtyard(fp, 0.25)
strip_silk(fp)
save('KiCADLib_Modules', fp, 'SOT-363_SC-70-6_R2land',
     'SC-70-6 (OPA358 DCK) with the Rev A production land 0.8992x0.3988 mm, rows 2.1996 mm apart', 'SC70 SOT-363 Rev A land')

# --- pin headers: hole / pad as drawn on Rev A -----------------------------------------------------
def header(stock, name, drill, w, h, shape, descr, sq_first=True):
    fp = load('Connector_PinHeader_2.54mm' if '2.54' in stock else 'Connector_PinHeader_1.27mm', stock)
    for p in fp.Pads():
        p.SetDrillSize(V(M(drill), M(drill))); p.SetSize(V(M(w), M(h))); p.SetShape(shape)
    save('KiCADLib_Connectors', fp, name, descr, 'pin header Rev A')

header('PinHeader_1x02_P2.54mm_Vertical', 'PinHeader_1x02_P2.54mm_Vertical_D1.016', 1.016, 2.032, 2.032, pcbnew.PAD_SHAPE_CIRCLE,
       '2.54 mm 1x02 header with the Rev A hole (40 mil) and pad (2.032 mm); pad 1 square')
fp = pcbnew.FootprintLoad(str(OUT / 'KiCADLib_Connectors.pretty'), 'PinHeader_1x02_P2.54mm_Vertical_D1.016')
pad(fp, 1).SetShape(pcbnew.PAD_SHAPE_RECT)
_IO.FootprintSave(str(OUT / 'KiCADLib_Connectors.pretty'), fp)
for n in (2, 4):
    header(f'PinHeader_1x0{n}_P1.27mm_Vertical', f'PinHeader_1x0{n}_P1.27mm_Vertical_D0.7', 0.7, 1.4, 1.0, pcbnew.PAD_SHAPE_OVAL,
           f'1.27 mm 1x0{n} header with the Rev A hole 0.7 mm and 1.4x1.0 mm oval pads')
