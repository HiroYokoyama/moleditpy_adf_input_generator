"""Tests for plugin metadata and initialize()."""

import adf_input_generator as plugin


class FakeContext:
    def __init__(self):
        self.actions = []

    def add_menu_action(self, path, callback):
        self.actions.append((path, callback))


def test_metadata():
    assert plugin.PLUGIN_NAME == "ADF Input Generator"
    assert plugin.PLUGIN_VERSION == "0.1.4"
    assert plugin.PLUGIN_LICENSE == "LGPL-3.0-or-later"
    # House metadata of the remote non-Pro generators (CP2K pattern).
    assert plugin.PLUGIN_CATEGORY == "Export"
    assert plugin.PLUGIN_SUPPORTED_MOLEDITPY_VERSION == ">=5.0.0, <6.0.0"
    assert callable(plugin.run)


def test_initialize_registers_menu_action():
    context = FakeContext()
    plugin.initialize(context)
    assert [path for path, _ in context.actions] == [
        "Extensions/ADF Input Generator"
    ]
    assert callable(context.actions[0][1])


class ExportContext:
    def __init__(self):
        self.exports = []

    def add_export_action(self, label, callback):
        self.exports.append((label, callback))


def test_initialize_prefers_export_action():
    context = ExportContext()
    plugin.initialize(context)
    assert [label for label, _ in context.exports] == ["ADF Input (AMS)..."]
    assert callable(context.exports[0][1])


class _StubDialog:
    instances = []

    def __init__(self, context, parent=None, mol=None, filename=None):
        self.context = context
        self.parent = parent
        self.mol = mol
        self.filename = filename
        _StubDialog.instances.append(self)

    def exec(self):
        return 0


def test_run_passes_main_window_molecule(monkeypatch):
    import adf_input_generator.dialog as dialog_module

    monkeypatch.setattr(
        dialog_module, "AdfInputGeneratorDialog", _StubDialog
    )
    _StubDialog.instances = []

    class FakeMainWindow:
        current_mol = object()

        def get_current_file_path(self):
            return "/tmp/water.xyz"

    mw = FakeMainWindow()
    monkeypatch.setattr(plugin, "_context", None)
    plugin.run(mw)
    assert len(_StubDialog.instances) == 1
    stub = _StubDialog.instances[0]
    assert stub.parent is mw
    assert stub.mol is mw.current_mol
    assert stub.filename == "/tmp/water.xyz"


def test_dialog_gets_the_open_file_from_the_context(monkeypatch):
    import adf_input_generator.dialog as dialog_module

    monkeypatch.setattr(dialog_module, "AdfInputGeneratorDialog", _StubDialog)
    monkeypatch.setattr(plugin, "_context", None)
    _StubDialog.instances = []
    context = ExportContext()
    context.current_molecule = object()
    context.get_current_file = lambda: "/tmp/ethanol.pmeprj"
    plugin.initialize(context)
    context.exports[0][1]()
    assert _StubDialog.instances[0].filename == "/tmp/ethanol.pmeprj"
