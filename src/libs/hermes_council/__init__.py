"""Back-compat shim: the package was renamed ``hermes_council`` -> ``council``.

New code imports ``council``. This shim keeps any not-yet-migrated caller
(``import hermes_council`` / ``from hermes_council.X import ...``) working during
the cutover by aliasing this package to ``council`` in ``sys.modules`` so
submodule imports resolve against the real ``council`` tree. All in-tree callers
(Hermes live src, copilot bridge, tests) have been migrated to ``council``; this
remains only as a safety net and can be removed once no external caller uses the
old name.
"""
from __future__ import annotations

import importlib
import sys

_council = importlib.import_module("council")
# Alias the top-level package so `hermes_council.<sub>` loads council/<sub>.py.
sys.modules[__name__] = _council
