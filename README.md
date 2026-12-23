# MoleditPy ADF Input Generator

[![Python CI](https://github.com/HiroYokoyama/moleditpy_adf_input_generator/actions/workflows/tests.yml/badge.svg)](https://github.com/HiroYokoyama/moleditpy_adf_input_generator/actions/workflows/tests.yml)
[![GitHub tag](https://img.shields.io/github/v/tag/HiroYokoyama/moleditpy_adf_input_generator?label=version)](https://github.com/HiroYokoyama/moleditpy_adf_input_generator/tags)
[![GitHub Downloads](https://img.shields.io/github/downloads/HiroYokoyama/moleditpy_adf_input_generator/total)](https://github.com/HiroYokoyama/moleditpy_adf_input_generator/releases)

A [MoleditPy](https://github.com/HiroYokoyama/python_molecular_editor) plugin that
writes **AMS input files for the [ADF](https://www.scm.com/product/adf/) engine** from the molecule currently
open in MoleditPy, with a live preview of the complete input before you
save.

The generated input uses the modern AMS driver format (ADF as an engine
of AMS, as required since AMS2020): a `Task` line, a `System` block with
the atoms and total charge, and an `Engine ADF` block with the basis set
and XC functional. Only syntax verified against the official SCM
documentation is emitted — see [design.md](design.md) for the verified
keyword table, the list of features deliberately left out, and how this
plugin's conventions were aligned with the existing non-Pro input
generators.

## What it does

- **Jobs** — single point, geometry optimization, and frequencies.
  Frequencies are written the documented AMS way: `Task SinglePoint`
  plus `Properties NormalModes Yes` — there is no `Task Frequencies`
  keyword in the AMS driver
- **Basis sets** — the full documented ADF Slater-type list (SZ, DZ,
  DZP, TZP, TZ2P, QZ4P, the AUG/, ET/, Corr/ and POLTDDFT/ families),
  with the frozen-core setting (`Basis Core None / Small / Large`)
- **XC functionals** — Hartree-Fock, LDA (Xonly / Xalpha / VWN / PW92),
  the documented GGA list (BP86, PBE, BLYP, revPBE, RPBE, OPBE, S12g,
  SSB-D, …), hybrids (B3LYP, PBE0, BHandHLYP, mPW1K, S12H, …), TPSS /
  TPSSh, and a famous LibXC subset (M06-L, M06, M06-2X, CAM-B3LYP,
  HSE06, WB97X, …). LibXC selections, TPSS, TPSSh and an SSB-D
  optimization automatically switch to an all-electron basis, as the
  manual requires
- **Dispersion** — Grimme3 (D3), Grimme3 BJDAMP (D3-BJ), Grimme4 (D4),
  dDsC, UFF, MBD, or the old DFT-D, inside the `XC` block
- **Charge and multiplicity** are read straight from the molecule; open
  shells get `Unrestricted` + `SpinPolarization`, and `Symmetry NoSym`
  is optional
- **Advanced settings** — `NumericalQuality`, the `Relativity` block
  (ZORA scalar is the default and is only written when changed), SCF
  iterations/convergence, geometry-optimization convergence
  (`GeometryOptimization` / `Convergence`), and TDDFT excitation counts
  (`Excitations` with `Lowest`, `OnlySing`, `OnlyTrip`)
- Live preview; the atom list stays editable in the dialog, so the
  input can also be produced or fixed without a loaded molecule

## Install

Plugin Manager → install from the MoleditPy plugin registry, or drop
the `adf_input_generator` folder into your MoleditPy plugins directory.

## Use

**File → Export → ADF Input (AMS)...** (also listed in the Plugins menu)

1. Load or draw a molecule in MoleditPy.
2. Open the dialog; pick job, basis set and XC functional, and adjust
   charge/multiplicity if needed.
3. Check the preview and save the input (default name: the current
   file's base name with `.in`, or `adf_job.in`).
4. Run it with AMS, e.g. `$AMSBIN/ams < adf_job.in` in a job directory.

Running the calculation requires a licensed AMS/ADF installation from
SCM; this plugin only writes input files and does not bundle or call
AMS.

## Development

```bash
python -m pytest tests/
```

The generator core (`adf_input_generator/generator.py`) is pure Python
with golden-file style tests; the Qt dialog is covered by offscreen
smoke tests that skip when PySide6 is unavailable.

Releases are built by the Release workflow (`workflow_dispatch` with a
version, or a `v*.*.*` tag): `scripts/release_common.py` verifies that
the version matches `PLUGIN_VERSION`, builds
`adf_input_generator_<version>.zip` and publishes the GitHub release.

## License

LGPL-3.0-or-later. See `LICENSE`, `COPYING` and `LICENSING.md`.
