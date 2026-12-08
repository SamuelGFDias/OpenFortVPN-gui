import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _has_gtk_stack() -> bool:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("AppIndicator3", "0.1")
        from gi.repository import AppIndicator3, Gtk  # noqa: F401
    except (ImportError, ValueError):
        return False
    return True


# A interface GTK só existe no Linux com PyGObject/AppIndicator instalados.
collect_ignore = [] if _has_gtk_stack() else ["test_application_minimized.py"]
