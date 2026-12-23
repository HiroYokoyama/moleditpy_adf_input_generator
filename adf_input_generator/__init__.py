"""Plugin entry points and metadata for the ADF Input Generator plugin."""

PLUGIN_NAME = "ADF Input Generator"
PLUGIN_VERSION = "0.1.3"
PLUGIN_AUTHOR = "HiroYokoyama"
PLUGIN_DESCRIPTION = (
    "Generate AMS input files for the ADF engine (single point, geometry "
    "optimization and frequencies) from the current molecule, using the "
    "documented AMS input syntax with ADF basis sets and XC functionals."
)
PLUGIN_CATEGORY = "Export"
PLUGIN_TAGS = ["DFT", "Generator"]
PLUGIN_SUPPORTED_MOLEDITPY_VERSION = ">=5.0.0, <6.0.0"
PLUGIN_SUPPORTED_PYTHON_VERSION = ">=3.9"
PLUGIN_DEPENDENCIES = ["PySide6-Essentials"]
PLUGIN_LICENSE = "LGPL-3.0-or-later"

_context = None  # Stored from initialize() so the menu action can use it


def _current_file(mw):
    """Return the path of the open file, or None."""
    for owner, name in ((_context, "get_current_file"), (mw, "get_current_file_path")):
        getter = getattr(owner, name, None)
        if callable(getter):
            return getter()
    return None


def _open_dialog(context=None, main_window=None):
    from .dialog import AdfInputGeneratorDialog, molecule_from_context

    mw = main_window
    if context is not None:
        get_main_window = getattr(context, "get_main_window", None)
        if callable(get_main_window):
            mw = get_main_window()
    mol = molecule_from_context(context) if context is not None else None
    if mol is None and mw is not None:
        mol = getattr(mw, "current_mol", None)
    filename = _current_file(mw)
    dialog = AdfInputGeneratorDialog(
        context, parent=mw, mol=mol, filename=filename
    )
    dialog.exec()


def run(main_window):
    """Entry point for the host's automatic Plugins-menu item.

    Safe alongside the entry registered in initialize(): that one goes
    to the Export menu, while a module exposing ``run`` is listed under
    Plugins, so the two do not collide (the CP2K generator's pattern).
    """
    _open_dialog(_context, main_window)


def initialize(context):
    """Initialize the ADF Input Generator plugin: one menu entry."""
    global _context
    _context = context

    def show_dialog():
        _open_dialog(context)

    add_export_action = getattr(context, "add_export_action", None)
    if callable(add_export_action):
        add_export_action("ADF Input (AMS)...", show_dialog)
    else:
        context.add_menu_action(
            "Extensions/ADF Input Generator",
            show_dialog,
        )
