# KiCADLib Style Guide (KiCad 10)

A concise industrial standard for schematics and library parts. Applies to every symbol, footprint and
schematic that uses this library.

## 1. Sheet templates

| Template | Paper | Zones | Use |
|---|---|---|---|
| `templates/industrial_A4.kicad_wks` | A4 landscape | columns 1–6, rows A–D | default for functional-block sheets |
| `templates/industrial_A3.kicad_wks` | A3 landscape | columns 1–6, rows A–D | dense sheets (MCU, PMIC, connectors) |

Frame: 10 mm margins, 4 mm zone band, column numbers left→right, row letters top→bottom (ISO 5457 style),
so any item can be referenced as e.g. *"see B4"*.

Title block (bottom right, 140 × 40 mm) – fill in **Schematic Setup → Page Settings**:

| Title block field | KiCad source |
|---|---|
| Company | Company |
| Title | Title |
| Project | project name (automatic) |
| Sheet name / File | automatic |
| Doc No | Comment 1 |
| Drawn By | Comment 2 |
| Checked By | Comment 3 |
| Status (DRAFT / REVIEW / RELEASED) | Comment 4 |
| Approved By | Comment 5 |
| Rev | Revision |
| Date | Issue Date (ISO 8601, `YYYY-MM-DD`) |
| Sheet X of Y / Size / KiCad version | automatic |

## 2. Text sizes

| Item | Size |
|---|---|
| Pin names and pin numbers | 1.27 mm (50 mil) |
| Net labels, global/hierarchical labels | 1.27 mm (50 mil) |
| Reference designators and values | 1.27 mm (50 mil) |
| Notes / annotations | 1.27 mm (50 mil), italic for notes |
| Block headers (functional block titles) | 2.54 mm (100 mil), bold |
| Title-block title | 2.5 mm bold |

Font: KiCad default stroke font only (portable, prints identically everywhere).

## 3. Colour scheme (print-ready, high-contrast light theme)

Use the built-in **"KiCad Default"** light theme as the base and keep these roles:

| Element | Colour |
|---|---|
| Background | white |
| Wires / buses | dark green / dark blue, 0.152 mm (6 mil) wires, 0.305 mm buses |
| Symbol body outline | dark red (maroon), 0.254 mm |
| Symbol body fill | pale yellow ("background" fill) |
| Pins, pin numbers | dark red |
| Labels (local / global / hierarchical) | dark blue / dark brown |
| Power symbols | dark red |
| Notes, block frames | grey (dashed graphic rectangles for functional blocks) |
| No-connect flags | blue |

Plot PDFs in colour; they must stay readable when printed in greyscale.

## 4. Symbol rules

* **Grid:** 2.54 mm (100 mil). All pin ends on the grid; pin length 2.54 mm.
* **Pin placement:** inputs **left**, outputs **right**, power **top**, ground **bottom**;
  bidirectional buses grouped by function (gaps between groups).
* **Body:** plain rectangle, 0.254 mm outline, background fill, origin at body centre.
  Discretes (BJT, MOSFET, diode, switch) use standard IEC-style graphics.
* **Pin electrical types:** `input`, `output`, `bidirectional`, `tri_state`, `open_collector`,
  `power_in`, `power_out`, `passive`, `no_connect` – chosen per datasheet so ERC is meaningful.
  Multiple pins of the same output rail: one `power_out`, the rest `passive` (avoids power-out conflicts).
* **Pin names** exactly as in the datasheet; active-low as `~{NAME}`; BGA/WLP balls use the ball
  name as the pin number (e.g. `A1`, `1A`).
* **Mandatory fields on every symbol** (hidden except Reference/Value):

| Field | Content |
|---|---|
| `Reference` | designator prefix (`U`, `Q`, `D`, `J`, `SW`, `LS`, `LD`) |
| `Value` | orderable base part number |
| `Footprint` | `KiCADLib_*:<name>` or a standard KiCad 10 footprint |
| `Datasheet` | manufacturer URL |
| `Manufacturer` | manufacturer name |
| `MPN` | full orderable manufacturer part number |
| `Supplier_PN` | distributor part number (LCSC / DigiKey / Mouser) – filled per project |
| `DNP` | `No` / `Yes` (mirror of KiCad's native *Do not populate* attribute) |
| `Variant` | `Common` or the assembly-variant name(s) the part is fitted in |

## 5. Footprint rules

* IPC-7351 naming and density level N; units mm.
* Layers: copper pads, `F.SilkS` outline (0.12 mm, never over pads) with pin-1 dot,
  `F.Fab` body outline (0.10 mm) with pin-1 chamfer and `${REFERENCE}`, `F.CrtYd` rectangle
  (0.05 mm, 0.25 mm clearance, 0.01 mm grid).
* Pad numbers identical to symbol pin numbers. Mechanical pads use `MP`.
* Provisional footprints are labelled in the description and on `Cmts.User`; they must be checked
  against the manufacturer drawing before fabrication.
* A custom 3D model is one `(model "../../3dmodels/<FootprintLib>.3dshapes/<Footprint>.step" ...)`
  entry, relative to the `.pretty` directory. Do not put `${KICADLIB_DIR}` in the model path.
  Stock KiCad models, including `*_R2land` footprints, keep `${KICAD10_3DMODEL_DIR}`.

## 6. Schematic drawing rules

* Hierarchical sheets per functional block; left-to-right signal flow.
* Power symbols point up, ground symbols point down.
* No four-way junctions; junction dots on every T.
* Meaningful net names (`I2C1_SDA`, `+3V3_ANA`); no default `Net-(…)` names on interface nets.
* Unused pins get explicit no-connect flags.

## 7. Release gate

* **ERC: zero errors** (warnings reviewed and justified in the review notes) before any commit
  tagged as a release.
* Symbol/Footprint Editor checks clean for every new or changed part.
* Library changes released with a Git tag (`vMAJOR.MINOR.PATCH`); projects pin the tag.
