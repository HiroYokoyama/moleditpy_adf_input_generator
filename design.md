# Design — ADF Input Generator v0.1.0

Scope rule: **famous features only, and only syntax verified against the
official SCM documentation** (scm.com). Everything not verified, or
verified but out of the famous scope, is listed under *Excluded* and is
not emitted by the generator.

## Verified syntax (what the generator emits)

| Item | Emitted form | Source |
|---|---|---|
| Overall layout | `Task` / `System` / `Engine ADF` … `EndEngine` in one text input; System, Task and Engine are the obligatory keys | AMS Input/Output doc; AMSification of ADF example (water optimization rewritten from ADF2019 to AMS2020 form) |
| Single point | `Task SinglePoint` | AMS keywords page: Task options list |
| Geometry optimization | `Task GeometryOptimization` | AMS keywords page; AMSification example |
| Frequencies | `Task SinglePoint` + `Properties` block with `NormalModes Yes` | AMS Vibrational Spectroscopy: normal modes requested via `Properties NormalModes`; "Typically used with Task SinglePoint…"; the key's GUI name is literally "Frequencies" |
| Atoms | `System` → `Atoms` → one `El x y z` line per atom, coordinates in Angstrom by default (`Atoms [Bohr]` is the marked alternative) | AMSification example; DFTB frequencies example (`Atoms [Bohr]`, `Charge -1`) |
| Total charge | `Charge <n>` inside `System` | DFTB frequencies example (`Charge -1`); Hybrid example (`Charge 1.0`); ADF COSMO page ("include the charge with the subkey CHARGE of the key SYSTEM in the AMS part") |
| Engine block | `Engine ADF` … `EndEngine` | AMSification example; PLAMS settings example |
| Basis set | `Basis` block with `Type <type>`; the full documented Type list (SZ, DZ, DZP, TZP, TZ2P, QZ4P, TZ2P-J, QZ4P-J, mTZ2P, AUG/ASZ…AUG/ATZ2P, ET/ET-pVQZ, ET/ET-QZ3P and its 1/2/3DIFFUSE variants, Corr/TZ3P, Corr/QZ6P, Corr/ATZ3P, Corr/AQZ6P, POLTDDFT/DZ, POLTDDFT/DZP, POLTDDFT/TZP) | ADF keywords page (Basis Type option list); Basis sets and atomic fragments page; AMSification example (`Type TZP`); ethylene ADF example (`Type DZP`) |
| Frozen core | `Basis` → `Core None / Small / Large` (GUI name "Frozen core"); Large is the documented default, so the line is emitted only for None/Small | ADF keywords page (Basis Core options, default Large); ADF COSMO example (`Core Small`) |
| XC block | `XC` block with one functional subkey line, plus an optional dispersion line | ADF Density Functionals (XC) page: "The key that controls the Density Functional is `XC`" |
| Hartree–Fock | `XC` → `HartreeFock` | XC page syntax block (`{HartreeFock}`) |
| LDA | `XC` → `LDA Xonly / Xalpha / VWN / PW92` | XC page LDA section (available LDA functionals list) |
| GGA | `XC` → `GGA <name>` for BP86, PW91, mPW, PBE, RPBE, revPBE, mPBE, PBEsol, HTBS, BLYP, OLYP, OPBE, BEE, XLYP, S12g, KT1, KT2, LB94 | XC page GGA list (each name listed verbatim) |
| SSB-D | `XC` → `GGA SSB-D` for single points; `XC` → `MetaGGA SSB-D` for geometry optimisations | XC page SSB-D entry: GGA form "only available for single-points (and NMR)"; optimisations use the `METAGGA SSB-D` form, all-electron basis only |
| Hybrid | `XC` → `Hybrid <name>` for B3LYP, B3LYP*, B1LYP, KMLYP, O3LYP, X3LYP, BHandH, BHandHLYP, B1PW91, mPW1PW, mPW1K, PBE0, OPBE0, S12H | XC page Hybrid list (each name listed verbatim); NH3 POLTDDFT example (`Hybrid B3LYP`) |
| Meta-GGA TPSS | `XC` → `MetaGGA TPSS` | XC page syntax (`{MetaGGA metagga}`) and introduction ("A meta-GGA (for example TPSS)") |
| Meta-hybrid TPSSh | `XC` → `MetaHybrid TPSSh` | XC page syntax (`{MetaHYBRID metahybrid}`) and introduction ("A meta-hybrid (for example TPSSh)") |
| LibXC | `XC` → `LibXC <name>` for M06-L, M11-L, MN12-L, MS0, MS1, MS2, MVS, PKZB, HLE17, M05, M05-2X, M06, M06-2X, M06-HF, PW6B95, TPSSH, CAM-B3LYP, HSE03, HSE06, WB97, WB97X; generator refuses frozen cores for these | XC page LibXC section: syntax ``LibXC functional``, worked example `LibXC BP86`, functional lists per class; "All electron basis sets should be used"; "The LibXC functionals can not be used icw frozen cores" |
| Dispersion | Inside `XC`: `DISPERSION Grimme3`, `DISPERSION Grimme3 BJDAMP`, `Dispersion Grimme4`, `DISPERSION dDsC`, `DISPERSION UFF`, `DISPERSION MBD`, plain `DISPERSION` (old DFT-D) | XC page syntax block and Dispersion corrections section (each form documented; Grimme3 PAR1=s6, PAR2=sr,6 / a1 for BJDAMP, PAR3=s8, PAR4=a2 — parameter overrides not exposed, predefined parametrisations are used) |
| Numerical quality | `NumericalQuality Basic / Normal / Good / VeryGood / Excellent` in `Engine ADF`; Normal is the documented default, emitted only when changed | ADF keywords page (NumericalQuality options, default Normal) |
| Relativity | `Relativity` block with `Level None / Scalar / Spin-Orbit` and `Formalism ZORA / Pauli / X2C / RA-X2C`; scalar ZORA is the default combination and is emitted only when changed | ADF keywords page (Relativity Formalism/Level options and defaults); ADF COSMO example (block form with Level/Formalism) |
| SCF tuning | `SCF` block with `Iterations <n>` (default 300) and `Converge <tol>` (default 1e-6); emitted only when a value differs | ADF SCF page (SCF block, Iterations/Converge subkeys and defaults) |
| Optimisation convergence | AMS-driver `GeometryOptimization` block with `MaxIterations <n>` and a `Convergence` sub-block (`Energy`, `Gradients`, `Step`, `Quality VeryBasic/Basic/Normal/Good/VeryGood/Custom`); emitted only for the optimisation job and only for values actually set | AMS Geometry Optimization page (block, Convergence subkeys with defaults Energy 1e-5, Gradients 0.001, Step 0.01 Å) |
| Excitations (TDDFT) | `Excitations` block in `Engine ADF` with `Lowest <n>`, `OnlySing`, `OnlyTrip` | ADF keywords page (Excitations block "Excitation energies: UV/Vis", Lowest default [10], OnlySing/OnlyTrip booleans). There is no literal `TDDFT` subkey in the block |
| No symmetry | `Symmetry NoSym` inside `Engine ADF` | ADF COSMO page (`Symmetry NOSYM` in the engine block; AMS input keys are case-insensitive) |
| Open shell | `Unrestricted` and `SpinPolarization <mult-1>` inside `Engine ADF` | PCCP bond-energy example (`spinpolarization 1`, `unrestricted` in `Engine ADF`) |

### Sources (scm.com, verbatim URLs)

- AMS keywords (Task options): https://www.scm.com/doc.2022/AMS/keywords.html
- AMS input/output (obligatory keys, task list): https://www.scm.com/doc.2022/AMS/Input_Output.html
- AMS vibrational spectroscopy (Properties NormalModes): https://www.scm.com/doc/AMS/Vibrational_Spectroscopy.html
- AMS geometry optimization (GeometryOptimization/Convergence): https://www.scm.com/doc.2024/AMS/Tasks/Geometry_Optimization.html
- AMSification of ADF in AMS2020: https://www.scm.com/doc/ADF/General/AMSification_of_ADF.html
- ADF keywords (Basis, NumericalQuality, Relativity, Excitations): https://www.scm.com/doc/ADF/keywords.html
- ADF basis sets and atomic fragments: https://www.scm.com/doc/ADF/Input/Basis_sets_and_atomic_fragments.html
- ADF density functionals (XC, LibXC, dispersion): https://www.scm.com/doc.2020/ADF/Input/Density_Functional.html
- ADF SCF: https://www.scm.com/doc.2020/ADF/Input/SCF.html
- Composing AMS input blocks with PLAMS Settings: https://www.scm.com/doc/PythonExamples/ams-settings-input/index.html
- Ethylene ADF frontier orbital comparison (worked inputs): https://www.scm.com/doc/PythonExamples/ethylene-orbital-gap-adf/index.html
- ADF COSMO calculation: https://www.scm.com/doc.2026/COSMO-RS/ADF_COSMO_calculation.html
- Example: bond energy analysis open-shell fragments PCCP: https://www.scm.com/doc/ADF/Examples/PCCP_Unr_BondEnergy.html?highlight=open+shell+fragment
- Example: frequencies OH− (System Charge, Atoms units): https://www.scm.com/doc/DFTB/Examples/FREQ_OHminus.html
- ADF FAQ (basis set nomenclature): https://www.scm.com/doc/ADF/FAQ.html

## Decisions forced by the documentation

- **No `Task Frequencies`.** The documented AMS Task options are
  GCMC, GeometryOptimization, IRC, MolecularDynamics, NEB, PESExploration,
  PESScan, Replay, SinglePoint, TransitionStateSearch and
  VibrationalAnalysis — "Frequencies" is not among them (it appears only
  as the GUI name of `Properties NormalModes`, and in the legacy ASE
  calculator's job list). The plugin's *Frequencies* job therefore emits
  `Task SinglePoint` + `Properties NormalModes Yes`, the documented
  combination. (`Task VibrationalAnalysis` exists but configures mode
  scanning/refinement/tracking utilities, not a plain frequency run, so
  it is not used.)
- **No input terminator.** AMS text input has no documented terminator
  line (no `%EndInput`); the file ends after `EndEngine`. The `eor`
  marker in SCM shell examples is the shell heredoc delimiter, not part
  of the input.
- **Defaults are not emitted.** Keys whose documented default equals the
  plugin default (`Basis Core Large`, `NumericalQuality Normal`,
  scalar-ZORA `Relativity`, `SCF Iterations 300 / Converge 1e-6`) are
  written only when the user changes them, keeping the common-case
  output identical to the original v0.1.0 scope.
- **LibXC and meta functionals force all-electron.** The XC page states
  that LibXC functionals (all of them before AMS2026) and meta-GGA /
  meta-hybrid functionals cannot be used with frozen cores, and that
  `MetaGGA SSB-D` requires an all-electron basis. For these the generator
  raises a clear error unless `Basis Core` is `None`, and the dialog
  switches the core to `None` automatically.
- **X2C and RA-X2C are for all-electron single points.** The Relativistic
  effects page: not implemented for frozen cores, optimizations,
  frequencies and NMR. The generator refuses the other combinations.
- **Hartree-Fock exchange with a frozen core gets a note, not a refusal.**
  The manual calls it "not recommended". Choosing Hartree-Fock or a hybrid
  sets the core to `None`; a frozen core chosen after that is kept, and the
  dialog says so below the preview.
- **Ghost atoms.** An atom labelled `C:` or `C-Bq` in the XYZ Editor is
  written as `Gh.C` (BSSE page) and adds no electrons. ADF then takes the
  all-electron basis of the chosen `Type` for it.

## House-convention alignment (non-Pro input generators)

Aligned with the existing simple (non-Pro) generators — the in-registry
single-file Psi4 / NWChem / MOPAC / PySCF generators and the remote
package CP2K generator (the closest structural analogue: a package in
its own repository, semver releases) — after reading their sources:

- **Metadata**: added `PLUGIN_CATEGORY = "Export"` (CP2K); the block
  already carried NAME / VERSION / AUTHOR / DESCRIPTION / TAGS /
  SUPPORTED_MOLEDITPY_VERSION (`>=5.0.0, <6.0.0`, the house value) /
  DEPENDENCIES / LICENSE. Version stays semver `0.1.0` like the remote
  generators (CP2K 0.12.0, QE 0.14.0, VASP 0.11.0); the calendar
  versions (`2026.11.14`) are used only by the in-registry single-file
  plugins.
- **Entry points**: `run(main_window)` added next to `initialize()`
  (CP2K pattern: the Export-menu entry and the automatic Plugins-menu
  `run` do not collide). `initialize()` now prefers
  `context.add_export_action("ADF Input (AMS)...", …)` (CP2K) and
  falls back to `add_menu_action("Extensions/ADF Input Generator", …)`
  for hosts without the Export API.
- **Molecule access**: `run()` reads `main_window.current_mol` and
  `main_window.current_file_path` (the in-registry pattern);
  `initialize()` goes through the context
  (`get_current_molecule()` / `current_molecule` /
  `get_main_window().current_mol`, CP2K's guarded order). The dialog
  constructor now takes `(context, parent, mol, filename)` like the
  house dialogs take `(parent, mol, filename)`.
- **Charge/multiplicity**: derived from the molecule on open — formal
  charge, and multiplicity from radical electrons with the parity
  correction — copying the Psi4/NWChem `calc_initial_charge_mult`
  logic.
- **Dialog chrome**: window title `f"{PLUGIN_NAME} v{PLUGIN_VERSION}"`
  (CP2K), `WindowMinMaxButtonsHint` + size grip (Psi4), QGroupBox
  sections ("Calculation Settings", "Molecular State" with the
  charge/multiplicity row, "Preview"), bold "Save Input File..."
  button (Psi4).
- **Save flow**: default file name is the current file's base name with
  the program extension, else `<prog>_job.<ext>` — here `adf_job.in`
  (house: `psi4_job.dat`, `nwchem_job.nw`, `mopac_job.mop`,
  `gamess_job.inp`); filter `ADF Input (*.in)`; success box
  `QMessageBox.information(..., "Success", f"File saved to {path}")`;
  the dialog stays open after saving. Files are written as UTF-8 with
  `\n` newlines.

Deliberately kept differences:

- **Package form, not a single file.** The in-registry simple
  generators are single `.py` files because they live inside the
  registry repository; the remote non-Pro generators (CP2K/QE/VASP)
  are packages in their own repositories, like this one. The
  pure-Python generator + tests architecture is kept.
- **Read-only preview.** The in-registry dialogs use an editable
  QTextEdit preview; CP2K's package dialog uses a read-only preview.
  This plugin follows CP2K: the *atom list* is the editable surface,
  and the preview always shows exactly what will be saved.
- **Dialog opens without a molecule.** The house dialogs warn "No
  molecule loaded." and return; this dialog still opens with an empty,
  editable atom list so an input can be authored from pasted
  coordinates. Molecule-derived atoms/charge/multiplicity are filled
  in whenever a molecule is available.
- **No presets / Job Manager submit (yet).** Psi4/NWChem carry a
  settings-JSON preset system and a "Submit to Cluster..." hand-off to
  the Job Manager plugin. Both are host-integration extras beyond the
  v0.1.0 input-generation scope of the other remote generators'
  first releases; noted as future work, not silently dropped.

## Excluded (verified but out of scope, or not verified)

- Solvation (COSMO): only the legacy `SOLVATION` block form is verified
  for the ADF engine (COSMO-RS worked example, with per-element `RADII`
  data); the modern structured `Solvation` block was confirmed only on
  the BAND engine's COSMO page, not for ADF — excluded rather than
  guessed.
- XC beyond the lists above: double hybrids (B2PLYP family, DSD/DOD),
  `MP2`/`RPA` post-SCF keys, model potentials (GRAC, SAOP; LB94 is
  included via the documented GGA list), RANGESEP/XCFun range
  separation, dispersion parameter overrides (PAR1–PAR4, D4 s6/s8/a1/a2
  — predefined parametrisations only), LibXC functionals beyond the
  famous subset listed (the page's list is explicitly "incomplete" and
  also allows any LibXC-library name, which this plugin does not
  free-form accept).
- Other AMS tasks (TransitionStateSearch, IRC, PESScan, NEB,
  MolecularDynamics, …), constraints, `GeometryOptimization` keys
  beyond convergence (method/optimizer selection), `Excitations` keys
  beyond Lowest/OnlySing/OnlyTrip, NMR and other properties, response
  properties. IR intensities need no key: they are produced together
  with `Properties NormalModes` and no separate documented switch was
  found, so none is emitted.
- Periodic systems / BAND engine, QM/MM (Hybrid engine), fragments and
  bond-energy analysis, per-fragment charges, fractional charges.
- `Task VibrationalAnalysis` and the mode-scanning/refinement/tracking
  utilities.
