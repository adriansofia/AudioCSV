# AudioCSV

**Accessible sonification of numeric CSV data through pitch and stereo position.**

[Versione italiana](README.it.md)

AudioCSV turns columns of numbers into sound. Each value becomes a pitch and
each position in the series becomes a place in the stereo field: a rising
trend is heard as a melody that rises while moving from the left ear to the
right. Several columns can be heard together, each with its own timbre, and a
soft reference tone can mark the mean or any threshold, like a grid line.

## Statement of need

Charts are the default way to explore data, which leaves blind and low-vision
researchers, students and analysts dependent on tables read cell by cell or on
someone else's description. Sonification gives direct access to the shape of
the data: trends, peaks, gaps and outliers.

Existing Python sonification libraries, such as
[STRAUSS](https://github.com/james-trayford/strauss) and
[Astronify](https://astronify.readthedocs.io), are designed for analysts who
write code. AudioCSV targets a different need: a user who cannot see the screen
opens a CSV file and explores it **independently, without programming**,
through a keyboard- and speech-driven interface, then exports the result for
others. It is also a small, tested library for reproducible audio renderings of
data.

## Features

- Interactive exploration with no visual content: automatic scan with live speed
  control, step-by-step navigation by keyboard or mouse, spoken statistics and
  spoken values for each point; speech can be interrupted instantly with Control.
- Perceptually motivated defaults: logarithmic pitch (or semitones), constant-power
  panning, optional robust scaling between percentiles.
- Several columns at once with distinct timbres; missing values heard as silence,
  also with a single column.
- Horizontal axis from any numeric or date column, so irregular sampling is placed
  correctly in space.
- Reference tone at the mean, median, zero or a fixed value.
- Deterministic export to WAV, FLAC (no 4 GB limit) and MIDI.
- English and Italian interface. CSV files from spreadsheets are read as they are:
  separator, decimal comma, thousands separators, Windows encoding and day-first
  dates are detected, and the spoken summary says what was assumed.
- A `legacy` preset that reproduces AudioCSV 0.1 sample for sample.

## Installation

AudioCSV is not yet published on PyPI. Until the first release, install it from
a copy of the repository with `pip install .` (or `pip install ".[interactive]"`).
After publication:

```bash
pip install audiocsv                   # WAV and MIDI export, Python API
pip install "audiocsv[flac]"           # adds FLAC export (used in the example below)
pip install "audiocsv[interactive]"    # interface with speech and real-time audio
```

Python 3.10 or newer is required. See the
[installation notes](docs/installation.rst) for the audio and speech back ends.

## Quick start

Open the interactive interface:

```bash
audiocsv --file examples/temperatures.csv --column outdoor --x-column date
```

Export without the interface:

```bash
audiocsv --file examples/temperatures.csv --column outdoor,indoor --x-column date \
         --reference mean --percentiles 2 98 --speed 4 --export temperatures.flac --no-voice
```

From Python:

```python
from audiocsv import SonificationConfig, load_csv, export_audio, describe_dataset

config = SonificationConfig(reference="mean")
data = load_csv("examples/temperatures.csv", ["outdoor", "indoor"], config, x_column="date")
print(describe_dataset(data))
export_audio(data, config, speed=4, path="temperatures.wav")
```

## Keyboard reference

| Where | Keys |
|---|---|
| Main menu | S scan, P step by step, I information, V speed, E export, C save session, Q quit |
| Automatic scan | Space pause/resume, 1-6 speed, Q stop |
| Step by step | F or → forward, D or ← back, I read point, R repeat, Q menu; mouse: right click/wheel down forward, left click/wheel up back, middle click read |
| Everywhere | Control stops speech |

## Documentation

The full documentation, including the rationale for every design choice and the
API reference, is in [`docs/`](docs/) and can be built with
`python -m sphinx -b html docs docs/_build/html`.

## Testing

```bash
pip install -e ".[dev]"            # add ",interactive" to also test the pygame interface
pytest
```

The suite covers the mapping, data loading, synthesis (including sample-exact
equivalence with version 0.1), all export formats, the command line, the
navigation logic, both languages and, when pygame is installed, the interface
with SDL's dummy drivers. Continuous integration is configured to run it on
Linux, Windows and macOS with Python 3.10 to 3.13 and with the minimum supported
versions of NumPy and pandas.

## Contributing and support

See [CONTRIBUTING.md](CONTRIBUTING.md), [SUPPORT.md](SUPPORT.md),
[GOVERNANCE.md](GOVERNANCE.md) and the [code of conduct](CODE_OF_CONDUCT.md).

## Citation

If you use AudioCSV in academic work, please cite it using the metadata in
[CITATION.cff](CITATION.cff).

## License

MIT, see [LICENSE](LICENSE).
