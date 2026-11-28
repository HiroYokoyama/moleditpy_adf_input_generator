"""Offscreen smoke tests for the dialog (skipped without PySide6)."""

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from adf_input_generator.dialog import (  # noqa: E402
    AdfInputGeneratorDialog,
    atoms_from_context,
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
