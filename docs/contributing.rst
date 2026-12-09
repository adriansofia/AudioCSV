Contributing and support
========================

See ``CONTRIBUTING.md``, ``SUPPORT.md``, ``GOVERNANCE.md`` and
``CODE_OF_CONDUCT.md`` in the repository. Bug reports and feature requests are
welcome in the issue tracker; feedback from blind and low-vision users is
especially valuable.

Adding a language
-----------------

Copy the ``"en"`` block of ``MESSAGES`` in :mod:`audiocsv.i18n`, translate every
string keeping the ``{placeholders}`` unchanged, and add the language code to
``SUPPORTED_LANGUAGES``. The test suite checks that every key and placeholder
is present.
