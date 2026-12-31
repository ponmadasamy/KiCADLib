# KiCADLib

Industrial-standard KiCad 10 component library: schematic symbols, footprints, 3D model slot and
ISO 5457-style drawing-sheet templates, all plain-text and Git-friendly.

> Target: **KiCad 10.0.x** (files use the KiCad 9/10 S-expression formats: `.kicad_sym` v20241209,
> `.kicad_mod` v20241229, `.kicad_wks` v20220228, so they also open in KiCad 9).

## Repository layout

```
KiCADLib/
├── symbols/                     # one .kicad_sym per category
│   ├── KiCADLib_MCU_RF.kicad_sym
│   ├── KiCADLib_Power_PMIC.kicad_sym
│   ├── KiCADLib_Sensors.kicad_sym
│   ├── KiCADLib_Analog.kicad_sym
│   ├── KiCADLib_Memory_RTC.kicad_sym
│   ├── KiCADLib_Opto_Audio.kicad_sym
│   ├── KiCADLib_Connectors.kicad_sym
│   └── KiCADLib_Discrete.kicad_sym
├── footprints/                  # .pretty footprint libraries
│   ├── KiCADLib_Modules.pretty      # RF modules, custom IC packages (WLP, UQFN)
│   ├── KiCADLib_Sensors.pretty      # sensor packages (WLP, OESIP, LGA)
│   ├── KiCADLib_Connectors.pretty   # connectors, electromechanical parts, KM-20 pack
│   ├── KiCADLib_Opto_Audio.pretty   # LEDs, photodiodes, optical modules, buzzers
│   └── KiCADLib_Analog.pretty       # analog IC lands that are not taken from stock KiCad
├── 3dmodels/                    # STEP models (KiCADLib_<lib>.3dshapes/...), generated
├── SimulationModels/            # vendor SPICE and IBIS files, indexed in SimulationModels/README.md
├── tools/gen_3dmodels.py        # CadQuery generator for the simplified STEP models
├── tools/gen_revc.py            # rev-c symbol and footprint generator
├── templates/
│   ├── industrial_A4.kicad_wks
│   └── industrial_A3.kicad_wks
├── docs/STYLE_GUIDE.md          # schematic + library rules (read this first)
├── sym-lib-table                # template library tables using ${KICADLIB_DIR}
└── fp-lib-table
```

Symbols use standard KiCad footprints (`Package_SO:`, `Package_TO_SOT_SMD:`, `Package_SON:`, `Package_DFN_QFN:`,
`Package_LGA:`, `Diode_SMD:`) wherever an IPC-7351 footprint already ships with KiCad, and `KiCADLib_*`
footprints only for packages KiCad does not provide.

## Setup in KiCad 10

### Option A – standalone (global) library

1. Clone the repository, e.g. `git clone git@github.com:ponmadasamy/KiCADLib.git E:\KiCadLib`.
2. KiCad → **Preferences → Configure Paths…** → add `KICADLIB_DIR` = `E:\KiCadLib` (your clone path).
3. **Preferences → Manage Symbol Libraries → Global Libraries** → add each `symbols/*.kicad_sym`
   with path `${KICADLIB_DIR}/symbols/<name>.kicad_sym` (or copy the rows from `sym-lib-table`).
4. **Preferences → Manage Footprint Libraries → Global Libraries** → add each `footprints/*.pretty`
   with path `${KICADLIB_DIR}/footprints/<name>.pretty` (or copy the rows from `fp-lib-table`).
5. Schematic Setup → **Page Settings** / *Drawing sheet file* → `${KICADLIB_DIR}/templates/industrial_A4.kicad_wks`.

### Option B – Git submodule inside a project (recommended for reproducible releases)

```bash
cd <project-repo>
git submodule add git@github.com:ponmadasamy/KiCADLib.git libs/KiCADLib
git submodule update --init --recursive
```

Then either

* set `KICADLIB_DIR` once per machine in **Preferences → Configure Paths** (pointing at the submodule
  folder) and copy the rows from `sym-lib-table` / `fp-lib-table` into the project library tables, **or**
* copy `sym-lib-table` / `fp-lib-table` next to the `.kicad_pro` and replace `${KICADLIB_DIR}` with
  `${KIPRJMOD}/<relative path to libs/KiCADLib>` (e.g. `${KIPRJMOD}/../../libs/KiCADLib`), so anyone
  cloning the project gets zero broken links without any per-machine setup.

Pin the submodule to a tag for every hardware release (`git -C libs/KiCADLib checkout v1.0.0`).

## Naming conventions

| Item | Rule | Example |
|---|---|---|
| Symbol library | `KiCADLib_<Category>` | `KiCADLib_Sensors` |
| Symbol name | Manufacturer base part number; `/` replaced by `_` | `MCP7940N-E_MS` (Value `MCP7940N-E/MS`) |
| Footprint library | `KiCADLib_<Category>.pretty` | `KiCADLib_Modules.pretty` |
| Footprint name | `<Mfr>_<Package>-<Pins>_<Body>mm[_Layout][_P<pitch>mm]` (KLC style) | `Maxim_WLP-16_1.6x1.6mm_Layout4x4_P0.35mm` |
| 3D model | `3dmodels/<FootprintLib>.3dshapes/<Footprint>.step` | |
| Pin names | Exactly as in the manufacturer datasheet; active-low uses `~{NAME}` | `~{CS}`, `~{RESET}` |

Every symbol carries the mandatory BOM fields `Reference`, `Value`, `Footprint`, `Datasheet`,
`Manufacturer`, `MPN`, `Supplier_PN`, `DNP`, `Variant` (see `docs/STYLE_GUIDE.md`).

## Footprint status

Footprints whose land pattern could not yet be checked against a manufacturer drawing are marked
**PROVISIONAL** in their description and carry a `VERIFY LAND PATTERN` note on `Cmts.User`. Pad numbering
always matches the symbol, so schematics and netlists are correct; replace pad geometry from the vendor
drawing before releasing a PCB for fabrication.

Footprints whose pads were transcribed from a proven, fabricated production layout and cross-checked
against the manufacturer datasheet say so at the end of their description; they are not provisional.

## 3D models

Custom footprints reference their STEP file with a path relative to the footprint library:

```
../../3dmodels/<FootprintLib>.3dshapes/<Footprint>.step
```

KiCad resolves that path from the `.pretty` directory in the footprint library table, after the project
directory. Placing or updating the footprint therefore finds the model whether the table points at a
vendored checkout (`${KIPRJMOD}/../../lib/KiCADLib/footprints/...`, with `KICADLIB_DIR` unset) or at a
fixed checkout (`${KICADLIB_DIR}/footprints/...`, for example `E:\KiCadLib`). The model path does not
contain `KICADLIB_DIR`, so Update Footprint from Library does not copy that variable onto the board.
`KICADLIB_DIR` is still how Option A registers the symbol and footprint libraries. Stock KiCad models
(`${KICAD10_3DMODEL_DIR}/...`, including the `*_R2land` footprints) are unchanged. A file that already
exists at the same relative path from the project directory is found first and hides the library model.

These are simplified, coloured envelopes (body from the F.Fab outline, height from the datasheet or the
approximation stated in the footprint description, terminals and a pin-1 dot), good enough for
mechanical/collision checks and assembly renders. Regenerate with `python tools/gen_3dmodels.py`
(CadQuery 2.4+). Replace a file with the vendor STEP when one becomes available; keep the file name.

`3dmodels/KiCADLib_Fallback.3dshapes/` holds models for stock KiCad footprints that ship without one
(`python tools/gen_3dmodels.py --fallback`). `CM8V32768TA020125` references the crystal model the same
way, relative to its footprint library.

Raytac AN54LM-20A and AN7002Q use the vendor STEP files. Those models are Y-up, so the footprints
rotate them by 90 degrees about X and lift them by 0.81 mm so the module PCB sits on the board.

## Simulation models

`SimulationModels/SPICE/` and `SimulationModels/IBIS/` hold the TI model files listed in
`SimulationModels/README.md`. Attach an unencrypted SPICE or IBIS file in the schematic simulator;
the symbol libraries do not embed the models. The PCA9306 HSPICE files `PCA9306.inc` and
`pca9306_process.lib` are protected with `.prot FREELIB` and cannot run in KiCad or ngspice.
The TPD1E01B04DPL and TPD1E01B04DPY libraries are encrypted for PSpice 17.4 and are not KiCad
simulator models.

## Contributing

* One logical change per commit, [Conventional Commits](https://www.conventionalcommits.org/) messages
  (`feat(sym): add ...`, `fix(fp): correct pad pitch ...`, `docs: ...`, `chore: ...`).
* Open the library in KiCad 10 and run the Symbol/Footprint Editor checkers before committing.
* No project-specific or proprietary content in this repository.
