"""Root pytest configuration.

The doctests of every module are collected (``--doctest-modules``). The pygame
interface can only be imported when the optional ``interactive`` extra is
installed, so it is skipped otherwise; its tests in ``tests/test_ui_pygame.py``
are skipped in the same situation.
"""

import importlib.util

collect_ignore = []
if importlib.util.find_spec("pygame") is None:
    collect_ignore.append("src/audiocsv/ui_pygame.py")
