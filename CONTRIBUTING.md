# Contributing to AudioCSV

Thank you for your interest. Contributions of every kind are welcome: bug
reports, testing with screen readers, translations, documentation and code.
Feedback from blind and low-vision users is especially valuable, because the
interface is designed for them.

## Reporting problems and asking questions

- Bugs and feature requests: open an issue using the templates.
- Questions: see [SUPPORT.md](SUPPORT.md).
- Security or conduct issues: see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Development set-up

```bash
git clone https://github.com/REPLACE_WITH_OWNER/audiocsv.git
cd audiocsv
python -m pip install -e ".[dev,docs,flac]"
```

Before opening a pull request:

```bash
ruff check src tests examples
ruff format src tests examples
pytest --cov
python -m sphinx -W -b html docs docs/_build/html
```

## Guidelines

- Keep the core (`mapping`, `data`, `synthesis`, `export`, `midi`) free of
  `pygame`, `pyo` and `pyttsx3`; it must run on headless machines.
- Put interface logic in `navigation.py`, where it can be tested, and keep
  `ui_pygame.py` a thin layer over it.
- Every spoken sentence goes in `i18n.py`, in every supported language.
- Public functions need NumPy-style docstrings; examples in docstrings are run
  as tests.
- Exports must stay deterministic. If a change alters the sound of existing
  settings, explain why in the pull request and in `CHANGELOG.md`; the
  `legacy` preset must keep reproducing version 0.1.

## Translations

See "Adding a language" in the documentation (`docs/contributing.rst`).
