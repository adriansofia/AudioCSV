Usage
=====

Command line
------------

Export a sonification without opening the interface::

    audiocsv --file data.csv --column temperature --speed 3 --export temperature.wav --no-voice

With ``--export`` nothing is asked: if ``--speed`` is omitted, speed 3 is used and
announced. When ``--file`` and ``--column`` are both given, a session saved
automatically by an earlier run is not used, so repeated exports from a script
give the same result and never stop to ask for confirmation.

The output format follows the extension: ``.wav``, ``.flac`` or ``.mid``.
MIDI has 15 melodic channels shared by the data series and the optional reference tone.
Run ``audiocsv --help`` for every option. The most important ones are:

``--column``
    Column to sonify. Repeat it, or separate names with commas, to play several
    columns together; each gets its own timbre.
``--x-column``
    Column with the horizontal axis (numbers or dates). Rows are sorted by it and
    the stereo position follows its values, so irregularly spaced samples are
    placed correctly. Its value is read aloud with each point.
``--speed``
    From 1 (1.2 seconds per point) to 6 (0.2 seconds per point).
``--pitch-scale``
    ``log`` (default), ``linear`` or ``semitone``; see :doc:`design`.
``--pan-law``
    ``constant_power`` (default) or ``linear``.
``--percentiles LOW HIGH``
    Scale the data between two percentiles instead of the minimum and maximum,
    so that outliers do not squeeze the other values into a narrow pitch band.
``--reference``
    A soft continuous tone at the ``mean``, ``median``, ``zero`` or a given value
    of the first column, the auditory equivalent of a grid line.
``--sep`` and ``--decimal``
    By default both are detected from the file (``auto``): files written by
    Italian and other European spreadsheets (``;`` and decimal comma) are read
    without options. They can be forced, for example ``--sep ";" --decimal ","``.
    Thousands separators (``1.234,5``, ``1,234.5``, ``1 234,5``, ``1'234.5``) are
    recognised.
``--encoding``
    By default UTF-8 (with or without the byte-order mark added by Excel) and then
    Windows-1252, the encoding of Excel on Windows. Any Python encoding name can be
    given.
``--date-order``
    How dates written with slashes are read: ``dmy`` (day first, as in Italy and
    most countries), ``mdy`` (month first, as in the United States) or ``auto``
    (default). ``auto`` chooses the reading that makes sense of every date; when
    both readings are possible (every day is 12 or less) it follows the file
    (``;`` separator or decimal comma) and the interface language, and the spoken
    summary says which reading was used.
``--preset legacy``
    Reproduce the sound of AudioCSV 0.1 exactly.
``--lang``
    Language of messages, ``en`` or ``it``; by default the system language.
    Speech uses an installed voice matching this language when available.

The Italian option names of version 0.1 (``--colonna``, ``--velocita``,
``--esporta-wav``, ``--senza-voce``...) are still accepted.

Interactive interface
---------------------

Without ``--export`` AudioCSV opens a full-screen window with no visual content
and speaks the main menu. Every message is also printed to the terminal.

Main menu:

=============  ===========================================
Key            Action
=============  ===========================================
S              automatic scan
P              step-by-step exploration
I              spoken summary of the dataset
V              change speed
E              export audio in the background
C              save the session
Control        stop speech immediately
Q              quit
=============  ===========================================

If an export is running, closing the menu waits for the WAV to finish.
Only one export can run at a time from the menu.

During the automatic scan: Space pauses and resumes, keys 1 to 6 change speed,
Q stops. Each point is held for its full duration, including the first one.

Missing or non-numeric values are silent points, so a gap in the data is heard
as a gap; empty rows at the beginning and end of the file are removed. The
spoken summary reports how many rows were removed and whether the reference
tone lies outside the range of the data (it is then heard at the lowest or
highest pitch). The legacy preset removes every row without values, as 0.1 did.

Step by step: F or right arrow (or right click, or wheel down) moves forward;
D or left arrow (or left click, or wheel up) moves back; I or the middle button
reads index, axis value, values and frequencies; R repeats the sound; Q returns
to the menu.

Sessions
--------

After every successful start AudioCSV saves the session (file, columns, axis,
CSV separator, decimal mark, encoding, date order, ordering, speed and sound settings) to
``audiocsv_config.json`` in the current
directory, unless ``--no-autosave`` is given. At the next start the session is
found automatically and the user can accept it, load another one or enter the
data manually. Session files of version 0.1 (``sonificatore_config.json``) are
still recognised and use the original sound settings. Command-line options
override saved values. Without a terminal (in a script) the
found session is used as if Enter had been pressed. Use ``--sort-x`` to override a saved ``--no-sort-x``.
For older sessions that did not store CSV or ordering options, supply them again
on the command line and save the session to retain them.

Python API
----------

.. code-block:: python

    from audiocsv import SonificationConfig, load_csv, export_audio, describe_dataset

    config = SonificationConfig(reference="mean", normalization="percentile")
    data = load_csv("temperatures.csv", ["outdoor", "indoor"], config, x_column="date")
    print(describe_dataset(data))
    export_audio(data, config, speed=4, path="temperatures.flac")

See :doc:`api` for the full reference and ``examples/`` in the repository for
runnable scripts.
