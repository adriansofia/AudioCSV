Design
======

This page explains the choices behind the sonification and the architecture.

Mapping data to sound
---------------------

AudioCSV uses *parameter mapping sonification*: each data point is a short tone
whose parameters encode the data. Two parameters are used, chosen because they
are perceived independently and quickly by untrained listeners:

* **pitch** encodes the value;
* **stereo position** encodes the place of the point in the series.

The mapping is split into three pure, separately tested stages in
:mod:`audiocsv.mapping`.

Normalisation
    Values are mapped to the unit interval between two bounds. With
    ``minmax`` the bounds are the minimum and maximum. A single extreme value
    then compresses all other values into a narrow pitch band, which makes the
    rest of the series hard to hear. With ``percentile`` the bounds are two
    percentiles (2 and 98 by default) and values outside them are clipped; the
    spoken summary reports how many values were clipped, so no information is
    hidden.

Pitch scale
    Pitch perception is approximately logarithmic in frequency: the step from
    100 to 200 Hz sounds as large as the step from 1000 to 2000 Hz. A linear
    mapping in hertz, used by AudioCSV 0.1, therefore makes differences sound
    huge in the low register and tiny in the high register. The default
    ``log`` scale maps equal data steps to equal musical intervals. The
    ``semitone`` scale additionally rounds to the nearest equal-tempered note,
    which helps listeners with musical training to compare values and makes the
    MIDI export exact. ``linear`` remains available for compatibility.

Stereo position and pan law
    With a linear pan law (left gain ``1 - p``, right gain ``p``) the total
    power in the centre is half the power at the sides, a 3 dB dip that a
    listener can mistake for a change in the data. The default constant-power
    law (``cos`` and ``sin`` of ``p * pi / 2``) keeps the power constant. With
    ``--x-column`` the position is proportional to the axis value rather than
    the index, so gaps in time are heard as jumps in space.

Several series and reference tones
----------------------------------

Several columns are played together, each with a different band-limited
waveform (sine, triangle, square, sawtooth), so they can be told apart by
timbre. Their amplitudes are divided by the number of series to avoid clipping.
Missing values are silent, so gaps in the data are heard as gaps in the sound.

An optional reference tone at the mean, median, zero or a fixed value plays
softly and continuously under the data. Listeners hear whether each point is
above or below it, as a sighted reader uses a grid line.

Reproducibility and performance
-------------------------------

Exports are deterministic: the same data and settings always produce
byte-identical files, which are suitable for archiving with a publication and
for regression testing. Synthesis is vectorised with NumPy and runs in blocks,
so memory use is bounded and long datasets are rendered well over an order of
magnitude faster than the per-sample loop of version 0.1. WAV files are limited
to 4 GB by the format; the limit is checked before writing and FLAC is offered
as a lossless alternative without that limit. MIDI export allows a
sonification to be edited, re-orchestrated or transcribed into notation.

The ``legacy`` preset reproduces AudioCSV 0.1 sample for sample; the test
suite checks this against a literal re-implementation of the 0.1 algorithm.

Architecture
------------

The package separates a dependency-light core from optional interactive parts:

* :mod:`audiocsv.mapping`, :mod:`audiocsv.data`, :mod:`audiocsv.synthesis`,
  :mod:`audiocsv.export` and :mod:`audiocsv.midi` need only NumPy and pandas and
  work on headless machines;
* :mod:`audiocsv.navigation` contains the logic of the interactive modes with
  no reference to pygame, so it is unit-tested;
* :mod:`audiocsv.ui_pygame`, :mod:`audiocsv.realtime_audio` and
  :mod:`audiocsv.voice` connect that logic to keyboard, audio device and speech
  engine; they are imported only when the interface is opened.

Real-time playback uses the same frequencies, timbres, pan law and reference
tone as the exporters, so what users hear interactively matches the files.

All spoken text is in :mod:`audiocsv.i18n`, currently in English and Italian.
Speech runs in a separate process so that it never blocks audio or input, and
it can be interrupted instantly with the Control key, which experienced
screen-reader users expect.
