from __future__ import annotations

import pytest

from audiocsv.i18n import set_language


@pytest.fixture(autouse=True)
def english_messages():
    """Run every test with English messages unless it selects another language."""
    set_language("en")
    yield
    set_language("en")


@pytest.fixture
def csv_file(tmp_path):
    def write(text: str, name: str = "data.csv"):
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return path

    return write
