Installation
============

AudioCSV requires Python 3.10 or newer.

.. note::

   AudioCSV is not yet published on PyPI. Until the first release, replace
   ``audiocsv`` with ``.`` in the commands below and run them from a copy of
   the repository, for example ``pip install ".[interactive]"``.

Core package (export to WAV and MIDI, Python API)::

    pip install audiocsv

Lossless FLAC export::

    pip install "audiocsv[flac]"

Interactive interface with speech and real-time audio::

    pip install "audiocsv[interactive]"

The interactive extra installs `pygame <https://www.pygame.org>`_,
`pyttsx3 <https://pyttsx3.readthedocs.io>`_ and `pyo <https://ajaxsoundstudio.com/software/pyo/>`_.
pyo needs a working audio back end (PortAudio) and, on some platforms, a C
compiler; see its documentation if installation fails. pyttsx3 uses the speech
engine of the operating system (SAPI5 on Windows, NSSpeechSynthesizer on macOS,
eSpeak on Linux; on Linux install ``espeak-ng``).

Development installation::

    git clone https://github.com/REPLACE_WITH_OWNER/audiocsv.git
    cd audiocsv
    pip install -e ".[dev,docs,flac]"
    pytest
