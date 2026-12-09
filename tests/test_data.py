import numpy as np
import pytest

from audiocsv.config import SonificationConfig
from audiocsv.data import describe_dataset, describe_position, load_csv


def test_missing_values_are_excluded_and_counted(csv_file):
    path = csv_file("x,valore\n1,10\n2,20\n3,non_num\n4,30\n")
    data = load_csv(path, "valore", SonificationConfig.legacy())
    assert data.n_points == 3
    assert data.primary.n_missing == 1
    assert data.primary.frequencies.tolist() == [100, 2600, 5100]


def test_statistics(csv_file):
    data = load_csv(csv_file("v\n10\n20\n15\n30\n25\n"), "v")
    series = data.primary
    assert (series.minimum, series.maximum, series.mean, series.median) == (10, 30, 20, 20)
    assert series.std == pytest.approx(np.std([10, 20, 15, 30, 25]))


def test_single_value(csv_file):
    data = load_csv(csv_file("v\n5\n"), "v")
    assert data.n_points == 1 and data.pan.tolist() == [0.5] and data.primary.std == 0.0


def test_several_columns_with_partial_gaps(csv_file):
    path = csv_file("a,b\n1,\n2,5\n,6\n,\n4,8\n")
    data = load_csv(path, ["a", "b"])
    # The empty row inside the data is kept as a silent point, so the gap is heard.
    assert data.n_points == 5 and data.rows_dropped == 0
    assert np.isnan(data.series[0].values[3]) and np.isnan(data.series[1].values[3])
    assert np.isnan(data.series[0].values[2]) and np.isnan(data.series[1].frequencies[0])
    text = describe_position(data, 2)
    assert "a: missing value" in text and "b: value 6" in text
    legacy = load_csv(path, ["a", "b"], SonificationConfig.legacy())
    assert legacy.n_points == 4 and legacy.rows_dropped == 1


def test_x_column_sorts_and_spaces_points(csv_file):
    path = csv_file("t,v\n4,40\n0,0\n1,10\n")
    data = load_csv(path, "v", x_column="t")
    assert data.primary.values.tolist() == [0, 10, 40]
    assert data.pan.tolist() == [0.0, 0.25, 1.0]
    unsorted = load_csv(path, "v", x_column="t", sort_by_x=False)
    assert unsorted.primary.values.tolist() == [40, 0, 10]


def test_date_axis(csv_file):
    path = csv_file("date,v\n2024-01-01,1\n2024-01-03,3\n2024-01-02,2\nnot a date,9\n")
    data = load_csv(path, "v", x_column="date")
    assert data.n_points == 3 and data.rows_dropped == 1
    assert data.pan.tolist() == [0.0, 0.5, 1.0]
    assert "date 2024-01-02" in describe_position(data, 1)
    assert "from 2024-01-01 to 2024-01-03" in describe_dataset(data)


def test_unusable_axis(csv_file):
    with pytest.raises(ValueError, match="neither numbers nor dates"):
        load_csv(csv_file("t,v\nabc,1\ndef,2\n"), "v", x_column="t")


def test_italian_csv_format(csv_file):
    data = load_csv(csv_file("tempo;valore\n1;1,5\n2;2,5\n"), "valore", sep=";", decimal=",")
    assert data.primary.values.tolist() == [1.5, 2.5]
    sniffed = load_csv(csv_file("a;b\n1;2\n3;4\n", "s.csv"), "b", sep=None)
    assert sniffed.primary.values.tolist() == [2, 4]


def test_errors(csv_file, tmp_path):
    path = csv_file("a,b\n1,x\n2,y\n")
    with pytest.raises(FileNotFoundError):
        load_csv(tmp_path / "missing.csv", "a")
    with pytest.raises(ValueError, match="Available columns: a, b"):
        load_csv(path, "c")
    with pytest.raises(ValueError, match="no valid numeric values"):
        load_csv(path, "b")
    with pytest.raises(ValueError, match="'z' not found"):
        load_csv(path, "a", x_column="z")


def test_percentile_normalisation_reports_clipping(csv_file):
    rows = "\n".join(str(v) for v in list(range(50)) + [1000])
    config = SonificationConfig(normalization="percentile", percentile_low=0, percentile_high=90)
    data = load_csv(csv_file("v\n" + rows + "\n"), "v", config)
    assert data.primary.n_clipped > 0
    assert data.primary.frequencies.max() == pytest.approx(config.f_max)
    assert "clipped" in describe_dataset(data)


@pytest.mark.parametrize("reference,expected", [("mean", 20.0), ("median", 20.0), ("zero", 0.0), (25.0, 25.0)])
def test_reference_tone(csv_file, reference, expected):
    config = SonificationConfig(reference=reference)
    data = load_csv(csv_file("v\n10\n20\n30\n"), "v", config)
    assert data.reference_value == expected
    assert config.f_min <= data.reference_frequency <= config.f_max
    assert "Reference tone" in describe_dataset(data)


def test_italian_descriptions(csv_file):
    data = load_csv(csv_file("v\n1\n2\n"), "v")
    assert describe_position(data, 0, lang="it").startswith("Dato 1 di 2.")
    assert "Deviazione standard" in describe_dataset(data, lang="it")


@pytest.mark.parametrize("sep", [";", None])
def test_decimal_comma_in_a_column_with_text(csv_file, sep):
    path = csv_file("x;v;w\n0,5;12,5;2\nbad;30,5;3\n1,5;bad;4\n2,5;15,75;5\n")
    data = load_csv(path, ["v", "w"], sep=sep, decimal=",", x_column="x")
    np.testing.assert_allclose(data.primary.values, [12.5, np.nan, 15.75])
    np.testing.assert_allclose(data.x_values, [0.5, 1.5, 2.5])
    assert data.rows_dropped == 1


def test_nonfinite_csv_values_do_not_play_or_affect_axis(csv_file):
    path = csv_file("x,a,b\n0,1,5\n1,inf,6\n2,-inf,7\ninf,9,8\n3,3,9\n4,inf,-inf\n")
    data = load_csv(path, ["a", "b"], x_column="x")
    np.testing.assert_allclose(data.primary.values, [1, np.nan, np.nan, 3])
    assert np.isnan(data.primary.frequencies[1:3]).all()
    assert data.primary.n_valid == 2 and data.primary.n_missing == 3
    np.testing.assert_array_equal(data.x_values, [0, 1, 2, 3])
    assert data.rows_dropped == 2


def test_empty_column_after_axis_filter_names_column(csv_file):
    path = csv_file("x,a,b\n,2,3\n10,,4\n20,,5\n")
    with pytest.raises(ValueError, match="Column 'a' contains no valid numeric values"):
        load_csv(path, ["a", "b"], x_column="x")
