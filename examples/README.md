# Examples

All datasets here are **synthetic** and exist only to demonstrate and test AudioCSV.
They are not measurements. `make_synthetic_data.py` regenerates them deterministically.

| File | What it shows |
|---|---|
| `sample_data.csv` | The five-value example of AudioCSV 0.1. |
| `temperatures.csv` | Two series over 90 days with a date axis, a two-day gap (heard as silence) and one outlier. |
| `irregular_sampling.csv` | Samples taken at irregular times; with `--x-column time_s` the stereo position follows real time. |
| `dati_italiani.csv` | A file as exported by Italian spreadsheets: `;` separator and decimal comma. |

Run the command-line examples from the repository root:

```bash
sh examples/generate_examples.sh
```

or the Python API example:

```bash
python examples/api_example.py
```

Outputs are written to `examples/output/`, which is not tracked by Git.
