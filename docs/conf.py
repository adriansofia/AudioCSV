"""Sphinx configuration for the AudioCSV documentation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import audiocsv  # noqa: E402

project = "AudioCSV"
author = "Sofia Adriano"
copyright = "2026, Sofia Adriano"
release = audiocsv.__version__
version = release

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "sphinx.ext.doctest",
]
autodoc_member_order = "bysource"
autodoc_typehints = "description"
autodoc_mock_imports = ["pygame", "pyo", "pyttsx3"]
napoleon_google_docstring = False
napoleon_numpy_docstring = True
intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "numpy": ("https://numpy.org/doc/stable", None),
    "pandas": ("https://pandas.pydata.org/docs", None),
}
html_theme = "alabaster"
html_static_path = ["_static"]
exclude_patterns = ["_build"]
