"""Qt dialog for the ADF Input Generator plugin."""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from . import PLUGIN_NAME, PLUGIN_VERSION
from .generator import (
    BASIS_CORES,
    BASIS_TYPES,
    DISPERSIONS,
    GO_QUALITIES,
    JOBS,
    NUMERICAL_QUALITIES,
    RELATIVITY_FORMALISMS,
    RELATIVITY_LEVELS,
    GHOST_PREFIX,
    XC_FUNCTIONALS,
    AdfOptions,
    format_xyz_lines,
    generate_input,
    job_notes,
    needs_all_electron,
    uses_exact_exchange,
    parse_xyz_lines,
)


def molecule_from_context(context):
    """Best-effort current molecule object from a plugin context.

    Tries ``get_current_molecule()`` first, then a ``current_molecule``
    attribute, then a main window's ``current_mol``.  Returns None when
    no molecule can be read.
    """
    if context is None:
        return None
    getter = getattr(context, "get_current_molecule", None)
    if callable(getter):
        try:
            mol = getter()
        except Exception:
            mol = None
        if mol is not None:
            return mol
    mol = getattr(context, "current_molecule", None)
    if mol is not None:
        return mol
    get_main_window = getattr(context, "get_main_window", None)
    if callable(get_main_window):
        try:
            main_window = get_main_window()
        except Exception:
            main_window = None
        if main_window is not None:
            return getattr(main_window, "current_mol", None)
    return None


def _is_ghost(atom):
    """True for an atom that the XYZ Editor labelled as a ghost (``C:``, ``C-Bq``)."""
    if not hasattr(atom, "HasProp") or not atom.HasProp("custom_symbol"):
        return False
    symbol = atom.GetProp("custom_symbol").strip().upper()
    return symbol.endswith(":") or symbol == "BQ" or symbol.endswith("-BQ")


def _symbol(atom):
    symbol = atom.GetSymbol()
    return GHOST_PREFIX + symbol if _is_ghost(atom) else symbol


def atoms_from_molecule(mol):
    """Extract [(symbol, x, y, z), ...] from an RDKit-like molecule."""
    if mol is None:
        return []
    try:
        conformers = mol.GetConformers()
        conformer = conformers[0] if conformers else None
        atoms = []
        for atom in mol.GetAtoms():
            if conformer is not None:
                pos = conformer.GetAtomPosition(atom.GetIdx())
                atoms.append((_symbol(atom), pos.x, pos.y, pos.z))
            else:
                atoms.append((_symbol(atom), 0.0, 0.0, 0.0))
        return atoms
    except AttributeError:
        return []


def atoms_from_context(context):
    """Best-effort extraction of [(symbol, x, y, z), ...] from a context."""
    return atoms_from_molecule(molecule_from_context(context))


def derive_charge_multiplicity(mol):
    """(charge, multiplicity) derived from an RDKit-like molecule.

    Follows the house pattern of the other MoleditPy input generators:
    formal charge from the molecule, multiplicity from the radical
    electron count with electron-parity correction.  Returns None when
    the molecule does not offer the needed API.
    """
    if mol is None:
        return None
    try:
        # Summed over the atoms: an RDKit Mol has no GetFormalCharge().
        charge = 0
        total_electrons = 0
        unpaired = 0
        for atom in mol.GetAtoms():
            if _is_ghost(atom):  # neither nucleus nor electrons
                continue
            charge += atom.GetFormalCharge()
            total_electrons += atom.GetAtomicNum()
            unpaired += atom.GetNumRadicalElectrons()
        total_electrons -= charge
        if (total_electrons - unpaired) % 2 != 0:
            unpaired = unpaired + 1 if unpaired == 0 else unpaired - 1
        return charge, unpaired + 1
    except (AttributeError, TypeError, ValueError):
        return None


def _optional_float(edit, label):
    text = edit.text().strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"{label} must be a number, got {text!r}") from None


class AdfInputGeneratorDialog(QDialog):
    """Generate an AMS input file for the ADF engine."""

    def __init__(self, context=None, parent=None, mol=None, filename=None):
        super().__init__(parent)
        self.setWindowTitle(f"{PLUGIN_NAME} v{PLUGIN_VERSION}")
        self.resize(680, 760)
        self.setWindowFlags(
            self.windowFlags() | Qt.WindowType.WindowMinMaxButtonsHint
        )
        self.setSizeGripEnabled(True)
        self.filename = filename

        if mol is None:
            mol = molecule_from_context(context)

        # --- Calculation settings ---
        self._job = QComboBox()
        self._job.addItems(JOBS)
        self._basis = QComboBox()
        self._basis.addItems(BASIS_TYPES)
        self._basis.setCurrentText("TZP")
        self._basis_core = QComboBox()
        self._basis_core.addItems(BASIS_CORES)
        self._basis_core.setCurrentText("Large")
        self._xc = QComboBox()
        self._xc.addItems(list(XC_FUNCTIONALS))
        self._xc.setCurrentText("PBE")
        self._dispersion = QComboBox()
        self._dispersion.addItems(list(DISPERSIONS))

        calc_form = QFormLayout()
        calc_form.addRow("Job", self._job)
        calc_form.addRow("Basis", self._basis)
        calc_form.addRow("Frozen core", self._basis_core)
        calc_form.addRow("XC", self._xc)
        calc_form.addRow("Dispersion", self._dispersion)
        calc_group = QGroupBox("Calculation Settings")
        calc_group.setLayout(calc_form)

        # --- Molecular state ---
        self._charge = QSpinBox()
        self._charge.setRange(-10, 10)
        self._multiplicity = QSpinBox()
        self._multiplicity.setRange(1, 10)
        self._nosym = QCheckBox("Symmetry NoSym")
        self._nosym.setChecked(True)
        mol_layout = QHBoxLayout()
        mol_layout.addWidget(QLabel("Charge:"))
        mol_layout.addWidget(self._charge)
        mol_layout.addWidget(QLabel("Multiplicity:"))
        mol_layout.addWidget(self._multiplicity)
        mol_layout.addWidget(self._nosym)
        mol_layout.addStretch(1)
        mol_group = QGroupBox("Molecular State")
        mol_group.setLayout(mol_layout)

        derived = derive_charge_multiplicity(mol)
        if derived is not None:
            charge, multiplicity = derived
            self._charge.setValue(charge)
            self._multiplicity.setValue(multiplicity)
        # Said in the dialog, not swallowed: 0 and 1 look like a result.
        self._charge_note = QLabel(
            "Charge and multiplicity could not be taken from the molecule. "
            "Set them here."
        )
        self._charge_note.setWordWrap(True)
        self._charge_note.setStyleSheet("color: #b35900;")
        taken = (self._charge.value(), self._multiplicity.value())
        if mol is None or derived == taken:
            self._charge_note.hide()

        # --- Advanced settings ---
        self._quality = QComboBox()
        self._quality.addItems(NUMERICAL_QUALITIES)
        self._quality.setCurrentText("Normal")
        self._rel_level = QComboBox()
        self._rel_level.addItems(RELATIVITY_LEVELS)
        self._rel_level.setCurrentText("Scalar")
        self._rel_formalism = QComboBox()
        self._rel_formalism.addItems(RELATIVITY_FORMALISMS)
        self._rel_formalism.setCurrentText("ZORA")
        self._scf_iterations = QSpinBox()
        self._scf_iterations.setRange(1, 10000)
        self._scf_iterations.setValue(300)
        self._scf_converge = QLineEdit()
        self._scf_converge.setPlaceholderText("1e-6 (default)")
        self._go_max_iterations = QSpinBox()
        self._go_max_iterations.setRange(0, 10000)
        self._go_max_iterations.setSpecialValueText("(default)")
        self._go_energy = QLineEdit()
        self._go_energy.setPlaceholderText("1e-5 (default)")
        self._go_gradients = QLineEdit()
        self._go_gradients.setPlaceholderText("0.001 (default)")
        self._go_step = QLineEdit()
        self._go_step.setPlaceholderText("0.01 (default)")
        self._go_quality = QComboBox()
        self._go_quality.addItem("(default)")
        self._go_quality.addItems(GO_QUALITIES)
        self._excitations = QSpinBox()
        self._excitations.setRange(0, 200)
        self._excitations.setSpecialValueText("Off")
        self._only_sing = QCheckBox("OnlySing")
        self._only_trip = QCheckBox("OnlyTrip")

        adv_form = QFormLayout()
        adv_form.addRow("Numerical quality", self._quality)
        adv_form.addRow("Relativity level", self._rel_level)
        adv_form.addRow("Relativity formalism", self._rel_formalism)
        adv_form.addRow("SCF iterations", self._scf_iterations)
        adv_form.addRow("SCF converge", self._scf_converge)
        adv_form.addRow("Opt max iterations", self._go_max_iterations)
        adv_form.addRow("Opt conv. energy", self._go_energy)
        adv_form.addRow("Opt conv. gradients", self._go_gradients)
        adv_form.addRow("Opt conv. step", self._go_step)
        adv_form.addRow("Opt conv. quality", self._go_quality)
        exc_layout = QHBoxLayout()
        exc_layout.addWidget(self._excitations)
        exc_layout.addWidget(self._only_sing)
        exc_layout.addWidget(self._only_trip)
        exc_layout.addStretch(1)
        adv_form.addRow("Excitations (TDDFT)", exc_layout)
        adv_group = QGroupBox("Advanced Settings")
        adv_group.setLayout(adv_form)

        # --- Atoms + preview ---
        self._atoms_edit = QPlainTextEdit()
        atoms = atoms_from_molecule(mol)
        if atoms:
            self._atoms_edit.setPlainText(format_xyz_lines(atoms))
        self._preview = QPlainTextEdit()
        self._preview.setReadOnly(True)
        preview_group = QGroupBox("Preview")
        preview_layout = QVBoxLayout()
        preview_layout.addWidget(self._preview)
        self._job_note = QLabel("")
        self._job_note.setWordWrap(True)
        self._job_note.setStyleSheet("color: #b35900;")
        self._job_note.hide()
        preview_layout.addWidget(self._job_note)
        preview_group.setLayout(preview_layout)

        save_button = QPushButton("Save Input File...")
        save_button.setStyleSheet("font-weight: bold; padding: 5px;")
        save_button.clicked.connect(self._save)
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(save_button)
        buttons.addWidget(close_button)

        layout = QVBoxLayout(self)
        layout.addWidget(calc_group)
        layout.addWidget(mol_group)
        layout.addWidget(self._charge_note)
        layout.addWidget(adv_group)
        layout.addWidget(QLabel("Atoms (element x y z, Angstrom)"))
        layout.addWidget(self._atoms_edit)
        layout.addWidget(preview_group, 1)
        layout.addLayout(buttons)

        for combo in (
            self._job,
            self._basis,
            self._basis_core,
            self._xc,
            self._dispersion,
            self._quality,
            self._rel_level,
            self._rel_formalism,
            self._go_quality,
        ):
            combo.currentTextChanged.connect(self._refresh)
        for spin in (
            self._charge,
            self._multiplicity,
            self._scf_iterations,
            self._go_max_iterations,
            self._excitations,
        ):
            spin.valueChanged.connect(self._refresh)
        for edit in (
            self._scf_converge,
            self._go_energy,
            self._go_gradients,
            self._go_step,
        ):
            edit.textChanged.connect(self._refresh)
        for check in (self._nosym, self._only_sing, self._only_trip):
            check.toggled.connect(self._refresh)
        # The job counts too: SSB-D needs all electrons in an optimization.
        self._xc.currentTextChanged.connect(self._use_all_electron_if_needed)
        self._job.currentTextChanged.connect(self._use_all_electron_if_needed)
        self._xc.currentTextChanged.connect(self._use_all_electron_for_exchange)
        self._rel_formalism.currentTextChanged.connect(self._use_all_electron_if_needed)
        self._atoms_edit.textChanged.connect(self._refresh)
        self._refresh()

    def _use_all_electron_if_needed(self):
        # LibXC functionals, meta-GGAs and X2C cannot be combined with frozen
        # cores; switch to the all-electron setting instead of only
        # showing an error.
        if needs_all_electron(
            self._xc.currentText(), self._job.currentText()
        ) or self._rel_formalism.currentText() in ("X2C", "RA-X2C"):
            self._basis_core.setCurrentText("None")

    def _use_all_electron_for_exchange(self):
        # Only not recommended with a frozen core, so the user can choose one again.
        if uses_exact_exchange(self._xc.currentText(), self._job.currentText()):
            self._basis_core.setCurrentText("None")

    def options(self):
        """Return the currently selected AdfOptions."""
        go_quality = self._go_quality.currentText()
        scf_converge = _optional_float(self._scf_converge, "SCF converge")
        return AdfOptions(
            job=self._job.currentText(),
            basis=self._basis.currentText(),
            basis_core=self._basis_core.currentText(),
            xc=self._xc.currentText(),
            dispersion=self._dispersion.currentText(),
            charge=self._charge.value(),
            multiplicity=self._multiplicity.value(),
            symmetry_nosym=self._nosym.isChecked(),
            numerical_quality=self._quality.currentText(),
            relativity_level=self._rel_level.currentText(),
            relativity_formalism=self._rel_formalism.currentText(),
            scf_iterations=self._scf_iterations.value(),
            scf_converge=1e-6 if scf_converge is None else scf_converge,
            go_max_iterations=self._go_max_iterations.value() or None,
            go_energy=_optional_float(self._go_energy, "Opt conv. energy"),
            go_gradients=_optional_float(
                self._go_gradients, "Opt conv. gradients"
            ),
            go_step=_optional_float(self._go_step, "Opt conv. step"),
            go_quality=None if go_quality == "(default)" else go_quality,
            excitations=self._excitations.value(),
            excitations_only_sing=self._only_sing.isChecked(),
            excitations_only_trip=self._only_trip.isChecked(),
        )

    def preview_text(self):
        """Return the generated input, or an error message if invalid."""
        try:
            atoms = parse_xyz_lines(self._atoms_edit.toPlainText())
            return generate_input(atoms, self.options())
        except ValueError as exc:
            return f"# {exc}"

    def _refresh(self):
        try:
            notes = "\n".join(job_notes(self.options()))
        except ValueError:  # shown in the preview
            notes = ""
        self._job_note.setText(notes)
        self._job_note.setVisible(bool(notes))
        self._preview.setPlainText(self.preview_text())

    def default_save_name(self):
        """House pattern: current file's base name, else adf_job.in."""
        if self.filename:
            base = os.path.splitext(os.path.basename(self.filename))[0]
            return f"{base}.in"
        return "adf_job.in"

    def _save(self):
        text = self.preview_text()
        if text.startswith("#"):
            QMessageBox.warning(self, PLUGIN_NAME, text[2:])
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save ADF Input", self.default_save_name(), "ADF Input (*.in)"
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        except OSError as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return
        QMessageBox.information(self, "Success", f"File saved to {path}")
        # Do not close automatically (house pattern).
