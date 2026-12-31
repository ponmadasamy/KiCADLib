# Simulation models

Vendor SPICE and IBIS files for parts in this library. These files are the
manufacturer models, copied from the TI literature packages below. They are
not rewritten for KiCad.

| Part | Kind | File | TI literature | Source |
|---|---|---|---|---|
| PCA9306 | IBIS | `IBIS/PCA9306.ibs` | SCPM002 | https://www.ti.com/lit/ibs/SCPM002 |
| PCA9306 | HSPICE | `SPICE/PCA9306.inc`, `SPICE/pca9306_process.lib`, `SPICE/tssop8.pkg`, `SPICE/PCA9306_test.sp` | SCEJ212 | https://www.ti.com/lit/zip/SCEJ212 |
| ADS1115 | IBIS | `IBIS/ADS1115.ibs` | SBAM025 | https://www.ti.com/lit/zip/SBAM025 |
| ADS1292R, ADS1298, ADS1298R | IBIS | `IBIS/ADS129x.ibs` | SBAM163 | https://www.ti.com/lit/zip/SBAM163 |
| HDC2080 | IBIS | `IBIS/HDC2080.ibs` | SNAM225 | https://www.ti.com/lit/zip/SNAM225 |
| LMP91000 | PSpice | `SPICE/LMP91000.lib` | SNAM018, SNAM258 | https://www.ti.com/lit/zip/SNAM018, https://www.ti.com/lit/zip/SNAM258 |
| TL331 | PSpice | `SPICE/TL331.lib` | SLVM937 | https://www.ti.com/lit/zip/SLVM937 |
| LMV321A | PSpice | `SPICE/LMV321A.lib` | SLOM448 | https://www.ti.com/lit/zip/SLOM448 |
| OPA358 | PSpice | `SPICE/OPA358.lib` | SBOC061 | https://www.ti.com/lit/zip/SBOC061 |
| INA122 | PSpice | `SPICE/INA122.lib` | SBOMCD7 | https://www.ti.com/lit/zip/SBOMCD7 |
| TPD1E01B04 | IBIS | `IBIS/TPD1E01B04.ibs` | SLVMBL8 | https://www.ti.com/lit/zip/SLVMBL8 |
| TPD1E01B04DPL | PSpice | `SPICE/TPD1E01B04DPL.lib` | SLVMDK6 | https://www.ti.com/lit/zip/SLVMDK6 |
| TPD1E01B04DPY | PSpice | `SPICE/TPD1E01B04DPY.lib` | SLVMDK7 | https://www.ti.com/lit/zip/SLVMDK7 |

Notes:

* `ADS1115.ibs` is TI's `ads1x1x.ibs` and includes ADS1115 DGS and RUG components.
* `ADS129x.ibs` is the SBAM163 family file and includes ADS1292R PBS, ADS1298 PAG, and ADS1298R NFBGA.
* SNAM018 and SNAM258 contain the same LMP91000 netlist; one copy is stored.
* The TL331 package from TI is labelled with an LM2903B source line. Use it as shipped by TI for SLVM937.
* SLOM448 contains only `.subckt LMV321A`. That file is the TI LMV321A model, not an LMV321 model. The LMV321 symbol is the older device; TI points to LMV321A as the upgraded amplifier.
* `PCA9306.inc` includes `tssop8.pkg` and `pca9306_process.lib`, which are the filenames in SCEJ212. `PCA9306_test.sp` is TI's deck as shipped: the wrapper include is commented out, and `RLOAD` returns to a `VCC` node that the deck does not drive.
* `PCA9306.inc` and `pca9306_process.lib` are HSPICE files protected with `.prot FREELIB`. The PCA9306 die model and all three process sections are encoded, so KiCad and ngspice cannot run this model set. Use HSPICE.
* `TPD1E01B04DPL.lib` and `TPD1E01B04DPY.lib` are encrypted PSpice 17.4 libraries. KiCad's simulator needs an unencrypted model, so these two files are for PSpice 17.4.
* `IBIS/TPD1E01B04.ibs` is TI SLVMBL8 stored unchanged, including `[GND Clamp Reference] -3.3`.
* No SPICE or IBIS model is stored for the Raytac modules, ST sensors, Melexis MLX90632, or Infineon IM69D130. Those vendors did not publish a model in the packages fetched for this library.
