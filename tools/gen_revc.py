#!/usr/bin/env python3
"""Generate the NiSense rev-c symbols and footprints.

Pad coordinates for the Raytac modules are read from the official Altium
PcbLib files and checked against the dimensioned solder-pad drawings.
Other lands are transcribed from the manufacturer package or land drawing
cited in each footprint description.

A normal run replaces the generator-owned symbols and leaves every other
symbol in those libraries unchanged, so the script can be re-run. Pass
--append to keep the old append-only behaviour, which stops if a generated
symbol name is already present.
"""
import math
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

AN54_PCBLIB = (
    "/tmp/revc-rar/an54/AN54LM-20 Footprint_Design Guide-261104/"
    "Footprint (nRF54LM20)_AN54LM/AN54LM-20 Altium Library/AN54LM-20_PCB-261102.PcbLib"
)
AN7002_PCBLIB = (
    "/tmp/revc-rar/an7002/AN7002Q Footprint_Design Guide-250722/"
    "Footprint (nRF7002)_AN7002Q/AN7002Q Altium Library/AN7002Q_PCBLIB_241119v3.PcbLib"
)
AN54_STEP = (
    "/tmp/revc-rar/an54/AN54LM-20 Footprint_Design Guide-261104/"
    "2D & 3D Drawing/AN54LM-20A_20B/01-1-AN54LM-20-20261104.stp"
)
AN7002_STEP = (
    "/tmp/revc-rar/an7002/AN7002Q Footprint_Design Guide-250722/"
    "2D & 3D Drawing/AN7002Q/01-2-AN7002Q-20250115.stp"
)


def font(size=1.0, thick=0.15):
    return (
        "\t\t\t(effects\n"
        "\t\t\t\t(font\n"
        "\t\t\t\t\t(size %s %s)\n"
        "\t\t\t\t\t(thickness %s)\n"
        "\t\t\t\t)\n"
        "\t\t\t)\n" % (size, size, thick)
    )


def prop(name, value, x, y, layer, hide=False):
    hide_s = "\t\t(hide yes)\n" if hide else ""
    return (
        '\t(property "%s" "%s"\n'
        "\t\t(at %s %s 0)\n"
        '\t\t(layer "%s")\n'
        "%s"
        "%s"
        "\t)\n" % (name, value.replace('"', "'"), x, y, layer, hide_s, font())
    )


def fp_line(x1, y1, x2, y2, layer, width):
    return (
        "\t(fp_line\n"
        "\t\t(start %s %s)\n"
        "\t\t(end %s %s)\n"
        "\t\t(stroke\n"
        "\t\t\t(width %s)\n"
        "\t\t\t(type solid)\n"
        "\t\t)\n"
        '\t\t(layer "%s")\n'
        "\t)\n" % (x1, y1, x2, y2, width, layer)
    )


def fp_rect(x1, y1, x2, y2, layer, width, fill=False):
    return (
        "\t(fp_rect\n"
        "\t\t(start %s %s)\n"
        "\t\t(end %s %s)\n"
        "\t\t(stroke\n"
        "\t\t\t(width %s)\n"
        "\t\t\t(type solid)\n"
        "\t\t)\n"
        "\t\t(fill %s)\n"
        '\t\t(layer "%s")\n'
        "\t)\n" % (x1, y1, x2, y2, width, "yes" if fill else "no", layer)
    )


def fp_circle(cx, cy, r, layer, width):
    return (
        "\t(fp_circle\n"
        "\t\t(center %s %s)\n"
        "\t\t(end %s %s)\n"
        "\t\t(stroke\n"
        "\t\t\t(width %s)\n"
        "\t\t\t(type solid)\n"
        "\t\t)\n"
        "\t\t(fill no)\n"
        '\t\t(layer "%s")\n'
        "\t)\n" % (cx, cy, cx + r, cy, width, layer)
    )


def fp_text(text, x, y, layer, size=0.6):
    return (
        '\t(fp_text user "%s"\n'
        "\t\t(at %s %s 0)\n"
        '\t\t(layer "%s")\n'
        "\t\t(effects\n"
        "\t\t\t(font\n"
        "\t\t\t\t(size %s %s)\n"
        "\t\t\t\t(thickness 0.1)\n"
        "\t\t\t)\n"
        "\t\t)\n"
        "\t)\n" % (text, x, y, layer, size, size)
    )


def pad(num, x, y, w, h, layers='"F.Cu" "F.Mask" "F.Paste"', shape="rect", drill=None, rot=0):
    drill_s = "\t\t(drill %s)\n" % drill if drill else ""
    rot_s = " %s" % rot if rot else ""
    return (
        '\t(pad "%s" %s %s\n'
        "\t\t(at %s %s%s)\n"
        "\t\t(size %s %s)\n"
        "%s"
        "\t\t(layers %s)\n"
        "\t)\n"
        % (
            num,
            "np_thru_hole" if drill and not num else ("thru_hole" if drill else "smd"),
            "circle" if drill and shape == "circle" else shape,
            rnd(x),
            rnd(y),
            rot_s,
            rnd(w),
            rnd(h),
            drill_s,
            layers,
        )
    )


def rnd(v):
    return ("%.4f" % float(v)).rstrip("0").rstrip(".")


def model(lib, name, rotate=(0, 0, 0), offset=(0, 0, 0)):
    return (
        '\t(model "../../3dmodels/%s.3dshapes/%s.step"\n'
        "\t\t(offset\n"
        "\t\t\t(xyz %s %s %s)\n"
        "\t\t)\n"
        "\t\t(scale\n"
        "\t\t\t(xyz 1 1 1)\n"
        "\t\t)\n"
        "\t\t(rotate\n"
        "\t\t\t(xyz %s %s %s)\n"
        "\t\t)\n"
        "\t)\n" % (lib, name, offset[0], offset[1], offset[2], rotate[0], rotate[1], rotate[2])
    )


def pad_keepout_boxes(pads, grow=0.10):
    """Axis-aligned copper boxes used to keep silkscreen off pads."""
    boxes = []
    for ptxt in pads:
        at = re.search(r"\(at ([-\d.]+) ([-\d.]+)", ptxt)
        sz = re.search(r"\(size ([-\d.]+) ([-\d.]+)", ptxt)
        if not at or not sz:
            continue
        x, y = float(at.group(1)), float(at.group(2))
        if " custom" in ptxt:
            cen = re.search(r"\(center ([-\d.]+) ([-\d.]+)\)", ptxt)
            end = re.search(r"\(end ([-\d.]+) ([-\d.]+)\)", ptxt)
            wid = re.search(r"\(width ([-\d.]+)\)", ptxt)
            if cen and end and wid:
                cx = x + float(cen.group(1))
                cy = y + float(cen.group(2))
                radius = ((float(end.group(1)) - float(cen.group(1))) ** 2 + (float(end.group(2)) - float(cen.group(2))) ** 2) ** 0.5
                radius += float(wid.group(1)) / 2
                boxes.append((cx - radius - grow, cy - radius - grow, cx + radius + grow, cy + radius + grow))
                continue
        w, h = float(sz.group(1)), float(sz.group(2))
        boxes.append((x - w / 2 - grow, y - h / 2 - grow, x + w / 2 + grow, y + h / 2 + grow))
    return boxes


def _subtract_span(a, b, cuts):
    segs = [(min(a, b), max(a, b))]
    for c0, c1 in cuts:
        nxt = []
        for s0, s1 in segs:
            if c1 <= s0 or c0 >= s1:
                nxt.append((s0, s1))
                continue
            if c0 > s0:
                nxt.append((s0, c0))
            if c1 < s1:
                nxt.append((c1, s1))
        segs = nxt
    if a <= b:
        return segs
    return [(s1, s0) for s0, s1 in segs]


def silk_outline(hx, hy, pads):
    """Body silk broken wherever a pad opening would cover the stroke."""
    boxes = pad_keepout_boxes(pads)
    x0, y0, x1, y1 = -hx - 0.11, -hy - 0.11, hx + 0.11, hy + 0.11
    lines = []
    for y, xa, xb in ((y0, x0, x1), (y1, x0, x1)):
        cuts = [(b[0], b[2]) for b in boxes if b[1] <= y <= b[3]]
        for a, b in _subtract_span(xa, xb, cuts):
            if abs(b - a) >= 0.2:
                lines.append(fp_line(a, y, b, y, "F.SilkS", 0.12))
    for x, ya, yb in ((x0, y0, y1), (x1, y0, y1)):
        cuts = [(b[1], b[3]) for b in boxes if b[0] <= x <= b[2]]
        for a, b in _subtract_span(ya, yb, cuts):
            if abs(b - a) >= 0.2:
                lines.append(fp_line(x, a, x, b, "F.SilkS", 0.12))
    return "".join(lines)


def pin1_dot(hx, hy, pads, pin1):
    boxes = pad_keepout_boxes(pads, grow=0.16)
    cx = (hx + 0.35) if pin1 == "tr" else -(hx + 0.35)
    cy = -hy - 0.15
    for _ in range(12):
        hit = any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3] for b in boxes)
        if not hit:
            break
        cy -= 0.15
    return fp_circle(cx, cy, 0.08, "F.SilkS", 0.12)


def keepout_zone(name, x0, y0, x1, y1, layers, block_copper):
    layer_s = " ".join('"%s"' % layer for layer in layers)
    rule = "not_allowed" if block_copper else "allowed"
    return (
        "\t(zone\n"
        "\t\t(net 0)\n"
        '\t\t(net_name "")\n'
        "\t\t(layers %s)\n"
        '\t\t(name "%s")\n'
        "\t\t(hatch edge 0.5)\n"
        "\t\t(connect_pads\n"
        "\t\t\t(clearance 0)\n"
        "\t\t)\n"
        "\t\t(min_thickness 0.25)\n"
        "\t\t(keepout\n"
        "\t\t\t(tracks %s)\n"
        "\t\t\t(vias %s)\n"
        "\t\t\t(pads %s)\n"
        "\t\t\t(copperpour not_allowed)\n"
        "\t\t\t(footprints allowed)\n"
        "\t\t)\n"
        "\t\t(fill\n"
        "\t\t\t(thermal_gap 0.5)\n"
        "\t\t\t(thermal_bridge_width 0.5)\n"
        "\t\t)\n"
        "\t\t(polygon\n"
        "\t\t\t(pts\n"
        "\t\t\t\t(xy %s %s) (xy %s %s) (xy %s %s) (xy %s %s)\n"
        "\t\t\t)\n"
        "\t\t)\n"
        "\t)\n"
        % (
            layer_s,
            name,
            rule,
            rule,
            rule,
            rnd(x0),
            rnd(y0),
            rnd(x1),
            rnd(y0),
            rnd(x1),
            rnd(y1),
            rnd(x0),
            rnd(y1),
        )
    )


def write_fp(lib, name, descr, tags, pads, body, silk_extra="", model_rotate=(0, 0, 0), ref_y=None, pin1="tl", model_offset=(0, 0, 0), zones=""):
    hx, hy = body
    cy = hy + 0.6
    if ref_y is None:
        ref_y = -(hy + 0.55)
    out = []
    out.append('(footprint "%s"\n' % name)
    out.append("\t(version 20241229)\n")
    out.append('\t(generator "kicadlib_gen")\n')
    out.append('\t(generator_version "1.0")\n')
    out.append('\t(layer "F.Cu")\n')
    out.append('\t(descr "%s")\n' % descr.replace('"', "'"))
    out.append('\t(tags "%s")\n' % tags)
    out.append(prop("Reference", "REF**", 0, ref_y, "F.SilkS"))
    out.append(prop("Value", name, 0, hy + 0.55, "F.Fab"))
    out.append(prop("Datasheet", "", 0, 0, "F.Fab", hide=True))
    out.append(prop("Description", descr, 0, 0, "F.Fab", hide=True))
    out.append("\t(attr smd)\n")
    # courtyard: body plus 0.25 mm, expanded when a land pad extends past that box
    cx0, cy0, cx1, cy1 = -(hx + 0.25), -(hy + 0.25), hx + 0.25, hy + 0.25
    for ptxt in pads:
        at = re.search(r"\(at ([-\d.]+) ([-\d.]+)", ptxt)
        sz = re.search(r"\(size ([-\d.]+) ([-\d.]+)", ptxt)
        if not at or not sz:
            continue
        px, py = float(at.group(1)), float(at.group(2))
        pw, ph = float(sz.group(1)), float(sz.group(2))
        cx0 = min(cx0, px - pw / 2 - 0.25)
        cy0 = min(cy0, py - ph / 2 - 0.25)
        cx1 = max(cx1, px + pw / 2 + 0.25)
        cy1 = max(cy1, py + ph / 2 + 0.25)
    # Style guide: courtyard on the 0.01 mm grid. Round outward so clearance stays >= 0.25 mm.
    cx0 = math.floor(cx0 / 0.01 + 1e-8) * 0.01
    cy0 = math.floor(cy0 / 0.01 + 1e-8) * 0.01
    cx1 = math.ceil(cx1 / 0.01 - 1e-8) * 0.01
    cy1 = math.ceil(cy1 / 0.01 - 1e-8) * 0.01
    out.append(fp_rect(cx0, cy0, cx1, cy1, "F.CrtYd", 0.05))
    # fab body with pin-1 chamfer. Default is top-left; IM69D130 pin 1 is top-right in top view.
    c = min(0.4, hx * 0.25, hy * 0.25)
    if pin1 == "tr":
        out.append(fp_line(-hx, -hy, -hx, hy, "F.Fab", 0.1))
        out.append(fp_line(-hx, hy, hx, hy, "F.Fab", 0.1))
        out.append(fp_line(hx, hy, hx, -hy + c, "F.Fab", 0.1))
        out.append(fp_line(hx, -hy + c, hx - c, -hy, "F.Fab", 0.1))
        out.append(fp_line(hx - c, -hy, -hx, -hy, "F.Fab", 0.1))
    else:
        out.append(fp_line(-hx, -hy + c, -hx, hy, "F.Fab", 0.1))
        out.append(fp_line(-hx, hy, hx, hy, "F.Fab", 0.1))
        out.append(fp_line(hx, hy, hx, -hy, "F.Fab", 0.1))
        out.append(fp_line(hx, -hy, -hx + c, -hy, "F.Fab", 0.1))
        out.append(fp_line(-hx + c, -hy, -hx, -hy + c, "F.Fab", 0.1))
    out.append(fp_text("${REFERENCE}", 0, 0, "F.Fab", 0.5 if min(hx, hy) < 1.6 else 0.8))
    # silk outline, broken so the stroke never covers a pad
    out.append(silk_outline(hx, hy, pads))
    out.append(pin1_dot(hx, hy, pads, pin1))
    out.append(silk_extra)
    out.extend(pads)
    out.append(zones)
    out.append("\t(embedded_fonts no)\n")
    out.append(model(lib, name, model_rotate, model_offset))
    out.append(")\n")
    path = os.path.join(ROOT, "footprints", lib + ".pretty", name + ".kicad_mod")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(out))
    return path


def altium_pads(path, fp_name, x_shift, y_shift):
    from altium_monkey import AltiumPcbLib

    lib = AltiumPcbLib.from_file(path)
    fp = [f for f in lib.footprints if f.name == fp_name][0]
    rows = []
    for p in fp.pads:
        w = p.width_mils * 0.0254
        h = (p.height / 10000.0) * 0.0254
        rot = float(p.rotation) % 180
        if abs(rot - 90) < 1:
            w, h = h, w
        x = p.x_mils * 0.0254
        y = p.y_mils * 0.0254
        # Altium Y increases toward the antenna / top of the module drawing.
        # KiCad Y increases downward, origin at the module centre.
        rows.append((str(p.designator), x, -(y + y_shift), w, h))
    rows.sort(key=lambda r: int(r[0]))
    return rows


def raytac_footprints():
    an54 = altium_pads(AN54_PCBLIB, "AN54LM-20_P20", 0, 6.65)
    assert len(an54) == 93, len(an54)
    # Datasheet page 11: pad 90 centre is at drawing (0.50, 12.86) from the bottom-left.
    p90 = an54[89]
    assert abs(p90[1] - (0.50 - 4.95)) < 0.02, p90
    assert abs(p90[2] - (-(12.86 - 6.65))) < 0.02, p90
    p29 = an54[28]
    assert abs(p29[2] - 6.15) < 0.02, p29  # drawing Y 0.50, KiCad Y = -(0.50-6.65)
    pads = [pad(n, x, y, w, h) for n, x, y, w, h in an54]
    # Antenna / no-ground: 9.9 x 3.3 antenna area, no-ground pad 8.4 x 3.3 at the top.
    silk = ""
    silk += fp_rect(-4.2, -6.65, 4.2, -6.65 + 3.3, "Cmts.User", 0.1)
    silk += fp_text("NO GROUND 8.4x3.3 / ANTENNA 9.9x3.3", 0, -5.0, "Cmts.User", 0.5)
    silk += fp_text("ANTENNA END", 0, -7.15, "F.SilkS", 0.6)
    # Spec section 2.3: no metal or copper on the no-ground area, every layer.
    zones = keepout_zone(
        "AN54LM-20A no copper",
        -4.2,
        -6.65,
        4.2,
        -6.65 + 3.3,
        ("*.Cu",),
        True,
    )
    write_fp(
        "KiCADLib_Modules",
        "Raytac_AN54LM-20A_9.9x13.3mm",
        "Raytac AN54LM-20A nRF54LM20A chip-antenna module 9.9x13.3x2.0 mm, 93 pads. "
        "Pad centres and sizes from the official Raytac Altium library AN54LM-20_PCB-261102, "
        "cross-checked against AN54LM-20A/B specification Ver 0.7 section 2.2 and the page 11 "
        "solder-pad drawing (0.5x0.3 mm pads, two 0.5x0.5 mm corner pads). "
        "No copper on any layer in the 8.4x3.3 mm no-ground area at the antenna end.",
        "Raytac AN54LM-20A nRF54LM20A BLE module",
        pads,
        (4.95, 6.65),
        silk,
        model_rotate=(90, 0, 0),
        model_offset=(0, 0, 0.81),
        ref_y=-7.6,
        zones=zones,
    )

    an7 = altium_pads(AN7002_PCBLIB, "AN7002Q", 0, 8.55)
    assert len(an7) == 31, len(an7)
    # Drawing page 9: pad 1 centre (0.60, 12.35), pad 5 (0.55, 0.50), pad 12 (10.20, 1.55).
    def kxy(xd, yd):
        return xd - 5.4, -(yd - 8.55)

    for num, xd, yd in (("1", 0.60, 12.35), ("5", 0.55, 0.50), ("11", 10.25, 0.50), ("12", 10.20, 1.55), ("28", 10.20, 16.55)):
        row = an7[int(num) - 1]
        kx, ky = kxy(xd, yd)
        assert abs(row[1] - kx) < 0.02 and abs(row[2] - ky) < 0.02, (num, row, kx, ky)
    pads = [pad(n, x, y, w, h) for n, x, y, w, h in an7]
    silk = ""
    # No-ground pad 8.0 x 4.45, centred, at the antenna end (top).
    silk += fp_rect(-4.0, -8.55, 4.0, -8.55 + 4.45, "Cmts.User", 0.1)
    # Top-layer no-ground boxes from the page 8 drawing, origin converted to module centre.
    # Left box: 1.3 from left, 0.9 x 1.1, top 2.9 from bottom.
    # Right box: 2.5 from right, 0.9 x 1.1, top 2.7 from bottom.
    def box_from_bl(x0, y0, x1, y1):
        return fp_rect(x0 - 5.4, -(y1 - 8.55), x1 - 5.4, -(y0 - 8.55), "Cmts.User", 0.1)

    silk += box_from_bl(1.3, 1.8, 2.2, 2.9)
    silk += box_from_bl(10.8 - 2.5 - 0.9, 1.6, 10.8 - 2.5, 2.7)
    silk += fp_text("NO GROUND / ANTENNA KEEP-OUT", 0, -6.4, "Cmts.User", 0.5)
    silk += fp_text("ANTENNA END", 0, -9.05, "F.SilkS", 0.6)
    # Page 8: 8.0 x 4.45 No Ground Pad, plus two Top Layer No Ground Pad boxes.
    # Section 2.3 forbids a ground pad in the no-ground area; copper pour is blocked, tracks stay allowed.
    zones = keepout_zone(
        "AN7002Q no ground pad",
        -4.0,
        -8.55,
        4.0,
        -8.55 + 4.45,
        ("*.Cu",),
        False,
    )
    zones += keepout_zone(
        "AN7002Q top no ground left",
        1.3 - 5.4,
        -(2.9 - 8.55),
        2.2 - 5.4,
        -(1.8 - 8.55),
        ("F.Cu",),
        False,
    )
    zones += keepout_zone(
        "AN7002Q top no ground right",
        (10.8 - 2.5 - 0.9) - 5.4,
        -(2.7 - 8.55),
        (10.8 - 2.5) - 5.4,
        -(1.6 - 8.55),
        ("F.Cu",),
        False,
    )
    write_fp(
        "KiCADLib_Modules",
        "Raytac_AN7002Q_10.8x17.1mm",
        "Raytac AN7002Q nRF7002 chip-antenna Wi-Fi 6 module 10.8x17.1x2.1 mm, 31 pads 0.5x0.4 mm. "
        "Pad centres from the official Raytac Altium library AN7002Q_PCBLIB_241119v3, "
        "cross-checked against AN7002Q specification Ver 1.2 page 9 (X 0.55/0.60 and 10.20/10.25, "
        "Y values including 0.50, 1.55, 12.35 and 16.55). "
        "Antenna keep-out: no ground in the 8.0x4.45 mm area, plus the two top-layer no-ground boxes.",
        "Raytac AN7002Q nRF7002 Wi-Fi module",
        pads,
        (5.4, 8.55),
        silk,
        model_rotate=(90, 0, 0),
        model_offset=(0, 0, 0.81),
        ref_y=-9.5,
        zones=zones,
    )


def dual_row(n_left, pitch, x, y0, pw, ph):
    """Pins 1..n_left down the left side, then up the right side. y0 is pin-1 Y."""
    pads = []
    for i in range(n_left):
        pads.append((str(i + 1), -x, y0 + i * pitch, pw, ph))
    for i in range(n_left):
        pads.append((str(2 * n_left - i), x, y0 + i * pitch, pw, ph))
    return pads


def make_simple(lib, name, descr, tags, body, pad_rows, extra_pads=None, silk=""):
    pads = [pad(n, x, y, w, h) for n, x, y, w, h in pad_rows]
    if extra_pads:
        pads.extend(extra_pads)
    write_fp(lib, name, descr, tags, pads, body, silk)


def ic_footprints():
    # LIS2DW12 LGA-12L. Bottom view (figure 18): 4 pads on top and bottom, 2 on each side,
    # pin 1 chamfer at the top-right. Figure 2 bottom view top row is 10, 11, 12, 1.
    # Top view mirrors X, so pin 1 is top-left and the top row is 1, 12, 11, 10.
    # Package pad 0.275 x 0.25, pitch 0.5, 0.125 ref from the package edge to the pad.
    # Land = package pad + 0.1 mm (TN0018 figure 13). Centres stay on the package pads.
    oc = 0.75
    rows = [
        ("1", -0.75, -oc, 0.375, 0.35),
        ("12", -0.25, -oc, 0.375, 0.35),
        ("11", 0.25, -oc, 0.375, 0.35),
        ("10", 0.75, -oc, 0.375, 0.35),
        ("2", -oc, -0.25, 0.35, 0.375),
        ("3", -oc, 0.25, 0.35, 0.375),
        ("4", -0.75, oc, 0.375, 0.35),
        ("5", -0.25, oc, 0.375, 0.35),
        ("6", 0.25, oc, 0.375, 0.35),
        ("7", 0.75, oc, 0.375, 0.35),
        ("9", oc, -0.25, 0.35, 0.375),
        ("8", oc, 0.25, 0.35, 0.375),
    ]
    make_simple(
        "KiCADLib_Sensors",
        "ST_LIS2DW12_LGA-12_2x2mm_P0.5mm",
        "ST LIS2DW12 LGA-12L 2.0x2.0x0.7 mm. Bottom-view package figure 18 has four pads on the "
        "top and bottom edges and two pads on each side, pin 1 at the top-right of the bottom view. "
        "Top view therefore places pin 1 at the top-left. Package pads 0.275x0.25 mm on 0.5 mm pitch, "
        "0.125 mm from the package edge. Land enlarged by 0.1 mm per ST TN0018 figure 13.",
        "ST LIS2DW12 LGA-12 accelerometer",
        (1.0, 1.0),
        rows,
    )

    # LPS22HH HLGA-10L bottom view (figure 26): top 8,9,10; right 1,2,3; bottom pin 4; left 7,6,5.
    # Pin 1 is the chamfered top-right pad. Top view mirrors X: pin 1 top-left.
    # Package pads 0.25 x 0.275, pitch 0.5, 0.1 mm from the package edge.
    # Land +0.1 mm per TN0018. Package pad centre is 0.7625 mm from the body centre.
    oc = 0.7625
    rows = [
        ("10", -0.5, -oc, 0.25, 0.275),
        ("9", 0.0, -oc, 0.25, 0.275),
        ("8", 0.5, -oc, 0.25, 0.275),
        ("1", -oc, -0.5, 0.275, 0.25),
        ("2", -oc, 0.0, 0.275, 0.25),
        ("3", -oc, 0.5, 0.275, 0.25),
        ("4", 0.0, oc, 0.25, 0.275),
        ("7", oc, -0.5, 0.275, 0.25),
        ("6", oc, 0.0, 0.275, 0.25),
        ("5", oc, 0.5, 0.275, 0.25),
    ]
    make_simple(
        "KiCADLib_Sensors",
        "ST_LPS22HH_HLGA-10_2x2mm_P0.5mm",
        "ST LPS22HH HLGA-10L 2.0x2.0x0.8 mm max. Bottom-view figure 26: pin 1 top-right, "
        "top pads 8/9/10, right pads 1/2/3, bottom pad 4, left pads 7/6/5. Top view mirrors X so "
        "pin 1 is top-left. Package pads 0.25x0.275 mm, pitch 0.5 mm, 0.1 mm from the package edge. "
        "Corner pad spacing is under 200 um, so the land uses the package pad size per ST TN0018 figure 13.",
        "ST LPS22HH HLGA-10 pressure sensor",
        (1.0, 1.0),
        rows,
    )

    # HDC2080 DMB0006A land: pads 0.6 x 0.4, pitch 1.00, row span 2.8, EP 1.5 x 2.4.
    # The 0.95 mm dimension locates the thermal vias, not the signal-pad pitch.
    # Stencil page: two paste windows 1.38 x 1.06, centres 0.63 mm from the pad centreline.
    rows = [
        ("1", -1.4, -1.0, 0.6, 0.4),
        ("2", -1.4, 0.0, 0.6, 0.4),
        ("3", -1.4, 1.0, 0.6, 0.4),
        ("4", 1.4, 1.0, 0.6, 0.4),
        ("5", 1.4, 0.0, 0.6, 0.4),
        ("6", 1.4, -1.0, 0.6, 0.4),
    ]
    extra = [
        pad("7", 0, 0, 1.5, 2.4, layers='"F.Cu" "F.Mask"'),
        pad("7", 0, -0.63, 1.38, 1.06, layers='"F.Paste"'),
        pad("7", 0, 0.63, 1.38, 1.06, layers='"F.Paste"'),
    ]
    make_simple(
        "KiCADLib_Sensors",
        "TI_HDC2080_WSON-6_3x3mm_P1.00mm_EP1.5x2.4mm",
        "TI HDC2080 WSON-6 DMB 3x3 mm. Land from datasheet DMB0006A example board layout: "
        "pads 0.60x0.40 mm, pitch 1.00 mm, row span 2.8 mm, thermal pad 1.5x2.4 mm. "
        "Stencil windows on pad 7 are 1.38x1.06 mm, centred 0.63 mm from the centreline. "
        "Datasheet section 11.2: the board thermal pad must not be connected to GND.",
        "TI HDC2080 WSON humidity sensor",
        (1.5, 1.5),
        rows,
        extra,
    )

    # MLX90632. Footprint drawing: 5 pads on the left, pad 0.30 x 0.25, pin 1 at the top.
    # Package pitch e1 = 0.50 mm. Pads sit on the left edge of the 3.00 mm body.
    rows = []
    for i in range(5):
        rows.append((str(i + 1), -1.25, -1.0 + i * 0.5, 0.30, 0.25))
    # Figure 26 central copper is 2.10 x 2.55 mm. The drawn outline runs from x=-0.90 to 1.20.
    # Stencil openings are 0.25 x 0.25 mm, but their centres are not dimensioned, so paste is omitted.
    # Thermal via centres are also not dimensioned and are omitted.
    extra = [pad("", 0.15, 0.0, 2.10, 2.55, layers='"F.Cu" "F.Mask"')]
    make_simple(
        "KiCADLib_Sensors",
        "Melexis_MLX90632_SFN_3x3mm_P0.5mm",
        "Melexis MLX90632 SFN 3.0x3.0 mm, height 1.00 mm max. PCB footprint from datasheet "
        "figure 26: five left-side pads, pad length 0.30 mm, pad width 0.25 mm, pin 1 at the top. "
        "Pitch 0.50 mm from package dimension e1. The footprint drawing places the pad 0.1 mm inside "
        "the left package edge, so the pad centre is 1.25 mm left of the body centre. "
        "Central copper land is 2.10x2.55 mm with a mask opening. "
        "Thermal vias are 8x0.2 mm on 0.5 mm pitch and stencil openings are 0.25x0.25 mm; "
        "neither centre is dimensioned on the drawing, so vias and central paste apertures are omitted.",
        "Melexis MLX90632 IR temperature sensor",
        (1.5, 1.5),
        rows,
        extra,
    )

    # IM69D130 recommended land, figure 12. The land drawing places the port to the
    # right of the pads; the package bottom view places the port below the pads.
    # Rotating the land so the port is below the pads, then mirroring X for the PCB
    # top view, puts pin 1 at the top-right. Figure 12: pads 0.45 x 0.75. The 0.70
    # dimension is the pitch between the two pad columns. Each pad row is 0.85 mm
    # from the port centreline, so the row span is 1.70 mm. The near column is
    # 0.80 + 0.68 = 1.48 mm from the port centre. Port is 1.320 mm from the bottom
    # edge and 1.500 mm from the side. Copper ring R0.58 to R1.03. PCB opening
    # radius 0.4 mm. After rotation the 1.70 mm row span is the column span, so
    # pad centres are at x = +/-0.85, and the 0.70 mm pitch runs along the port.
    port_y = 2.0 - 1.320
    near_y = port_y - 1.48
    far_y = near_y - 0.70
    rows = [
        ("1", 0.85, far_y, 0.75, 0.45),
        ("2", 0.85, near_y, 0.75, 0.45),
        ("3", -0.85, far_y, 0.75, 0.45),
        ("4", -0.85, near_y, 0.75, 0.45),
    ]
    extra = [
        (
            '\t(pad "5" smd custom\n'
            "\t\t(at 0.805 %s)\n"
            "\t\t(size 0.20 0.20)\n"
            '\t\t(layers "F.Cu" "F.Mask" "F.Paste")\n'
            "\t\t(options\n"
            "\t\t\t(clearance outline)\n"
            "\t\t\t(anchor circle)\n"
            "\t\t)\n"
            "\t\t(primitives\n"
            "\t\t\t(gr_circle\n"
            "\t\t\t\t(center -0.805 0)\n"
            "\t\t\t\t(end 0 0)\n"
            "\t\t\t\t(width 0.45)\n"
            "\t\t\t\t(fill no)\n"
            "\t\t\t)\n"
            "\t\t)\n"
            "\t)\n" % rnd(port_y)
        ),
        pad("", 0.0, port_y, 0.8, 0.8, layers='"*.Cu" "*.Mask"', shape="circle", drill=0.8),
    ]
    pads = [pad(n, x, y, w, h) for n, x, y, w, h in rows]
    pads.extend(extra)
    write_fp(
        "KiCADLib_Opto_Audio",
        "Infineon_IM69D130_3.0x4.0mm",
        "Infineon IM69D130 PDM MEMS microphone 3.0x4.0x1.2 mm. Land from datasheet figure 12: "
        "copper pads 0.75x0.45 mm after orienting the figure 12 drawing with the port below "
        "the pads. Column span 1.70 mm (each column 0.85 mm from the centreline), row pitch "
        "0.70 mm, inner row 1.48 mm from the port centre (0.80 + 0.68). PCB top view mirrors "
        "the package bottom view, so pin 1 is top-right. "
        "Pin 5 is the ground ring from radius 0.58 mm to radius 1.03 mm. "
        "NPTH sound port diameter 0.8 mm.",
        "Infineon IM69D130 PDM microphone",
        pads,
        (1.5, 2.0),
        pin1="tr",
    )

    # PCA9306 DCU0008A: pads 0.85 x 0.30, pitch 0.5, row span 3.1.
    rows = dual_row(4, 0.5, 1.55, -0.75, 0.85, 0.30)
    make_simple(
        "KiCADLib_Analog",
        "TI_PCA9306_VSSOP-8_2.3x2.0mm_P0.5mm",
        "TI PCA9306 DCU VSSOP-8. Land from datasheet DCU0008A example board layout: "
        "pads 0.85x0.30 mm, pitch 0.5 mm, row span 3.1 mm. Molded body is 2.3x2.0 mm; "
        "3.1 mm is the lead span. Package selected because the "
        "NiSense request did not name a package; DCU is the 8-pin VSSOP option.",
        "TI PCA9306 VSSOP-8 I2C level translator",
        (1.15, 1.0),
        rows,
    )

    # ADS1115 DGS0010A: pads 1.45 x 0.30, pitch 0.5, row span 4.4.
    rows = dual_row(5, 0.5, 2.20, -1.0, 1.45, 0.30)
    make_simple(
        "KiCADLib_Analog",
        "TI_ADS1115_VSSOP-10_3x3mm_P0.5mm",
        "TI ADS1115IDGSR VSSOP-10 DGS. Land from datasheet DGS0010A example board layout: "
        "pads 1.45x0.30 mm, pitch 0.5 mm, row span 4.4 mm.",
        "TI ADS1115 VSSOP-10 ADC",
        (1.5, 1.5),
        rows,
    )

    # ADS1115 RUG0010A. Side pads 0.55 x 0.25, pitch 0.5, span 1.35.
    # End pads 0.30 x 0.60. Vertical outer span 1.8, four side pads.
    rows = [
        ("1", -0.675, -0.75, 0.55, 0.25),
        ("2", -0.675, -0.25, 0.55, 0.25),
        ("3", -0.675, 0.25, 0.55, 0.25),
        ("4", -0.675, 0.75, 0.55, 0.25),
        ("5", 0.0, 0.90, 0.30, 0.60),
        ("6", 0.675, 0.75, 0.55, 0.25),
        ("7", 0.675, 0.25, 0.55, 0.25),
        ("8", 0.675, -0.25, 0.55, 0.25),
        ("9", 0.675, -0.75, 0.55, 0.25),
        ("10", 0.0, -0.90, 0.30, 0.60),
    ]
    make_simple(
        "KiCADLib_Analog",
        "TI_ADS1115_X2QFN-10_1.5x2mm",
        "TI ADS1115IRUGR X2QFN-10 RUG 1.5x2.0 mm, height 0.4 mm max. Land from datasheet "
        "RUG0010A example board layout: side pads 0.55x0.25 mm, pitch 0.5 mm, row span 1.35 mm, "
        "end pads 0.30x0.60 mm, pin 10 at the top and pin 5 at the bottom.",
        "TI ADS1115 X2QFN-10 ADC",
        (0.75, 1.0),
        rows,
    )

    # LMP91000 NHL0014B recommended land: 14 pads, pitch 0.5, pad 0.60 x 0.25.
    # The land drawing places the pin rows on the top and bottom and dimensions the
    # exposed pad 3.0 mm along those rows and 2.6 mm between them. This footprint
    # places the pin rows on the left and right, so pad 15 is 2.6 mm in X and 3.0 mm in Y.
    rows = []
    for i in range(7):
        rows.append((str(i + 1), -1.90, -1.5 + i * 0.5, 0.60, 0.25))
    for i in range(7):
        rows.append((str(14 - i), 1.90, -1.5 + i * 0.5, 0.60, 0.25))
    extra = [pad("15", 0, 0, 2.6, 3.0, layers='"F.Cu" "F.Mask"')]
    make_simple(
        "KiCADLib_Analog",
        "TI_LMP91000_WSON-14_4x4mm_P0.5mm_EP2.6x3.0mm",
        "TI LMP91000 WSON-14 NHL 4x4 mm. Recommended land from datasheet NHL0014B: "
        "pitch 0.5 mm, pads 0.60x0.25 mm, exposed pad 2.6x3.0 mm connected to AGND. "
        "NHL0014B dimensions that land 3.0 mm along the pin rows and 2.6 mm between them.",
        "TI LMP91000 WSON-14 potentiostat",
        (2.0, 2.0),
        rows,
        extra,
    )

    # SOT-23-5 DBV0005A: body 1.60 mm across the terminal rows and 2.90 mm along them.
    # Example board layout: pads 1.1 x 0.6 mm, pitch 0.95 mm, row span 2.6 mm.
    sot = [
        ("1", -1.3, -0.95, 1.1, 0.6),
        ("2", -1.3, 0.0, 1.1, 0.6),
        ("3", -1.3, 0.95, 1.1, 0.6),
        ("4", 1.3, 0.95, 1.1, 0.6),
        ("5", 1.3, -0.95, 1.1, 0.6),
    ]
    for name, descr, tags in (
        (
            "TI_TL331_SOT-23-5",
            "TI TL331 DBV SOT-23-5. Land from datasheet DBV0005A example board layout: "
            "pads 1.1x0.6 mm, pitch 0.95 mm, row span 2.6 mm. Pin 1 is IN- at top-left.",
            "TI TL331 SOT-23-5 comparator",
        ),
        (
            "TI_LMV321_SOT-23-5",
            "TI LMV321 DBV SOT-23-5. Land from datasheet DBV0005A example board layout: "
            "pads 1.1x0.6 mm, pitch 0.95 mm, row span 2.6 mm. Pin 1 is 1IN+ at top-left.",
            "TI LMV321 SOT-23-5 op-amp",
        ),
    ):
        make_simple("KiCADLib_Analog", name, descr, tags, (0.8, 1.45), sot)

    def tqfp(n_side, body, pitch, pad_l, pad_w, span):
        rows = []
        n = 0
        y0 = -((n_side - 1) * pitch) / 2
        for i in range(n_side):
            n += 1
            rows.append((str(n), -span, y0 + i * pitch, pad_l, pad_w))
        x0 = -((n_side - 1) * pitch) / 2
        for i in range(n_side):
            n += 1
            rows.append((str(n), x0 + i * pitch, span, pad_w, pad_l))
        for i in range(n_side):
            n += 1
            rows.append((str(n), span, -y0 - i * pitch, pad_l, pad_w))
        for i in range(n_side):
            n += 1
            rows.append((str(n), -x0 - i * pitch, -span, pad_w, pad_l))
        return rows

    make_simple(
        "KiCADLib_Sensors",
        "TI_ADS1298_TQFP-64_10x10mm_P0.5mm",
        "TI ADS1298 PAG TQFP-64 10x10 mm, pitch 0.5 mm, pin 1 top-left. "
        "PAG mechanical data MTQF006A: body 10 mm, lead span 11.80-12.20 mm, height 1.20 mm max. "
        "Land pad centres and 1.475x0.30 mm pads match the KiCad IPC TQFP-64_10x10mm_P0.5mm land. "
        "PAG pins 17 and 18 are TESTP_PACE_OUT1 and TESTN_PACE_OUT2. "
        "SBAS459K lists ADS1298, not ADS1298R, in the PAG package.",
        "TI ADS1298 TQFP-64 ECG AFE",
        (5.0, 5.0),
        tqfp(16, 10.0, 0.5, 1.475, 0.30, 5.6625),
    )
    # ADS1298R ZXG NFBGA-64. SBAS459K ZXG0064A example board layout: 64 lands,
    # diameter 0.4 mm, pitch 0.8 mm, A1 at the top-left, columns 1-8 left to right,
    # rows A-H top to bottom. Body 8.0 x 8.0 mm, height 1.45 mm max.
    bga = []
    for row_i, row in enumerate("ABCDEFGH"):
        for col_i, col in enumerate("12345678"):
            bga.append(pad(col + row, -2.8 + col_i * 0.8, -2.8 + row_i * 0.8, 0.4, 0.4, shape="circle"))
    make_simple(
        "KiCADLib_Sensors",
        "TI_ADS1298R_NFBGA-64_8x8mm_P0.8mm",
        "TI ADS1298R ZXG NFBGA-64 8x8 mm, pitch 0.8 mm, height 1.45 mm max. "
        "Land from datasheet ZXG0064A example board layout: 64 pads of diameter 0.4 mm, "
        "A1 at the top-left, columns 1-8 left to right, rows A-H top to bottom. "
        "Ball names follow the ZXG pin-function table, including RESP_MODP on 4G and RESP_MODN on 4F.",
        "TI ADS1298R NFBGA-64 ECG AFE",
        (4.0, 4.0),
        [],
        bga,
    )
    make_simple(
        "KiCADLib_Sensors",
        "TI_ADS1292R_TQFP-32_5x5mm_P0.5mm",
        "TI ADS1292R PBS TQFP-32 5x5 mm, pitch 0.5 mm, pin 1 top-left on the PBS top view. "
        "The datasheet gives the 5x5 mm JEDEC body and does not print a land drawing. "
        "Land pad centres and 1.475x0.30 mm pads match the KiCad IPC TQFP-32_5x5mm_P0.5mm land.",
        "TI ADS1292R TQFP-32 ECG AFE",
        (2.5, 2.5),
        tqfp(8, 5.0, 0.5, 1.475, 0.30, 3.1625),
    )


def sym_pin(name, number, etype, x, y, rot):
    return (
        "\t\t\t(pin %s line\n"
        "\t\t\t\t(at %s %s %s)\n"
        "\t\t\t\t(length 2.54)\n"
        '\t\t\t\t(name "%s"\n'
        "\t\t\t\t\t(effects (font (size 1.27 1.27)))\n"
        "\t\t\t\t)\n"
        '\t\t\t\t(number "%s"\n'
        "\t\t\t\t\t(effects (font (size 1.27 1.27)))\n"
        "\t\t\t\t)\n"
        "\t\t\t)\n" % (etype, rnd(x), rnd(y), rot, name, number)
    )


def symbol(name, value, footprint, datasheet, descr, mfr, mpn, pins, width, height, grid=False):
    """pins: list of (name, number, etype, side) side in left/right/top/bottom."""
    left = [p for p in pins if p[3] == "left"]
    right = [p for p in pins if p[3] == "right"]
    top = [p for p in pins if p[3] == "top"]
    bot = [p for p in pins if p[3] == "bottom"]
    need_h = max(len(left), len(right), 2) * 2.54 + 5.08
    need_w = max(len(top), len(bot), 2) * 2.54 + 10.16
    height = max(height, need_h)
    width = max(width, need_w)
    if grid:
        # Half-size must be a multiple of 2.54 mm so every pin end lands on the grid.
        width = math.ceil(width / 5.08 - 1e-9) * 5.08
        height = math.ceil(height / 5.08 - 1e-9) * 5.08
    hw = width / 2
    hh = height / 2
    body = (
        "\t\t(symbol \"%s_0_1\"\n"
        "\t\t\t(rectangle\n"
        "\t\t\t\t(start %s %s)\n"
        "\t\t\t\t(end %s %s)\n"
        "\t\t\t\t(stroke (width 0.254) (type default))\n"
        "\t\t\t\t(fill (type background))\n"
        "\t\t\t)\n"
        "\t\t)\n" % (name, rnd(-hw), rnd(hh), rnd(hw), rnd(-hh))
    )
    pin_s = ['\t\t(symbol "%s_1_1"\n' % name]
    def place(group, side):
        n = len(group)
        for i, (pname, num, etype, _) in enumerate(group):
            if side == "left":
                y = hh - 2.54 - i * 2.54
                pin_s.append(sym_pin(pname, num, etype, -hw - 2.54, y, 0))
            elif side == "right":
                y = hh - 2.54 - i * 2.54
                pin_s.append(sym_pin(pname, num, etype, hw + 2.54, y, 180))
            elif side == "top":
                x = -((n - 1) * 2.54) / 2 + i * 2.54
                if grid and n % 2 == 0:
                    x += 1.27
                pin_s.append(sym_pin(pname, num, etype, x, hh + 2.54, 270))
            else:
                x = -((n - 1) * 2.54) / 2 + i * 2.54
                if grid and n % 2 == 0:
                    x += 1.27
                pin_s.append(sym_pin(pname, num, etype, x, -hh - 2.54, 90))
    place(left, "left")
    place(right, "right")
    place(top, "top")
    place(bot, "bottom")
    pin_s.append("\t\t)\n")
    fields = [
        ("Reference", "U", 0, hh + 5.08, False),
        ("Value", value, 0, -(hh + 5.08), False),
        ("Footprint", footprint, 0, 0, True),
        ("Datasheet", datasheet, 0, 0, True),
        ("Description", descr, 0, 0, True),
        ("Manufacturer", mfr, 0, 0, True),
        ("MPN", mpn, 0, 0, True),
        ("Supplier_PN", "", 0, 0, True),
        ("DNP", "No", 0, 0, True),
        ("Variant", "Common", 0, 0, True),
    ]
    out = ['\t(symbol "%s"\n' % name]
    out.append("\t\t(pin_names (offset 1.016))\n")
    out.append("\t\t(exclude_from_sim no)\n")
    out.append("\t\t(in_bom yes)\n")
    out.append("\t\t(on_board yes)\n")
    for fname, fval, x, y, hide in fields:
        out.append('\t\t(property "%s" "%s"\n' % (fname, fval.replace('"', "'")))
        out.append("\t\t\t(at %s %s 0)\n" % (rnd(x), rnd(y)))
        if hide:
            out.append("\t\t\t(hide yes)\n")
        out.append("\t\t\t(effects (font (size 1.27 1.27)))\n")
        out.append("\t\t)\n")
    out.append(body)
    out.append("".join(pin_s))
    out.append("\t\t(embedded_fonts no)\n")
    out.append("\t)\n")
    return "".join(out)


def top_level_symbol_span(text, name):
    """Return the [start, end) span of a library symbol, or None."""
    marker = '\n\t(symbol "%s"\n' % name
    start = text.find(marker)
    if start < 0:
        return None
    start += 1
    nxt = text.find("\n\t(symbol \"", start + 1)
    if nxt < 0:
        end = text.rstrip().rfind("\n)")
        if end < start:
            raise SystemExit("unterminated symbol %s" % name)
        return start, end + 1
    return start, nxt + 1


def append_symbols(libname, blocks):
    path = os.path.join(ROOT, "symbols", libname)
    text = open(path, encoding="utf-8").read()
    for block in blocks:
        m = re.search(r'\(symbol "([^"]+)"', block)
        name = m.group(1)
        if top_level_symbol_span(text, name) is not None:
            raise SystemExit("symbol already present: %s" % name)
    if not text.rstrip().endswith(")"):
        raise SystemExit("unexpected library ending: %s" % libname)
    text = text.rstrip()
    text = text[:-1] + "".join(blocks) + ")\n"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def replace_symbols(libname, blocks):
    """Replace generator-owned symbols and append any that are not yet present."""
    path = os.path.join(ROOT, "symbols", libname)
    text = open(path, encoding="utf-8").read()
    if not text.rstrip().endswith(")"):
        raise SystemExit("unexpected library ending: %s" % libname)
    missing = []
    for block in blocks:
        m = re.search(r'\(symbol "([^"]+)"', block)
        name = m.group(1)
        span = top_level_symbol_span(text, name)
        if span is None:
            missing.append(block)
            continue
        text = text[: span[0]] + block + text[span[1] :]
    if missing:
        text = text.rstrip()
        text = text[:-1] + "".join(missing) + ")\n"
    elif not text.endswith("\n"):
        text += "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_symbols(libname, blocks, replace=True):
    if replace:
        replace_symbols(libname, blocks)
    else:
        append_symbols(libname, blocks)


def P(name, num, etype, side):
    return (name, str(num), etype, side)


def build_symbols(replace=True):
    def emit(libname, blocks):
        write_symbols(libname, blocks, replace)

    an54_pins_left = [
        (1, "GND"), (2, "GND"), (3, "nRESET"), (4, "P0.07"), (5, "SWCLK"), (6, "P0.05"),
        (7, "SWDIO"), (8, "P0.06"), (9, "P0.04"), (10, "P0.03"), (11, "P0.01"), (12, "P0.00"),
        (13, "D-"), (14, "GND"), (15, "D+"), (16, "P0.02"), (17, "P3.04"), (18, "P3.12"),
        (19, "P3.11"), (20, "P3.03"), (21, "P3.02"), (22, "P3.01"), (23, "P3.00"), (24, "P3.10"),
        (25, "GND"), (26, "P3.08"), (27, "VBUS_NRF"), (28, "P3.07"), (29, "GND"), (30, "P3.06"),
        (31, "P3.05"), (32, "P3.09"),
    ]
    an54_right = [
        (33, "P1.00/AIN0"), (34, "P1.31/AIN1"), (35, "P1.30/AIN2"), (36, "P1.01/NFC1"),
        (37, "P1.29/AIN3"), (38, "P1.06/ASI[0]/AIN4"), (39, "P1.02/NFC2"), (40, "P1.04/AIN6"),
        (41, "P1.03/AIN7"), (42, "P2.05/QSPI.CSN"), (43, "P2.10"), (44, "P2.09"), (45, "P2.08"),
        (46, "P2.07"), (47, "P2.06"), (48, "P2.04/QSPI.D1"), (49, "P2.03/QSPI.D2"),
        (50, "P2.02/QSPI.D0"), (51, "P2.01/QSPI.SCK"), (52, "P2.00/QSPI.D3"), (53, "GND"),
        (54, "P1.05/ASO[0]/AIN5"), (55, "P1.07/EXTREF"), (56, "P1.08/ASO[1]"),
        (57, "P1.09/ASI[1]"), (58, "P1.28"), (59, "P1.27"), (60, "P1.25/ASO[3]"),
        (61, "P1.24"), (62, "P1.26/ASI[3]"), (63, "P1.21/RADIO[6]/XL2"), (64, "P1.23"),
        (65, "P1.20/RADIO[5]/XL1"), (66, "P1.19/RADIO[4]"), (67, "P1.22"),
        (68, "P1.18/RADIO[3]"), (69, "GND"), (70, "P1.10"), (71, "VDD_NRF"),
        (72, "P1.17/RADIO[2]"), (73, "P1.16/ASI[2]/RADIO[1]"), (74, "P1.15/ASO[2]/RADIO[0]"),
        (75, "P1.14"), (76, "P1.11"), (77, "P1.12"), (78, "P1.13"), (79, "P0.09"), (80, "P0.08"),
    ]
    pins = []
    for num, name in an54_pins_left:
        et = "power_in" if name in ("GND", "VBUS_NRF") and num in (1, 27) else (
            "passive" if name == "GND" else ("input" if name in ("nRESET", "SWCLK") else "bidirectional")
        )
        if name in ("D-", "D+"):
            et = "bidirectional"
        pins.append(P(name, num, et, "left"))
    for num, name in an54_right:
        et = "power_in" if name == "VDD_NRF" else ("passive" if name == "GND" else "bidirectional")
        pins.append(P(name, num, et, "right"))
    for num in range(81, 94):
        pins.append(P("GND", num, "passive", "bottom"))
    # height must fit the longer side: left has 32 pins
    emit(
        "KiCADLib_MCU_RF.kicad_sym",
        [
            symbol(
                "AN54LM-20A",
                "AN54LM-20A",
                "KiCADLib_Modules:Raytac_AN54LM-20A_9.9x13.3mm",
                "https://www.raytac.com/download/index.php?index_id=99",
                "Raytac AN54LM-20A Bluetooth LE module with Nordic nRF54LM20A, chip antenna, 93 pads. Pin names from specification Ver 0.7 section 2.5.",
                "Raytac",
                "AN54LM-20A",
                pins,
                30.48,
                86.36,
            )
        ],
    )

    an7 = [
        P("GND", 1, "power_in", "top"),
        P("GND", 2, "passive", "top"),
        P("VBAT", 3, "power_in", "top"),
        P("GND", 4, "passive", "bottom"),
        P("GND", 5, "passive", "bottom"),
        P("GND", 6, "passive", "bottom"),
        P("GND", 7, "passive", "bottom"),
        P("GND", 8, "passive", "bottom"),
        P("BUCKEN", 9, "input", "left"),
        P("GND", 10, "passive", "bottom"),
        P("GND", 11, "passive", "bottom"),
        P("QSPI_CLK/SPI_CLK", 12, "input", "left"),
        P("QSPI_SS/SPI_SS", 13, "input", "left"),
        P("QSPI_DATD0/SPI_MOSI", 14, "bidirectional", "left"),
        P("QSPI_DATD1/SPI_MISO", 15, "bidirectional", "right"),
        P("QSPI_DATD2", 16, "bidirectional", "right"),
        P("QSPI_DATD3", 17, "bidirectional", "right"),
        P("COEX_STATUS0", 18, "bidirectional", "right"),
        P("COEX_REQ", 19, "input", "left"),
        P("COEX_GRANT", 20, "output", "right"),
        P("SW_CTRL1", 21, "output", "right"),
        P("HOST_IRQ", 22, "output", "right"),
        P("VDDIO", 23, "power_in", "top"),
        P("GND", 24, "passive", "bottom"),
        P("GND", 25, "passive", "bottom"),
        P("GND", 26, "passive", "bottom"),
        P("GND", 27, "passive", "bottom"),
        P("GND", 28, "passive", "bottom"),
        P("GND", 29, "passive", "bottom"),
        P("GND", 30, "passive", "bottom"),
        P("GND", 31, "passive", "bottom"),
    ]
    emit(
        "KiCADLib_MCU_RF.kicad_sym",
        [
            symbol(
                "AN7002Q",
                "AN7002Q",
                "KiCADLib_Modules:Raytac_AN7002Q_10.8x17.1mm",
                "https://www.raytac.com/download/index.php?index_id=79",
                "Raytac AN7002Q Nordic nRF7002 dual-band Wi-Fi 6 module, chip antenna, 10.8x17.1x2.1 mm, 31 pads. QSPI/SPI and 3/4-wire coexistence pins from specification Ver 1.2 section 2.6 and the pin-indication drawing.",
                "Raytac",
                "AN7002Q",
                an7,
                35.56,
                30.48,
            )
        ],
    )

    emit(
        "KiCADLib_Sensors.kicad_sym",
        [
            symbol(
                "LIS2DW12", "LIS2DW12",
                "KiCADLib_Sensors:ST_LIS2DW12_LGA-12_2x2mm_P0.5mm",
                "https://www.st.com/resource/en/datasheet/lis2dw12.pdf",
                "ST LIS2DW12 3-axis accelerometer, LGA-12 2x2 mm. Pins from datasheet table 1.",
                "STMicroelectronics", "LIS2DW12",
                [
                    P("VDD", 9, "power_in", "top"), P("VDD_IO", 10, "power_in", "top"),
                    P("SCL/SPC", 1, "input", "left"), P("~{CS}", 2, "input", "left"),
                    P("SDA/SDI/SDO", 4, "bidirectional", "left"),
                    P("SDO/SA0", 3, "bidirectional", "right"),
                    P("INT1", 12, "output", "right"), P("INT2", 11, "bidirectional", "right"),
                    P("NC", 5, "passive", "right"),
                    P("GND", 6, "power_in", "bottom"), P("GND", 8, "passive", "bottom"),
                    P("RES", 7, "passive", "bottom"),
                ],
                20.32, 15.24,
            ),
            symbol(
                "LPS22HH", "LPS22HH",
                "KiCADLib_Sensors:ST_LPS22HH_HLGA-10_2x2mm_P0.5mm",
                "https://www.st.com/resource/en/datasheet/lps22hh.pdf",
                "ST LPS22HH pressure sensor, HLGA-10L. Pins from datasheet table 2.",
                "STMicroelectronics", "LPS22HHTR",
                [
                    P("VDD", 10, "power_in", "top"), P("Vdd_IO", 1, "power_in", "top"),
                    P("SCL/SPC", 2, "input", "left"), P("~{CS}", 6, "input", "left"),
                    P("SDA/SDI/SDO", 4, "bidirectional", "left"),
                    P("SDO/SA0", 5, "bidirectional", "right"),
                    P("INT_DRDY", 7, "output", "right"),
                    P("GND", 8, "power_in", "bottom"), P("GND", 9, "passive", "bottom"),
                    P("Reserved", 3, "passive", "bottom"),
                ],
                20.32, 15.24,
            ),
            symbol(
                "HDC2080", "HDC2080",
                "KiCADLib_Sensors:TI_HDC2080_WSON-6_3x3mm_P1.00mm_EP1.5x2.4mm",
                "https://www.ti.com/lit/ds/symlink/hdc2080.pdf",
                "TI HDC2080 humidity and temperature sensor, WSON-6 DMB. DAP pin 7 must not be connected to GND (datasheet section 11.2).",
                "Texas Instruments", "HDC2080DMBR",
                [
                    P("VDD", 5, "power_in", "top"),
                    P("SCL", 6, "input", "left"), P("ADDR", 3, "input", "left"),
                    P("SDA", 1, "bidirectional", "right"), P("DRDY/INT", 4, "output", "right"),
                    P("GND", 2, "power_in", "bottom"), P("DAP", 7, "passive", "bottom"),
                ],
                15.24, 10.16,
            ),
            symbol(
                "MLX90632", "MLX90632",
                "KiCADLib_Sensors:Melexis_MLX90632_SFN_3x3mm_P0.5mm",
                "https://www.melexis.com/en/documents/documentation/datasheets/datasheet-mlx90632",
                "Melexis MLX90632 FIR temperature sensor, SFN 3x3 mm, FoV 50 deg. Pins from datasheet table 5.",
                "Melexis", "MLX90632SLD-BCB-000-RE",
                [
                    P("VDD", 2, "power_in", "top"),
                    P("SCL", 4, "input", "left"), P("ADDR", 5, "input", "left"),
                    P("SDA", 1, "bidirectional", "right"),
                    P("GND", 3, "power_in", "bottom"),
                ],
                15.24, 10.16,
            ),
            symbol(
                "ADS1298", "ADS1298",
                "KiCADLib_Sensors:TI_ADS1298_TQFP-64_10x10mm_P0.5mm",
                "https://www.ti.com/lit/ds/symlink/ads1298.pdf",
                "TI ADS1298 8-channel ECG AFE, PAG TQFP-64. Pin names from the PAG pin-function table. SBAS459K lists ADS1298, not ADS1298R, in the PAG package.",
                "Texas Instruments", "ADS1298IPAG",
                ads1298_pins(),
                30.48, 45.72,
            ),
            symbol(
                "ADS1298R", "ADS1298R",
                "KiCADLib_Sensors:TI_ADS1298R_NFBGA-64_8x8mm_P0.8mm",
                "https://www.ti.com/lit/ds/symlink/ads1298.pdf",
                "TI ADS1298R 8-channel ECG AFE with respiration modulation, ZXG NFBGA-64. Ball names from the ZXG pin-function table. RESP_MODP is ball 4G and RESP_MODN is ball 4F.",
                "Texas Instruments", "ADS1298RIZXGR",
                ads1298r_bga_pins(),
                30.48, 45.72,
            ),
            symbol(
                "ADS1292R", "ADS1292R",
                "KiCADLib_Sensors:TI_ADS1292R_TQFP-32_5x5mm_P0.5mm",
                "https://www.ti.com/lit/ds/symlink/ads1292r.pdf",
                "TI ADS1292R 2-channel ECG/respiration AFE, PBS TQFP-32. Pins from the PBS pin-function table.",
                "Texas Instruments", "ADS1292RIPBS",
                ads1292_pins(),
                25.4, 30.48,
            ),
        ],
    )

    emit(
        "KiCADLib_Analog.kicad_sym",
        [
            symbol(
                "PCA9306", "PCA9306",
                "KiCADLib_Analog:TI_PCA9306_VSSOP-8_2.3x2.0mm_P0.5mm",
                "https://www.ti.com/lit/ds/symlink/pca9306.pdf",
                "TI PCA9306 dual bidirectional I2C voltage translator, DCU VSSOP-8. Pins from table 5-1.",
                "Texas Instruments", "PCA9306DCUR",
                [
                    P("VREF1", 2, "power_in", "top"), P("VREF2", 7, "power_in", "top"),
                    P("EN", 8, "input", "left"),
                    P("SCL1", 3, "bidirectional", "left"), P("SDA1", 4, "bidirectional", "left"),
                    P("SCL2", 6, "bidirectional", "right"), P("SDA2", 5, "bidirectional", "right"),
                    P("GND", 1, "power_in", "bottom"),
                ],
                17.78, 12.7,
            ),
            symbol(
                "ADS1115IDGSR", "ADS1115IDGSR",
                "KiCADLib_Analog:TI_ADS1115_VSSOP-10_3x3mm_P0.5mm",
                "https://www.ti.com/lit/ds/symlink/ads1115.pdf",
                "TI ADS1115 16-bit I2C ADC, DGS VSSOP-10. Pins from table 4-1.",
                "Texas Instruments", "ADS1115IDGSR",
                ads1115_pins(), 17.78, 15.24,
            ),
            symbol(
                "ADS1115IRUGR", "ADS1115IRUGR",
                "KiCADLib_Analog:TI_ADS1115_X2QFN-10_1.5x2mm",
                "https://www.ti.com/lit/ds/symlink/ads1115.pdf",
                "TI ADS1115 16-bit I2C ADC, RUG X2QFN-10. Pin numbers match the DGS package.",
                "Texas Instruments", "ADS1115IRUGR",
                ads1115_pins(), 17.78, 15.24,
            ),
            symbol(
                "LMP91000", "LMP91000",
                "KiCADLib_Analog:TI_LMP91000_WSON-14_4x4mm_P0.5mm_EP2.6x3.0mm",
                "https://www.ti.com/lit/ds/symlink/lmp91000.pdf",
                "TI LMP91000 potentiostat AFE, WSON-14. DAP connected to AGND.",
                "Texas Instruments", "LMP91000SDX/NOPB",
                [
                    P("VDD", 6, "power_in", "top"),
                    P("~{MENB}", 2, "input", "left"), P("SCL", 3, "input", "left"),
                    P("SDA", 4, "bidirectional", "left"), P("VREF", 11, "input", "left"),
                    P("WE", 12, "output", "right"), P("RE", 13, "input", "right"),
                    P("CE", 14, "output", "right"), P("VOUT", 8, "output", "right"),
                    P("C1", 10, "passive", "right"), P("C2", 9, "passive", "right"),
                    P("NC", 5, "no_connect", "right"),
                    P("DGND", 1, "power_in", "bottom"), P("AGND", 7, "passive", "bottom"),
                    P("AGND", 15, "passive", "bottom"),
                ],
                20.32, 17.78,
            ),
            symbol(
                "TL331", "TL331",
                "KiCADLib_Analog:TI_TL331_SOT-23-5",
                "https://www.ti.com/lit/ds/symlink/tl331.pdf",
                "TI TL331 comparator, DBV SOT-23-5. Inputs are reversed versus the common comparator pinout: pin 1 IN-, pin 3 IN+.",
                "Texas Instruments", "TL331IDBVR",
                [
                    P("VCC", 5, "power_in", "top"),
                    P("IN-", 1, "input", "left"), P("IN+", 3, "input", "left"),
                    P("OUT", 4, "open_collector", "right"),
                    P("GND", 2, "power_in", "bottom"),
                ],
                12.7, 10.16,
            ),
            symbol(
                "LMV321", "LMV321",
                "KiCADLib_Analog:TI_LMV321_SOT-23-5",
                "https://www.ti.com/lit/ds/symlink/lmv321.pdf",
                "TI LMV321 rail-to-rail op-amp, DBV SOT-23-5. Pins from table 5-2.",
                "Texas Instruments", "LMV321IDBVR",
                [
                    P("VCC+", 5, "power_in", "top"),
                    P("1IN+", 1, "input", "left"), P("1IN-", 3, "input", "left"),
                    P("OUT", 4, "output", "right"),
                    P("GND", 2, "power_in", "bottom"),
                ],
                12.7, 10.16,
            ),
        ],
    )

    emit(
        "KiCADLib_Opto_Audio.kicad_sym",
        [
            symbol(
                "IM69D130", "IM69D130",
                "KiCADLib_Opto_Audio:Infineon_IM69D130_3.0x4.0mm",
                "https://www.infineon.com/dgdl/Infineon-IM69D130-DataSheet-v01_00-EN.pdf",
                "Infineon IM69D130 PDM MEMS microphone. Pins from datasheet table 7.",
                "Infineon", "IM69D130",
                [
                    P("VDD", 2, "power_in", "top"),
                    P("CLOCK", 3, "input", "left"), P("SELECT", 4, "input", "left"),
                    P("DATA", 1, "tri_state", "right"),
                    P("GND", 5, "power_in", "bottom"),
                ],
                15.24, 10.16,
            )
        ],
    )


def ads1115_pins():
    return [
        P("VDD", 8, "power_in", "top"),
        P("SCL", 10, "input", "left"), P("ADDR", 1, "input", "left"),
        P("AIN0", 4, "input", "left"), P("AIN1", 5, "input", "left"),
        P("AIN2", 6, "input", "left"), P("AIN3", 7, "input", "left"),
        P("SDA", 9, "bidirectional", "right"), P("ALERT/RDY", 2, "open_collector", "right"),
        P("GND", 3, "power_in", "bottom"),
    ]


def ads1298_pins():
    names = {
        1: "IN8N", 2: "IN8P", 3: "IN7N", 4: "IN7P", 5: "IN6N", 6: "IN6P", 7: "IN5N", 8: "IN5P",
        9: "IN4N", 10: "IN4P", 11: "IN3N", 12: "IN3P", 13: "IN2N", 14: "IN2P", 15: "IN1N", 16: "IN1P",
        17: "TESTP_PACE_OUT1", 18: "TESTN_PACE_OUT2", 19: "AVDD", 20: "AVSS", 21: "AVDD", 22: "AVDD",
        23: "AVSS", 24: "VREFP", 25: "VREFN", 26: "VCAP4", 27: "NC", 28: "VCAP1", 29: "NC", 30: "VCAP2",
        31: "RESV1", 32: "AVSS", 33: "DGND", 34: "DIN", 35: "~{PWDN}", 36: "~{RESET}", 37: "CLK",
        38: "START", 39: "~{CS}", 40: "SCLK", 41: "DAISY_IN", 42: "GPIO1", 43: "DOUT", 44: "GPIO2",
        45: "GPIO3", 46: "GPIO4", 47: "~{DRDY}", 48: "DVDD", 49: "DGND", 50: "DVDD", 51: "DGND",
        52: "CLKSEL", 53: "AVSS1", 54: "AVDD1", 55: "VCAP3", 56: "AVDD", 57: "AVSS", 58: "AVSS",
        59: "AVDD", 60: "RLDREF", 61: "RLDINV", 62: "RLDIN", 63: "RLDOUT", 64: "WCT",
    }
    pins = []
    power_done = set()
    for n, name in names.items():
        if name in ("AVDD", "AVDD1", "DVDD"):
            side = "top"
            et = "power_in" if name not in power_done else "passive"
            power_done.add(name)
        elif name == "VREFP":
            side, et = "top", "bidirectional"
        elif name in ("AVSS", "AVSS1", "DGND", "VREFN"):
            side = "bottom"
            et = "power_in" if name not in power_done else "passive"
            power_done.add(name)
        elif name == "DOUT":
            side, et = "right", "tri_state"
        elif name in ("TESTP_PACE_OUT1", "TESTN_PACE_OUT2", "RLDOUT", "WCT", "~{DRDY}"):
            side, et = "right", "output"
        elif name == "CLK":
            side, et = "left", "bidirectional"
        elif name.startswith("IN") or name in ("DIN", "SCLK", "START", "DAISY_IN", "CLKSEL", "RLDREF", "RLDIN", "RESV1", "~{PWDN}", "~{RESET}", "~{CS}"):
            side, et = "left", "input"
        elif name == "NC":
            side, et = "right", "passive"
        else:
            side, et = "right", "bidirectional"
        pins.append(P(name, n, et, side))
    return pins


def ads1298r_bga_pins():
    # SBAS459K ZXG ball map, top view with solder bumps on the bottom.
    # Footprint uses the ZXG0064A land view: A1 at the top-left.
    names = {
        "1A": "IN8P", "1B": "IN7P", "1C": "IN6P", "1D": "IN5P",
        "1E": "IN4P", "1F": "IN3P", "1G": "IN2P", "1H": "IN1P",
        "2A": "IN8N", "2B": "IN7N", "2C": "IN6N", "2D": "IN5N",
        "2E": "IN4N", "2F": "IN3N", "2G": "IN2N", "2H": "IN1N",
        "3A": "RLDIN", "3B": "RLDOUT", "3C": "RLDINV", "3D": "WCT",
        "3E": "TESTP_PACE_OUT1", "3F": "TESTN_PACE_OUT2", "3G": "VCAP4", "3H": "VREFP",
        "4A": "AVDD", "4B": "AVDD", "4C": "RLDREF", "4D": "AVSS",
        "4E": "RESV1", "4F": "RESP_MODN", "4G": "RESP_MODP", "4H": "VREFN",
        "5A": "AVSS", "5B": "AVSS", "5C": "AVSS", "5D": "AVSS",
        "5E": "GPIO4", "5F": "GPIO1", "5G": "~{PWDN}", "5H": "VCAP1",
        "6A": "AVDD", "6B": "AVDD", "6C": "AVDD", "6D": "~{DRDY}",
        "6E": "GPIO3", "6F": "DAISY_IN", "6G": "~{RESET}", "6H": "VCAP2",
        "7A": "AVDD1", "7B": "VCAP3", "7C": "DGND", "7D": "DGND",
        "7E": "GPIO2", "7F": "~{CS}", "7G": "START", "7H": "DGND",
        "8A": "AVSS1", "8B": "CLKSEL", "8C": "DVDD", "8D": "DVDD",
        "8E": "DOUT", "8F": "SCLK", "8G": "CLK", "8H": "DIN",
    }
    pins = []
    power_done = set()
    for ball, name in names.items():
        if name in ("AVDD", "AVDD1", "DVDD"):
            side = "top"
            et = "power_in" if name not in power_done else "passive"
            power_done.add(name)
        elif name == "VREFP":
            side, et = "top", "bidirectional"
        elif name in ("AVSS", "AVSS1", "DGND"):
            side = "bottom"
            et = "power_in" if name not in power_done else "passive"
            power_done.add(name)
        elif name == "VREFN":
            side, et = "bottom", "input"
        elif name in ("VCAP1", "VCAP2", "VCAP3", "VCAP4"):
            side, et = "bottom", "passive"
        elif name == "DOUT":
            side, et = "right", "tri_state"
        elif name in ("RLDOUT", "WCT", "~{DRDY}", "RESP_MODP", "RESP_MODN"):
            side, et = "right", "output"
        elif name in ("RLDINV", "TESTP_PACE_OUT1", "TESTN_PACE_OUT2") or name.startswith("GPIO"):
            side, et = "right", "bidirectional"
        elif name == "CLK":
            side, et = "left", "bidirectional"
        else:
            side, et = "left", "input"
        pins.append(P(name, ball, et, side))
    return pins


def ads1292_pins():
    names = {
        1: "PGA1N", 2: "PGA1P", 3: "IN1N", 4: "IN1P", 5: "IN2N", 6: "IN2P", 7: "PGA2N", 8: "PGA2P",
        9: "VREFP", 10: "VREFN", 11: "VCAP1", 12: "AVDD", 13: "AVSS", 14: "CLKSEL", 15: "~{PWDN/RESET}",
        16: "START", 17: "CLK", 18: "~{CS}", 19: "DIN", 20: "SCLK", 21: "DOUT", 22: "~{DRDY}",
        23: "DVDD", 24: "DGND", 25: "GPIO2/RCLK2", 26: "GPIO1/RCLK1", 27: "VCAP2", 28: "RLDINV",
        29: "RLDIN/RLDREF", 30: "RLDOUT", 31: "RESP_MODP/IN3P", 32: "RESP_MODN/IN3N",
    }
    pins = []
    seen = set()
    for n, name in names.items():
        if name in ("AVDD", "DVDD"):
            side = "top"
            et = "power_in" if name not in seen else "passive"
            seen.add(name)
        elif name == "VREFP":
            side, et = "top", "bidirectional"
        elif name in ("AVSS", "DGND", "VREFN"):
            side = "bottom"
            et = "power_in" if name not in seen else "passive"
            seen.add(name)
        elif name == "DOUT":
            side, et = "right", "tri_state"
        elif name in ("RLDOUT", "~{DRDY}", "PGA1N", "PGA1P", "PGA2N", "PGA2P", "RESP_MODP/IN3P", "RESP_MODN/IN3N"):
            side, et = "right", "output" if name not in ("RESP_MODP/IN3P", "RESP_MODN/IN3N") else "bidirectional"
        elif name.startswith("GPIO"):
            side, et = "right", "bidirectional"
        elif name == "CLK":
            side, et = "left", "bidirectional"
        else:
            side, et = "left", "input"
        pins.append(P(name, n, et, side))
    return pins


def copy_steps():
    dst_dir = os.path.join(ROOT, "3dmodels", "KiCADLib_Modules.3dshapes")
    os.makedirs(dst_dir, exist_ok=True)
    shutil.copy2(AN54_STEP, os.path.join(dst_dir, "Raytac_AN54LM-20A_9.9x13.3mm.step"))
    shutil.copy2(AN7002_STEP, os.path.join(dst_dir, "Raytac_AN7002Q_10.8x17.1mm.step"))


def remove_obsolete():
    stale = [
        ("footprints", "KiCADLib_Sensors.pretty", "TI_ADS1298R_TQFP-64_10x10mm_P0.5mm.kicad_mod"),
        ("3dmodels", "KiCADLib_Sensors.3dshapes", "TI_ADS1298R_TQFP-64_10x10mm_P0.5mm.step"),
        ("footprints", "KiCADLib_Analog.pretty", "TI_LMP91000_WSON-14_4x4mm_P0.5mm_EP2.6x2.6mm.kicad_mod"),
        ("3dmodels", "KiCADLib_Analog.3dshapes", "TI_LMP91000_WSON-14_4x4mm_P0.5mm_EP2.6x2.6mm.step"),
    ]
    for parts in stale:
        path = os.path.join(ROOT, *parts)
        if os.path.exists(path):
            os.remove(path)


def wlp_pads(balls, diameter):
    """Circular NSMD pads. balls is a list of (name, x, y)."""
    return [pad(name, x, y, diameter, diameter, shape="circle") for name, x, y in balls]


def max30009_balls():
    """N252C2+1 / 21-100494: 5x5, 0.4 mm pitch, SD = SE = 0, A1 top-left."""
    rows = "ABCDE"
    xs = [-0.8, -0.4, 0.0, 0.4, 0.8]
    ys = [-0.8, -0.4, 0.0, 0.4, 0.8]
    balls = []
    for r, y in enumerate(ys):
        for c, x in enumerate(xs):
            balls.append(("%s%d" % (rows[r], c + 1), x, y))
    return balls


def max86176_balls():
    """N362D2+1 / 21-100413 bottom view, then flipped to PCB top view.

    Outline 21-100413 gives SD1 = 0.234, SD2 = 0.166, SE1 = 0.228, SE2 = 0.172.
    Those BASIC dimensions are the distances from the package centre to the two
    inner rows and columns, so the 6x6 array is not centred on the 2.728 x 2.708 mm
    body. Bottom view: column 1 left, row F top, row A bottom.
    PCB top view flips the package top-to-bottom: column 1 stays left, row A moves
    to the top. KiCad Y increases downward, so row A is negative Y and A1 is top-left.
    """
    se1, se2 = 0.228, 0.172
    sd1, sd2 = 0.234, 0.166
    pitch = 0.4
    # Bottom-view X of columns 1..6 (X right), and bottom-view Y-up of rows A..F.
    xs = [-se1 - 2 * pitch, -se1 - pitch, -se1, se2, se2 + pitch, se2 + 2 * pitch]
    ys_bottom = [
        -sd2 - 2 * pitch,  # A, below centre in bottom view
        -sd2 - pitch,  # B
        -sd2,  # C
        sd1,  # D
        sd1 + pitch,  # E
        sd1 + 2 * pitch,  # F, above centre in bottom view
    ]
    rows = "ABCDEF"
    balls = []
    for r, yb in enumerate(ys_bottom):
        # Top-bottom flip then KiCad Y-down leaves the numeric Y unchanged:
        # row A stays at -0.966 and lands at the top of the footprint.
        y = yb
        for c, x in enumerate(xs):
            balls.append(("%s%d" % (rows[r], c + 1), x, y))
    return balls


def adi_afe_footprints():
    pad_d = 0.25  # AN1891 Table 1 recommended NSMD diameter for 0.4 mm pitch
    write_fp(
        "KiCADLib_Sensors",
        "ADI_MAX30009_WLP-25_2.03x2.03mm_Layout5x5_P0.4mm",
        "Analog Devices MAX30009 N252C2+1 25-bump thin WLP, 2.03x2.03 mm, 0.4 mm pitch, "
        "outline 21-100494 (D = E = 2.028 mm, A = 0.50 mm max, bump 0.27 mm). "
        "A1 top-left, rows A-E top to bottom, columns 1-5 left to right. "
        "Land: AN1891 Table 1 recommended 0.25 mm NSMD circular pads, 1:1 paste, "
        "no exposed pad. Height 0.50 mm from outline 21-100494.",
        "ADI MAX30009 WLP-25 BioZ AFE",
        wlp_pads(max30009_balls(), pad_d),
        (1.015, 1.015),
        ref_y=-2.10,
    )
    # Outline D = 2.728 mm is the vertical body, E = 2.708 mm is the horizontal body.
    write_fp(
        "KiCADLib_Sensors",
        "ADI_MAX86176_WLP-36_2.728x2.708mm_Layout6x6_P0.4mm",
        "Analog Devices MAX86176 N362D2+1 36-bump thin WLP, 2.728x2.708 mm, 0.4 mm pitch, "
        "outline 21-100413 (D = 2.728 mm, E = 2.708 mm, A = 0.50 mm max, bump 0.27 mm). "
        "A1 top-left, rows A-F top to bottom, columns 1-6 left to right. "
        "Pad centres follow 21-100413 SD1/SD2/SE1/SE2: the array is offset from the body centre "
        "(SD1 = 0.234 mm, SD2 = 0.166 mm, SE1 = 0.228 mm, SE2 = 0.172 mm). "
        "Land: AN1891 Table 1 recommended 0.25 mm NSMD circular pads, 1:1 paste, "
        "no exposed pad. Height 0.50 mm from outline 21-100413.",
        "ADI MAX86176 WLP-36 PPG ECG AFE",
        wlp_pads(max86176_balls(), pad_d),
        (1.354, 1.364),
        ref_y=-2.45,
    )


def max30009_pins():
    return [
        P("AVDD", "C1", "power_in", "top"),
        P("DVDD", "D1", "power_in", "top"),
        P("AGND", "C3", "power_in", "bottom"),
        P("DGND", "E1", "power_in", "bottom"),
        P("EL1", "A1", "passive", "left"),
        P("EL2A", "A2", "passive", "left"),
        P("EL2B", "A3", "passive", "left"),
        P("EL4", "B1", "passive", "left"),
        P("EL3A", "B2", "passive", "left"),
        P("EL3B", "B3", "passive", "left"),
        P("CAL1", "A4", "passive", "left"),
        P("CAL2", "A5", "passive", "left"),
        P("CAL4", "B4", "passive", "left"),
        P("CAL3", "B5", "passive", "left"),
        P("CSB/I2C_SEL", "D2", "input", "left"),
        P("FCLK", "D3", "input", "left"),
        P("TRIG", "D4", "input", "left"),
        P("SCLK/SCL", "E4", "input", "left"),
        P("SDI/SDA", "E3", "bidirectional", "left"),
        P("SDO/ADDR", "E2", "bidirectional", "left"),
        P("VREF", "C2", "output", "right"),
        P("INT", "E5", "output", "right"),
        P("DRVSJ", "C4", "passive", "right"),
        P("DRVXR", "C5", "passive", "right"),
        P("DRVXC", "D5", "passive", "right"),
    ]


def max86176_pins():
    return [
        P("AVDD", "D6", "power_in", "top"),
        P("DVDD", "E6", "power_in", "top"),
        P("VLED", "D1", "power_in", "top"),
        P("PD_GND", "C1", "power_in", "bottom"),
        P("AGND", "C3", "power_in", "bottom"),
        P("AGND", "C6", "power_in", "bottom"),
        P("PGND", "F4", "power_in", "bottom"),
        P("DGND", "F6", "power_in", "bottom"),
        P("PD1_IN", "A1", "input", "left"),
        P("PD2_IN", "A2", "input", "left"),
        P("PD3_IN", "B1", "input", "left"),
        P("PD4_IN", "B2", "input", "left"),
        P("ECGP", "A5", "input", "left"),
        P("ECGN", "A6", "input", "left"),
        P("I2C_SEL", "D2", "input", "left"),
        P("CSB/ADDR", "D5", "input", "left"),
        P("SCLK/SCL", "E4", "input", "left"),
        P("FCLK", "E5", "input", "left"),
        P("TRIG", "F5", "input", "left"),
        P("SDI/SDA", "D4", "bidirectional", "left"),
        P("RLD_INV", "A3", "passive", "left"),
        P("CAPP", "B5", "passive", "left"),
        P("CAPN", "B6", "passive", "left"),
        P("RLD", "A4", "output", "right"),
        P("VMID_ECG", "B3", "output", "right"),
        P("VREF_ECG", "B4", "output", "right"),
        P("VREF_PPG", "C2", "output", "right"),
        P("INT1", "C4", "output", "right"),
        P("INT2", "C5", "output", "right"),
        P("SDO", "D3", "output", "right"),
        P("LED1_DRV", "E1", "output", "right"),
        P("LED2_DRV", "F1", "output", "right"),
        P("LED3_DRV", "E2", "output", "right"),
        P("LED4_DRV", "F2", "output", "right"),
        P("LED5_DRV", "E3", "output", "right"),
        P("LED6_DRV", "F3", "output", "right"),
    ]


def adi_afe_symbols(replace=True):
    write_symbols(
        "KiCADLib_Sensors.kicad_sym",
        [
            symbol(
                "MAX30009",
                "MAX30009",
                "KiCADLib_Sensors:ADI_MAX30009_WLP-25_2.03x2.03mm_Layout5x5_P0.4mm",
                "https://www.analog.com/en/products/max30009.html",
                "Ultra-low-power high-performance bioimpedance (BioZ) AFE, SPI/I2C, 25-bump WLP. "
                "Ball names from the MAX30009 datasheet pin configuration.",
                "Analog Devices (Maxim Integrated)",
                "MAX30009ENA+T",
                max30009_pins(),
                20.32,
                30.48,
                grid=True,
            ),
            symbol(
                "MAX86176",
                "MAX86176",
                "KiCADLib_Sensors:ADI_MAX86176_WLP-36_2.728x2.708mm_Layout6x6_P0.4mm",
                "https://www.analog.com/en/products/max86176.html",
                "Ultra-low-power optical PPG + ECG biometric AFE, SPI/I2C, 36-bump WLP. "
                "Ball names match the public SamacSys MAX86176ENX+T symbol.",
                "Analog Devices (Maxim Integrated)",
                "MAX86176ENX+T",
                max86176_pins(),
                22.86,
                35.56,
                grid=True,
            ),
        ],
        replace=replace,
    )


def adi_afe_parts(replace=True):
    adi_afe_footprints()
    adi_afe_symbols(replace=replace)


def main():
    replace = "--append" not in sys.argv[1:]
    if "--adi-afe" in sys.argv[1:]:
        adi_afe_parts(replace=replace)
        print("ADI AFE symbols and footprints written")
        return
    raytac_footprints()
    ic_footprints()
    adi_afe_parts(replace=replace)
    build_symbols(replace=replace)
    remove_obsolete()
    copy_steps()
    print("rev-c symbols and footprints written")


if __name__ == "__main__":
    main()
