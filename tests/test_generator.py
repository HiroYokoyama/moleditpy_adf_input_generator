"""Golden tests for the pure-Python AMS/ADF input generator."""

import pytest

from adf_input_generator.generator import (
    AdfOptions,
    generate_input,
    parse_xyz_lines,
)

WATER = [
    ("O", 0.0, 0.0, 0.1173),
    ("H", 0.0, 0.7572, -0.4692),
    ("H", 0.0, -0.7572, -0.4692),
]

HYDROXIDE = [
    ("O", 0.0, 0.0, 0.0),
    ("H", 0.0, 0.0, 0.97),
]


def test_single_point_golden():
    text = generate_input(WATER, AdfOptions())
    assert text == (
        "Task SinglePoint\n"
        "\n"
        "System\n"
        "  Atoms\n"
        "    O      0.000000     0.000000     0.117300\n"
        "    H      0.000000     0.757200    -0.469200\n"
        "    H      0.000000    -0.757200    -0.469200\n"
        "  End\n"
        "End\n"
        "\n"
        "Engine ADF\n"
        "  Basis\n"
        "    Type TZP\n"
        "  End\n"
        "  XC\n"
        "    GGA PBE\n"
        "  End\n"
        "  Symmetry NoSym\n"
        "EndEngine\n"
    )


def test_geometry_optimization_charged_bp86():
    text = generate_input(
        HYDROXIDE,
        AdfOptions(
            job="GeometryOptimization", basis="DZP", xc="BP86", charge=-1
        ),
    )
    assert text.startswith("Task GeometryOptimization\n")
    assert "  Charge -1\n" in text
    assert "    Type DZP\n" in text
    assert "    GGA BP86\n" in text
    assert "Properties" not in text


def test_frequencies_use_single_point_plus_normal_modes():
    text = generate_input(
        WATER, AdfOptions(job="Frequencies", basis="TZ2P", xc="B3LYP")
    )
    # There is no "Task Frequencies" in the AMS driver; frequencies are
    # requested as Properties NormalModes with a single-point task.
    assert "Task Frequencies" not in text
    assert text.startswith("Task SinglePoint\n")
    assert "Properties\n  NormalModes Yes\nEnd\n" in text
    assert "    Hybrid B3LYP\n" in text
    assert "    Type TZ2P\n" in text


def test_neutral_system_omits_charge():
    text = generate_input(WATER, AdfOptions(charge=0))
    assert "Charge" not in text


def test_hartree_fock_xc():
    text = generate_input(WATER, AdfOptions(xc="HF"))
    assert "    HartreeFock\n" in text


def test_lda_and_meta_functionals():
    assert "    LDA VWN\n" in generate_input(WATER, AdfOptions(xc="LDA (VWN)"))
    assert "    MetaGGA TPSS\n" in generate_input(
        WATER, AdfOptions(xc="TPSS", basis_core="None")
    )
    assert "    MetaHybrid TPSSh\n" in generate_input(
        WATER, AdfOptions(xc="TPSSh", basis_core="None")
    )
    assert "    Hybrid PBE0\n" in generate_input(WATER, AdfOptions(xc="PBE0"))
    assert "    GGA BLYP\n" in generate_input(WATER, AdfOptions(xc="BLYP"))


def test_open_shell_emits_unrestricted_and_spin_polarization():
    text = generate_input(WATER, AdfOptions(multiplicity=3))
    assert "  Unrestricted\n" in text
    assert "  SpinPolarization 2\n" in text


def test_closed_shell_omits_spin_keys():
    text = generate_input(WATER, AdfOptions(multiplicity=1))
    assert "Unrestricted" not in text
    assert "SpinPolarization" not in text


def test_symmetry_can_be_omitted():
    text = generate_input(WATER, AdfOptions(symmetry_nosym=False))
    assert "Symmetry" not in text


def test_all_basis_types():
    for basis in ("DZ", "DZP", "TZP", "TZ2P"):
        assert f"    Type {basis}\n" in generate_input(
            WATER, AdfOptions(basis=basis)
        )


def test_validation_errors():
    with pytest.raises(ValueError):
        generate_input([], AdfOptions())
    with pytest.raises(ValueError):
        generate_input(WATER, AdfOptions(job="FrequenciesTask"))
    with pytest.raises(ValueError):
        generate_input(WATER, AdfOptions(basis="6-31G"))
    with pytest.raises(ValueError):
        generate_input(WATER, AdfOptions(xc="wB97X-D"))
    with pytest.raises(ValueError):
        generate_input(WATER, AdfOptions(multiplicity=0))
    with pytest.raises(ValueError):
        generate_input([("Xx1", 0.0, 0.0, 0.0)], AdfOptions())


def test_parse_xyz_lines_roundtrip():
    atoms = parse_xyz_lines("O 0 0 0.1173\n\n# comment\nH 0 0.7572 -0.4692\n")
    assert atoms == [("O", 0.0, 0.0, 0.1173), ("H", 0.0, 0.7572, -0.4692)]


def test_parse_xyz_lines_errors():
    with pytest.raises(ValueError):
        parse_xyz_lines("O 0 0\n")
    with pytest.raises(ValueError):
        parse_xyz_lines("O a b c\n")
    with pytest.raises(ValueError):
        parse_xyz_lines("")


# --- Expansion (famous features, SCM-documented) ---


def test_basis_core_emitted_only_when_not_default():
    assert "Core" not in generate_input(WATER, AdfOptions())
    text = generate_input(WATER, AdfOptions(basis_core="None"))
    assert "    Core None\n" in text
    text = generate_input(WATER, AdfOptions(basis_core="Small"))
    assert "    Core Small\n" in text
    with pytest.raises(ValueError):
        generate_input(WATER, AdfOptions(basis_core="Medium"))


def test_expanded_basis_types():
    for basis in ("SZ", "QZ4P", "AUG/ATZP", "ET/ET-QZ3P-1DIFFUSE", "Corr/TZ3P"):
        assert f"    Type {basis}\n" in generate_input(
            WATER, AdfOptions(basis=basis)
        )


def test_expanded_functionals():
    cases = {
        "LDA (Xonly)": "    LDA Xonly\n",
        "LDA (PW92)": "    LDA PW92\n",
        "PW91": "    GGA PW91\n",
        "revPBE": "    GGA revPBE\n",
        "S12g": "    GGA S12g\n",
        "B3LYP*": "    Hybrid B3LYP*\n",
        "mPW1K": "    Hybrid mPW1K\n",
        "S12H": "    Hybrid S12H\n",
    }
    for name, line in cases.items():
        assert line in generate_input(WATER, AdfOptions(xc=name)), name


def test_ssbd_form_depends_on_job():
    sp = generate_input(WATER, AdfOptions(xc="SSB-D"))
    assert "    GGA SSB-D\n" in sp
    opt = generate_input(
        WATER,
        AdfOptions(
            xc="SSB-D", job="GeometryOptimization", basis_core="None"
        ),
    )
    assert "    MetaGGA SSB-D\n" in opt


@pytest.mark.parametrize(
    "xc,job",
    [
        ("TPSS", "SinglePoint"),
        ("TPSSh", "SinglePoint"),
        ("SSB-D", "GeometryOptimization"),
    ],
)
def test_meta_functionals_refuse_frozen_cores(xc, job):
    for core in ("Small", "Large"):
        with pytest.raises(ValueError, match="all-electron"):
            generate_input(WATER, AdfOptions(xc=xc, job=job, basis_core=core))
    text = generate_input(WATER, AdfOptions(xc=xc, job=job, basis_core="None"))
    assert "    Core None\n" in text


def test_libxc_requires_all_electron_basis():
    text = generate_input(
        WATER, AdfOptions(xc="LibXC M06-L", basis_core="None")
    )
    assert "    LibXC M06-L\n" in text
    assert "    Core None\n" in text
    with pytest.raises(ValueError):
        generate_input(WATER, AdfOptions(xc="LibXC M06-L"))
    text = generate_input(
        WATER, AdfOptions(xc="LibXC CAM-B3LYP", basis_core="None")
    )
    assert "    LibXC CAM-B3LYP\n" in text


def test_dispersion_inside_xc_block():
    text = generate_input(WATER, AdfOptions(dispersion="Grimme3 BJDAMP (D3-BJ)"))
    assert "  XC\n    GGA PBE\n    DISPERSION Grimme3 BJDAMP\n  End\n" in text
    text = generate_input(WATER, AdfOptions(dispersion="Grimme4 (D4)"))
    assert "    Dispersion Grimme4\n" in text
    assert "DISPERSION" not in generate_input(WATER, AdfOptions())


def test_numerical_quality_only_when_not_default():
    assert "NumericalQuality" not in generate_input(WATER, AdfOptions())
    text = generate_input(WATER, AdfOptions(numerical_quality="Good"))
    assert "  NumericalQuality Good\n" in text


def test_relativity_block_only_when_not_scalar_zora():
    assert "Relativity" not in generate_input(WATER, AdfOptions())
    text = generate_input(WATER, AdfOptions(relativity_level="None"))
    assert "  Relativity\n    Level None\n    Formalism ZORA\n  End\n" in text
    text = generate_input(WATER, AdfOptions(relativity_level="Spin-Orbit"))
    assert "    Level Spin-Orbit\n" in text


def test_scf_block_only_when_changed():
    assert "  SCF\n" not in generate_input(WATER, AdfOptions())
    text = generate_input(WATER, AdfOptions(scf_iterations=100))
    assert "  SCF\n    Iterations 100\n    Converge 1e-06\n  End\n" in text
    text = generate_input(WATER, AdfOptions(scf_converge=1e-8))
    assert "    Converge 1e-08\n" in text


def test_geometry_optimization_convergence_block():
    text = generate_input(
        WATER,
        AdfOptions(
            job="GeometryOptimization",
            go_max_iterations=50,
            go_energy=1e-6,
            go_quality="Good",
        ),
    )
    assert (
        "GeometryOptimization\n"
        "  MaxIterations 50\n"
        "  Convergence\n"
        "    Energy 1e-06\n"
        "    Quality Good\n"
        "  End\n"
        "End\n"
    ) in text
    with pytest.raises(ValueError):
        generate_input(WATER, AdfOptions(go_max_iterations=10))


def test_excitations_block():
    text = generate_input(
        WATER, AdfOptions(excitations=10, excitations_only_sing=True)
    )
    assert "  Excitations\n    Lowest 10\n    OnlySing\n  End\n" in text
    assert "Excitations" not in generate_input(WATER, AdfOptions())
    with pytest.raises(ValueError):
        generate_input(
            WATER,
            AdfOptions(
                excitations=5,
                excitations_only_sing=True,
                excitations_only_trip=True,
            ),
        )
