"""Pure-Python generation of AMS input files for the ADF engine.

Only syntax verified against the official SCM documentation is emitted;
see design.md in the repository root for the verified keyword table and
the list of excluded features.

The modern (AMS2020+) input layout used here is:

    Task <task>
    System
      Atoms
        <element> <x> <y> <z>      (Angstrom)
      End
      Charge <n>                     (only when non-zero)
    End
    Properties                       (frequencies only)
      NormalModes Yes
    End
    GeometryOptimization             (only the options actually set)
      MaxIterations <n>
      Convergence
        Energy <e> / Gradients <g> / Step <s> / Quality <q>
      End
    End
    Engine ADF
      Basis
        Type <basis>
        Core <core>                  (only when not the Large default)
      End
      XC
        <category> <functional>
        DISPERSION <model>           (optional)
      End
      NumericalQuality <q>           (only when not the Normal default)
      Relativity                     (only when not scalar ZORA)
        Level <level>
        Formalism <formalism>
      End
      SCF                            (only when a value differs)
        Iterations <n>
        Converge <tol>
      End
      Excitations                    (TDDFT, only when requested)
        Lowest <n>
        OnlySing / OnlyTrip
      End
      Symmetry NoSym                 (optional)
      Unrestricted                   (only when multiplicity > 1)
      SpinPolarization <mult - 1>    (only when multiplicity > 1)
    EndEngine

There is no ``Task Frequencies`` in the AMS driver: the documented task
list is SinglePoint, GeometryOptimization, TransitionStateSearch, IRC,
PESScan, NEB, VibrationalAnalysis, MolecularDynamics, GCMC,
PESExploration and Replay.  Vibrational frequencies are requested with
``Properties NormalModes Yes`` (GUI name "Frequencies" in the AMS manual),
typically together with ``Task SinglePoint``.  AMS text input has no
terminator line; the file simply ends after ``EndEngine``.
"""

from dataclasses import dataclass
from typing import Optional

# Job names shown in the dialog.  "Frequencies" is a job of this plugin,
# not an AMS task keyword (see module docstring).
JOBS = ("SinglePoint", "GeometryOptimization", "Frequencies")

_TASK_FOR_JOB = {
    "SinglePoint": "SinglePoint",
    "GeometryOptimization": "GeometryOptimization",
    "Frequencies": "SinglePoint",
}

# ADF Slater-type basis sets: the full documented Basis Type list.
BASIS_TYPES = (
    "SZ",
    "DZ",
    "DZP",
    "TZP",
    "TZ2P",
    "QZ4P",
    "TZ2P-J",
    "QZ4P-J",
    "mTZ2P",
    "AUG/ASZ",
    "AUG/ADZ",
    "AUG/ADZP",
    "AUG/ATZP",
    "AUG/ATZ2P",
    "ET/ET-pVQZ",
    "ET/ET-QZ3P",
    "ET/ET-QZ3P-1DIFFUSE",
    "ET/ET-QZ3P-2DIFFUSE",
    "ET/ET-QZ3P-3DIFFUSE",
    "Corr/TZ3P",
    "Corr/QZ6P",
    "Corr/ATZ3P",
    "Corr/AQZ6P",
    "POLTDDFT/DZ",
    "POLTDDFT/DZP",
    "POLTDDFT/TZP",
)

# Basis Core frozen-core options; Large is the documented default.
BASIS_CORES = ("None", "Small", "Large")
DEFAULT_BASIS_CORE = "Large"

# Display name -> (XC subkey, functional token or None).  LibXC entries
# carry the "LibXC " display prefix and emit ``LibXC <name>``; they are
# handled separately because of their all-electron restriction.
_LDA = (
    "LDA (Xonly)",
    "LDA (Xalpha)",
    "LDA (VWN)",
    "LDA (PW92)",
)
_GGA = (
    "BP86",
    "PW91",
    "mPW",
    "PBE",
    "RPBE",
    "revPBE",
    "mPBE",
    "PBEsol",
    "HTBS",
    "BLYP",
    "OLYP",
    "OPBE",
    "BEE",
    "XLYP",
    "S12g",
    "KT1",
    "KT2",
    "LB94",
)
_HYBRID = (
    "B3LYP",
    "B3LYP*",
    "B1LYP",
    "KMLYP",
    "O3LYP",
    "X3LYP",
    "BHandH",
    "BHandHLYP",
    "B1PW91",
    "mPW1PW",
    "mPW1K",
    "PBE0",
    "OPBE0",
    "S12H",
)
_LIBXC = (
    "M06-L",
    "M11-L",
    "MN12-L",
    "MS0",
    "MS1",
    "MS2",
    "MVS",
    "PKZB",
    "HLE17",
    "M05",
    "M05-2X",
    "M06",
    "M06-2X",
    "M06-HF",
    "PW6B95",
    "TPSSH",
    "CAM-B3LYP",
    "HSE03",
    "HSE06",
    "WB97",
    "WB97X",
)

XC_FUNCTIONALS = {"HF": ("HartreeFock", None)}
for _name in _LDA:
    XC_FUNCTIONALS[_name] = ("LDA", _name[len("LDA ("):-1])
for _name in _GGA:
    XC_FUNCTIONALS[_name] = ("GGA", _name)
for _name in _HYBRID:
    XC_FUNCTIONALS[_name] = ("Hybrid", _name)
XC_FUNCTIONALS["TPSS"] = ("MetaGGA", "TPSS")
XC_FUNCTIONALS["TPSSh"] = ("MetaHybrid", "TPSSh")
# SSB-D is special: the GGA form is single-point/NMR only; geometry
# optimisations must use the MetaGGA form (see _xc_category).
XC_FUNCTIONALS["SSB-D"] = ("GGA", "SSB-D")
for _name in _LIBXC:
    XC_FUNCTIONALS[f"LibXC {_name}"] = ("LibXC", _name)


def _xc_category(xc, job):
    if xc == "SSB-D" and job == "GeometryOptimization":
        # The GGA form of SSB-D is single-point/NMR only; the manual
        # prescribes the MetaGGA form for geometry optimisations.
        return "MetaGGA"
    return XC_FUNCTIONALS[xc][0]


def needs_all_electron(xc, job):
    """True when the manual rules out frozen cores for this functional.

    The XC page says so for meta-GGAs, meta-hybrids and the MetaGGA form
    of SSB-D, and (before AMS2026) for every LibXC functional.
    """
    return _xc_category(xc, job) in ("LibXC", "MetaGGA", "MetaHybrid")


def uses_exact_exchange(xc, job):
    """True for Hartree-Fock and hybrids, where frozen cores are not recommended."""
    return _xc_category(xc, job) in ("HartreeFock", "Hybrid")


#: Formalisms that ADF has for all-electron single points only.
_X2C_FORMALISMS = ("X2C", "RA-X2C")


def job_notes(options):
    """Return remarks on a valid input that the user should read."""
    if options.basis_core != "None" and uses_exact_exchange(options.xc, options.job):
        return [
            f"{options.xc} uses Hartree-Fock exchange, for which the ADF manual does "
            "not recommend frozen cores: the frozen orbitals are left out of the "
            "exchange. Set Frozen core to None for an all-electron calculation."
        ]
    return []


# Display name -> line emitted inside the XC block (None = no line).
DISPERSIONS = {
    "None": None,
    "Grimme3 (D3)": "DISPERSION Grimme3",
    "Grimme3 BJDAMP (D3-BJ)": "DISPERSION Grimme3 BJDAMP",
    "Grimme4 (D4)": "Dispersion Grimme4",
    "dDsC": "DISPERSION dDsC",
    "UFF": "DISPERSION UFF",
    "MBD": "DISPERSION MBD",
    "DFT-D (old)": "DISPERSION",
}

NUMERICAL_QUALITIES = ("Basic", "Normal", "Good", "VeryGood", "Excellent")
DEFAULT_NUMERICAL_QUALITY = "Normal"

RELATIVITY_LEVELS = ("None", "Scalar", "Spin-Orbit")
RELATIVITY_FORMALISMS = ("ZORA", "Pauli", "X2C", "RA-X2C")
DEFAULT_RELATIVITY_LEVEL = "Scalar"
DEFAULT_RELATIVITY_FORMALISM = "ZORA"

GO_QUALITIES = ("VeryBasic", "Basic", "Normal", "Good", "VeryGood")

DEFAULT_SCF_ITERATIONS = 300
DEFAULT_SCF_CONVERGE = 1e-6


@dataclass
class AdfOptions:
    """Options for one AMS/ADF input file."""

    job: str = "SinglePoint"
    basis: str = "TZP"
    basis_core: str = DEFAULT_BASIS_CORE
    xc: str = "PBE"
    dispersion: str = "None"
    charge: int = 0
    multiplicity: int = 1
    symmetry_nosym: bool = True
    numerical_quality: str = DEFAULT_NUMERICAL_QUALITY
    relativity_level: str = DEFAULT_RELATIVITY_LEVEL
    relativity_formalism: str = DEFAULT_RELATIVITY_FORMALISM
    scf_iterations: int = DEFAULT_SCF_ITERATIONS
    scf_converge: float = DEFAULT_SCF_CONVERGE
    go_max_iterations: Optional[int] = None
    go_energy: Optional[float] = None
    go_gradients: Optional[float] = None
    go_step: Optional[float] = None
    go_quality: Optional[str] = None
    excitations: int = 0
    excitations_only_sing: bool = False
    excitations_only_trip: bool = False

    def validate(self):
        if self.job not in JOBS:
            raise ValueError(f"Unknown job: {self.job!r} (expected one of {JOBS})")
        if self.basis not in BASIS_TYPES:
            raise ValueError(
                f"Unknown basis type: {self.basis!r} (expected one of {BASIS_TYPES})"
            )
        if self.basis_core not in BASIS_CORES:
            raise ValueError(
                f"Unknown basis core: {self.basis_core!r} "
                f"(expected one of {BASIS_CORES})"
            )
        if self.xc not in XC_FUNCTIONALS:
            raise ValueError(
                f"Unknown XC functional: {self.xc!r} "
                f"(expected one of {tuple(XC_FUNCTIONALS)})"
            )
        if needs_all_electron(self.xc, self.job) and self.basis_core != "None":
            raise ValueError(
                f"{self.xc} requires an all-electron basis here: "
                "set Frozen core to None (it cannot be used with "
                "frozen cores)"
            )
        if self.dispersion not in DISPERSIONS:
            raise ValueError(
                f"Unknown dispersion: {self.dispersion!r} "
                f"(expected one of {tuple(DISPERSIONS)})"
            )
        if not isinstance(self.charge, int):
            raise ValueError("Charge must be an integer")
        if not isinstance(self.multiplicity, int) or self.multiplicity < 1:
            raise ValueError("Multiplicity must be a positive integer")
        if self.numerical_quality not in NUMERICAL_QUALITIES:
            raise ValueError(
                f"Unknown numerical quality: {self.numerical_quality!r} "
                f"(expected one of {NUMERICAL_QUALITIES})"
            )
        if self.relativity_level not in RELATIVITY_LEVELS:
            raise ValueError(
                f"Unknown relativity level: {self.relativity_level!r} "
                f"(expected one of {RELATIVITY_LEVELS})"
            )
        if self.relativity_formalism not in RELATIVITY_FORMALISMS:
            raise ValueError(
                f"Unknown relativity formalism: {self.relativity_formalism!r} "
                f"(expected one of {RELATIVITY_FORMALISMS})"
            )
        if self.relativity_formalism in _X2C_FORMALISMS and self.relativity_level != "None":
            if self.basis_core != "None":
                raise ValueError(
                    f"{self.relativity_formalism} requires an all-electron basis: "
                    "set Frozen core to None"
                )
            if self.job != "SinglePoint":
                raise ValueError(
                    f"{self.relativity_formalism} is available for the SinglePoint "
                    "job only, not for geometry optimizations or frequencies"
                )
        if not isinstance(self.scf_iterations, int) or self.scf_iterations < 1:
            raise ValueError("SCF iterations must be a positive integer")
        if not isinstance(self.scf_converge, (int, float)) or self.scf_converge <= 0:
            raise ValueError("SCF convergence must be a positive number")
        go_set = (
            self.go_max_iterations,
            self.go_energy,
            self.go_gradients,
            self.go_step,
            self.go_quality,
        )
        if any(value is not None for value in go_set):
            if self.job != "GeometryOptimization":
                raise ValueError(
                    "GeometryOptimization convergence options require "
                    "the GeometryOptimization job"
                )
            if self.go_max_iterations is not None and (
                not isinstance(self.go_max_iterations, int)
                or self.go_max_iterations < 1
            ):
                raise ValueError("MaxIterations must be a positive integer")
            for label, value in (
                ("Energy", self.go_energy),
                ("Gradients", self.go_gradients),
                ("Step", self.go_step),
            ):
                if value is not None and value <= 0:
                    raise ValueError(f"Convergence {label} must be positive")
            if self.go_quality is not None and self.go_quality not in GO_QUALITIES:
                raise ValueError(
                    f"Unknown convergence quality: {self.go_quality!r} "
                    f"(expected one of {GO_QUALITIES})"
                )
        if not isinstance(self.excitations, int) or self.excitations < 0:
            raise ValueError("Excitations must be a non-negative integer")
        if self.excitations_only_sing and self.excitations_only_trip:
            raise ValueError("OnlySing and OnlyTrip are mutually exclusive")


_ELEMENTS = (
    "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co "
    "Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb "
    "Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re "
    "Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es "
    "Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og"
).split()

#: Prefix of a ghost atom: basis functions without nucleus and electrons.
GHOST_PREFIX = "Gh."


def _check_electron_count(options, atoms):
    """Refuse a multiplicity that the number of electrons does not allow."""
    real = [atom[0] for atom in atoms if not atom[0].startswith(GHOST_PREFIX)]
    if not all(symbol in _ELEMENTS for symbol in real):
        return
    electrons = sum(_ELEMENTS.index(symbol) + 1 for symbol in real) - options.charge
    unpaired = options.multiplicity - 1
    if electrons < 0:
        raise ValueError(f"Charge {options.charge} removes more electrons than there are")
    if unpaired > electrons or (electrons - unpaired) % 2:
        raise ValueError(
            f"Multiplicity {options.multiplicity} is not possible with {electrons} "
            f"electrons (charge {options.charge})"
        )


def _validate_atoms(atoms):
    atoms = list(atoms)
    if not atoms:
        raise ValueError("At least one atom is required")
    checked = []
    for entry in atoms:
        symbol, x, y, z = entry
        element, prefix = symbol, ""
        if isinstance(symbol, str) and symbol.lower().startswith(GHOST_PREFIX.lower()):
            element, prefix = symbol[len(GHOST_PREFIX):], GHOST_PREFIX
        if (
            not isinstance(element, str)
            or not element.isalpha()
            or not 1 <= len(element) <= 2
        ):
            raise ValueError(f"Invalid element symbol: {symbol!r}")
        checked.append((prefix + element.capitalize(), float(x), float(y), float(z)))
    return checked


def _fmt(value):
    return f"{value:g}"


def _xc_lines(options):
    category = _xc_category(options.xc, options.job)
    token = XC_FUNCTIONALS[options.xc][1]
    lines = [f"    {category} {token}" if token else f"    {category}"]
    dispersion_line = DISPERSIONS[options.dispersion]
    if dispersion_line is not None:
        lines.append(f"    {dispersion_line}")
    return lines


def generate_input(atoms, options=None):
    """Return the AMS input text for *atoms* and *options*.

    *atoms* is a sequence of ``(symbol, x, y, z)`` tuples with coordinates
    in Angstrom.  *options* is an :class:`AdfOptions` instance.
    """
    if options is None:
        options = AdfOptions()
    options.validate()
    atoms = _validate_atoms(atoms)
    _check_electron_count(options, atoms)

    lines = [f"Task {_TASK_FOR_JOB[options.job]}", ""]
    lines.append("System")
    lines.append("  Atoms")
    for symbol, x, y, z in atoms:
        lines.append(f"    {symbol:<2} {x:>12.6f} {y:>12.6f} {z:>12.6f}")
    lines.append("  End")
    if options.charge != 0:
        lines.append(f"  Charge {options.charge}")
    lines.append("End")
    lines.append("")

    if options.job == "Frequencies":
        lines.append("Properties")
        lines.append("  NormalModes Yes")
        lines.append("End")
        lines.append("")

    if options.job == "GeometryOptimization" and (
        options.go_max_iterations is not None
        or options.go_energy is not None
        or options.go_gradients is not None
        or options.go_step is not None
        or options.go_quality is not None
    ):
        lines.append("GeometryOptimization")
        if options.go_max_iterations is not None:
            lines.append(f"  MaxIterations {options.go_max_iterations}")
        convergence = []
        if options.go_energy is not None:
            convergence.append(f"    Energy {_fmt(options.go_energy)}")
        if options.go_gradients is not None:
            convergence.append(f"    Gradients {_fmt(options.go_gradients)}")
        if options.go_step is not None:
            convergence.append(f"    Step {_fmt(options.go_step)}")
        if options.go_quality is not None:
            convergence.append(f"    Quality {options.go_quality}")
        if convergence:
            lines.append("  Convergence")
            lines.extend(convergence)
            lines.append("  End")
        lines.append("End")
        lines.append("")

    lines.append("Engine ADF")
    lines.append("  Basis")
    lines.append(f"    Type {options.basis}")
    if options.basis_core != DEFAULT_BASIS_CORE:
        lines.append(f"    Core {options.basis_core}")
    lines.append("  End")
    lines.append("  XC")
    lines.extend(_xc_lines(options))
    lines.append("  End")
    if options.numerical_quality != DEFAULT_NUMERICAL_QUALITY:
        lines.append(f"  NumericalQuality {options.numerical_quality}")
    if (
        options.relativity_level != DEFAULT_RELATIVITY_LEVEL
        or options.relativity_formalism != DEFAULT_RELATIVITY_FORMALISM
    ):
        lines.append("  Relativity")
        lines.append(f"    Level {options.relativity_level}")
        lines.append(f"    Formalism {options.relativity_formalism}")
        lines.append("  End")
    if (
        options.scf_iterations != DEFAULT_SCF_ITERATIONS
        or options.scf_converge != DEFAULT_SCF_CONVERGE
    ):
        lines.append("  SCF")
        lines.append(f"    Iterations {options.scf_iterations}")
        lines.append(f"    Converge {_fmt(options.scf_converge)}")
        lines.append("  End")
    if options.excitations > 0:
        lines.append("  Excitations")
        lines.append(f"    Lowest {options.excitations}")
        if options.excitations_only_sing:
            lines.append("    OnlySing")
        if options.excitations_only_trip:
            lines.append("    OnlyTrip")
        lines.append("  End")
    if options.symmetry_nosym:
        lines.append("  Symmetry NoSym")
    if options.multiplicity > 1:
        lines.append("  Unrestricted")
        lines.append(f"  SpinPolarization {options.multiplicity - 1}")
    lines.append("EndEngine")
    return "\n".join(lines) + "\n"


def parse_xyz_lines(text):
    """Parse ``El x y z`` lines (blank lines and ``#`` comments skipped).

    Returns a list of ``(symbol, x, y, z)`` tuples.  Raises ValueError
    naming the offending line when a line cannot be parsed.
    """
    atoms = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 4:
            raise ValueError(
                f"Line {lineno}: expected 'El x y z', got {raw!r}"
            )
        try:
            x, y, z = (float(parts[1]), float(parts[2]), float(parts[3]))
        except ValueError:
            raise ValueError(
                f"Line {lineno}: coordinates must be numbers, got {raw!r}"
            ) from None
        atoms.append((parts[0], x, y, z))
    return _validate_atoms(atoms)


def format_xyz_lines(atoms):
    """Format atoms as ``El x y z`` lines for the dialog's atom editor.

    Not validated: the user has to see an unusable atom to correct it.
    """
    return "\n".join(
        f"{symbol:<2} {x:>12.6f} {y:>12.6f} {z:>12.6f}"
        for symbol, x, y, z in atoms
    )
