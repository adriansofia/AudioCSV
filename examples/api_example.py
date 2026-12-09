"""Use AudioCSV from Python: load two series, add a reference tone, export three formats."""

from pathlib import Path

from audiocsv import SonificationConfig, describe_dataset, export_audio, load_csv

HERE = Path(__file__).parent
OUTPUT = HERE / "output"


def main() -> None:
    config = SonificationConfig(
        normalization="percentile",  # the outlier on day 61 does not squeeze the other values
        percentile_low=2,
        percentile_high=98,
        reference="mean",  # a soft tone at the mean of the first column, like a grid line
        timbres=("sine", "triangle"),
    )
    data = load_csv(HERE / "temperatures.csv", ["outdoor", "indoor"], config, x_column="date")
    print(describe_dataset(data))
    for suffix in (".wav", ".flac", ".mid"):
        try:
            print("Written:", export_audio(data, config, speed=6, path=OUTPUT / f"temperatures{suffix}"))
        except ImportError as error:  # FLAC needs the optional soundfile package
            print("Skipped:", error)


if __name__ == "__main__":
    main()
