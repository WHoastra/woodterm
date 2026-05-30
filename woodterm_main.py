"""Frozen entry point for PyInstaller builds.

PyInstaller runs the entry script as the top-level ``__main__`` module, which
has no parent package — so the relative imports inside ``woodterm/app.py``
(``from . import ...``) would fail. Importing ``woodterm.app`` as a package
member here keeps those relative imports working in the bundled .exe.

(For ``pip install``/console-script use, ``woodterm.app:main`` is still the
entry point and works directly because it's imported as a package module.)
"""

from woodterm.app import main

if __name__ == "__main__":
    raise SystemExit(main())
