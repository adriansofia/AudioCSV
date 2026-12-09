#!/usr/bin/env sh
# Command-line examples. Run from the repository root after `pip install -e .`
set -e
mkdir -p examples/output

# 1. The minimal example of AudioCSV 0.1, with the 0.1 sound
audiocsv --file examples/sample_data.csv --column valore --speed 3 --preset legacy \
  --export examples/output/sample_legacy.wav --no-voice --no-autosave

# 2. Two series against a date axis, robust scaling and a reference tone
audiocsv --file examples/temperatures.csv --column outdoor,indoor --x-column date \
  --percentiles 2 98 --reference mean --speed 6 \
  --export examples/output/temperatures.wav --no-voice --no-autosave

# 3. Irregular sampling: stereo position follows real time, not the row index
audiocsv --file examples/irregular_sampling.csv --column signal --x-column time_s \
  --pitch-scale semitone --speed 4 --export examples/output/irregular.mid --no-voice --no-autosave

# 4. An Italian spreadsheet export (semicolon separator, decimal comma)
audiocsv --file examples/dati_italiani.csv --column vendite --sep ";" --decimal "," \
  --speed 5 --lang it --export examples/output/vendite.wav --no-voice --no-autosave
