"""Regenerate the synthetic example datasets (deterministic, no randomness).

The files are synthetic and meant only to demonstrate and test AudioCSV; they
are not measurements and carry no scientific meaning.
"""

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent


def main() -> None:
    days = pd.date_range("2024-01-01", periods=90, freq="D")
    t = np.arange(days.size)
    trend = 12 + 0.08 * t
    weekly = 2.5 * np.sin(2 * np.pi * t / 7)
    indoor = 20 + 0.5 * np.sin(2 * np.pi * t / 30)
    outdoor = np.round(trend + weekly, 2)
    outdoor[[20, 21]] = np.nan  # a gap, played as silence
    outdoor[60] = 45.0  # an outlier, to show percentile scaling
    frame = pd.DataFrame({"date": days.strftime("%Y-%m-%d"), "outdoor": outdoor, "indoor": np.round(indoor, 2)})
    frame.to_csv(HERE / "temperatures.csv", index=False)

    irregular = pd.DataFrame({"time_s": [0.0, 0.5, 1.0, 4.0, 4.5, 9.0, 10.0], "signal": [1, 3, 2, 8, 7, 4, 5]})
    irregular.to_csv(HERE / "irregular_sampling.csv", index=False)

    italian = pd.DataFrame(
        {"mese": range(1, 13), "vendite": [12.5, 13.1, 15.8, 14.2, 17.9, 21.4, 25.0, 24.1, 19.7, 16.3, 14.9, 18.2]}
    )
    italian.to_csv(HERE / "dati_italiani.csv", index=False, sep=";", decimal=",")


if __name__ == "__main__":
    main()
