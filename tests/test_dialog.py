"""Offscreen smoke tests for the dialog (skipped without PySide6)."""

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from adf_input_generator.dialog import (  # noqa: E402
    AdfInputGeneratorDialog,
    atoms_from_context,
    derive_charge_multiplicity,
)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_dialog_preview(app):
    dialog = AdfInputGeneratorDialog()
    dialog._atoms_edit.setPlainText("H 0 0 0\nH 0 0 0.74\n")
    text = dialog.preview_text()
    assert text.startswith("Task SinglePoint\n")
    assert "Engine ADF" in text
    dialog._job.setCurrentText("Frequencies")
    text = dialog.preview_text()
    assert "NormalModes Yes" in text


def test_dialog_invalid_atoms_show_error(app):
    dialog = AdfInputGeneratorDialog()
    dialog._atoms_edit.setPlainText("")
    assert dialog.preview_text().startswith("#")


class _FakePos:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z


class _FakeConformer:
    def GetAtomPosition(self, idx):
        return _FakePos(0.0, 0.0, float(idx))


class _FakeAtom:
    def __init__(self, idx, symbol):
        self._idx, self._symbol = idx, symbol

    def GetIdx(self):
        return self._idx

    def GetSymbol(self):
        return self._symbol


class _FakeMol:
    def GetConformers(self):
        return [_FakeConformer()]

    def GetAtoms(self):
        return [_FakeAtom(0, "O"), _FakeAtom(1, "H")]


class _FakeContext:
    def get_current_molecule(self):
        return _FakeMol()


def test_atoms_from_context_rdkit_like():
    atoms = atoms_from_context(_FakeContext())
    assert atoms == [("O", 0.0, 0.0, 0.0), ("H", 0.0, 0.0, 1.0)]


def test_atoms_from_context_without_molecule():
    assert atoms_from_context(object()) == []


def test_dialog_default_save_name(app):
    dialog = AdfInputGeneratorDialog()
    assert dialog.default_save_name() == "adf_job.in"
    dialog = AdfInputGeneratorDialog(filename="/tmp/water.xyz")
    assert dialog.default_save_name() == "water.in"


def test_dialog_libxc_switches_to_all_electron(app):
    dialog = AdfInputGeneratorDialog()
    dialog._atoms_edit.setPlainText("H 0 0 0\nH 0 0 0.74\n")
    dialog._xc.setCurrentText("LibXC M06-L")
    assert dialog._basis_core.currentText() == "None"
    assert "LibXC M06-L" in dialog.preview_text()


def test_dialog_advanced_options_reach_preview(app):
    dialog = AdfInputGeneratorDialog()
    dialog._atoms_edit.setPlainText("H 0 0 0\nH 0 0 0.74\n")
    dialog._dispersion.setCurrentText("Grimme3 BJDAMP (D3-BJ)")
    dialog._quality.setCurrentText("Good")
    dialog._excitations.setValue(5)
    text = dialog.preview_text()
    assert "DISPERSION Grimme3 BJDAMP" in text
    assert "NumericalQuality Good" in text
    assert "Lowest 5" in text


class _ChargedAtom(_FakeAtom):
    def __init__(self, idx, symbol, number, charge=0, radicals=0):
        super().__init__(idx, symbol)
        self._number, self._charge, self._radicals = number, charge, radicals

    def GetAtomicNum(self):
        return self._number

    def GetFormalCharge(self):
        return self._charge

    def GetNumRadicalElectrons(self):
        return self._radicals


class _ChargedMol(_FakeMol):
    """Like an RDKit Mol: only the atoms have GetFormalCharge()."""

    def __init__(self, *atoms):
        self._atoms = [_ChargedAtom(i, *atom) for i, atom in enumerate(atoms)]

    def GetAtoms(self):
        return self._atoms


H = ("H", 1)
AMMONIUM = _ChargedMol(("N", 7, 1), H, H, H, H)
HYDROXIDE = _ChargedMol(("O", 8, -1), H)
METHYL = _ChargedMol(("C", 6, 0, 1), H, H, H)
TRIPLET_O2 = _ChargedMol(("O", 8, 0, 1), ("O", 8, 0, 1))
WATER = _ChargedMol(("O", 8), H, H)


@pytest.mark.parametrize(
    "mol,expected",
    [
        (AMMONIUM, (1, 1)),
        (HYDROXIDE, (-1, 1)),
        (METHYL, (0, 2)),
        (TRIPLET_O2, (0, 3)),
        (WATER, (0, 1)),
    ],
)
def test_charge_and_multiplicity_reach_the_input(app, mol, expected):
    assert derive_charge_multiplicity(mol) == expected
    charge, multiplicity = expected
    dialog = AdfInputGeneratorDialog(mol=mol)
    text = dialog.preview_text()
    assert (f"  Charge {charge}\n" in text) == (charge != 0)
    assert (
        f"  Unrestricted\n  SpinPolarization {multiplicity - 1}\n" in text
    ) == (multiplicity > 1)
    assert dialog._charge_note.isHidden()
    dialog._charge.setValue(charge + 2)  # a typed value wins
    assert f"  Charge {charge + 2}\n" in dialog.preview_text()


@pytest.mark.parametrize(
    "smiles,expected",
    [
        ("C[NH3+]", (1, 1)),
        ("CC(=O)[O-]", (-1, 1)),
        ("[CH3]", (0, 2)),
        ("[O][O]", (0, 3)),
    ],
)
def test_charge_and_multiplicity_of_rdkit_molecules(smiles, expected):
    Chem = pytest.importorskip("rdkit.Chem")
    mol = Chem.AddHs(Chem.MolFromSmiles(smiles))
    assert derive_charge_multiplicity(mol) == expected


def test_dialog_says_when_the_charge_cannot_be_read(app):
    dialog = AdfInputGeneratorDialog(mol=_FakeMol())
    assert not dialog._charge_note.isHidden()
    assert AdfInputGeneratorDialog()._charge_note.isHidden()  # no molecule


@pytest.mark.parametrize("xc", ["TPSS", "TPSSh"])
def test_dialog_meta_functionals_switch_to_all_electron(app, xc):
    dialog = AdfInputGeneratorDialog(mol=WATER)
    dialog._xc.setCurrentText(xc)
    assert dialog._basis_core.currentText() == "None"
    assert "    Core None\n" in dialog.preview_text()


@pytest.mark.parametrize("job_first", [True, False])
def test_dialog_ssbd_optimization_switches_to_all_electron(app, job_first):
    dialog = AdfInputGeneratorDialog(mol=WATER)
    steps = [
        lambda: dialog._job.setCurrentText("GeometryOptimization"),
        lambda: dialog._xc.setCurrentText("SSB-D"),
    ]
    for step in steps if job_first else reversed(steps):
        assert dialog._basis_core.currentText() == "Large"
        step()
    text = dialog.preview_text()
    assert "    Core None\n" in text
    assert "    MetaGGA SSB-D\n" in text


def _labelled(smiles, index, label):
    Chem = pytest.importorskip("rdkit.Chem")
    from rdkit.Chem import AllChem

    mol = Chem.AddHs(Chem.MolFromSmiles(smiles))
    AllChem.EmbedMolecule(mol, randomSeed=42)
    mol.GetAtomWithIdx(index).SetProp("custom_symbol", label)
    return mol


@pytest.mark.parametrize("label", ["C:", "C-Bq"])
def test_ghost_atom_of_the_xyz_editor_is_written_as_a_ghost(app, label):
    dialog = AdfInputGeneratorDialog(mol=_labelled("C", 0, label))
    text = dialog.preview_text()
    assert "    Gh.C " in text
    assert "    C " not in text


def test_a_plain_custom_label_is_no_ghost(app):
    assert "    C  " in AdfInputGeneratorDialog(mol=_labelled("C", 0, "C1")).preview_text()


def test_dialog_opens_for_a_dummy_atom(app):
    Chem = pytest.importorskip("rdkit.Chem")
    dialog = AdfInputGeneratorDialog(mol=Chem.MolFromSmiles("*C"))
    assert dialog._atoms_edit.toPlainText().startswith("*")
    assert dialog.preview_text() == "# Invalid element symbol: '*'"


def test_dialog_notes_exact_exchange_with_a_frozen_core(app):
    dialog = AdfInputGeneratorDialog(mol=WATER)
    dialog._xc.setCurrentText("B3LYP")
    assert dialog._job_note.isHidden()
    dialog._basis_core.setCurrentText("Large")
    assert not dialog._job_note.isHidden()
    dialog._job.setCurrentText("GeometryOptimization")
    assert dialog._basis_core.currentText() == "Large"  # the user's choice


@pytest.mark.parametrize("xc", ["HF", "B3LYP", "PBE0"])
def test_dialog_exact_exchange_switches_to_all_electron(app, xc):
    dialog = AdfInputGeneratorDialog(mol=WATER)
    assert "Core" not in dialog.preview_text()
    dialog._xc.setCurrentText(xc)
    assert dialog._basis_core.currentText() == "None"
    assert "    Core None\n" in dialog.preview_text()


def test_dialog_x2c_switches_to_all_electron(app):
    dialog = AdfInputGeneratorDialog(mol=WATER)
    dialog._rel_formalism.setCurrentText("X2C")
    assert dialog._basis_core.currentText() == "None"
    assert "    Formalism X2C\n" in dialog.preview_text()
