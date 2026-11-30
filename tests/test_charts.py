import re

import pytest

from pulse_admin import charts


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, "—"),
        (0, "0"),
        (7, "7"),
        (1284, "1,284"),
        (9999, "9,999"),
        (10000, "10K"),
        (12900, "12.9K"),
        (11230, "11.2K"),
        (999_949, "999.9K"),
        (999_960, "1M"),
        (4_200_000, "4.2M"),
        (999_960_000, "1B"),
        (3_000_000_000, "3B"),
        (-15000, "-15K"),
        (12.5, "12.5"),
        (1234.56, "1,234.6"),
    ],
)
def test_compact(value, expected):
    assert charts.compact(value) == expected


@pytest.mark.parametrize(
    "peak,expected",
    [
        (0, [0, 1, 2, 3, 4]),
        (None, [0, 1, 2, 3, 4]),
        (-3, [0, 1, 2, 3, 4]),
        (3, [0, 1, 2, 3]),
        (10, [0, 5, 10]),
        (0.5, [0, 1]),
        (23, [0, 10, 20, 30]),
        (100, [0, 25, 50, 75, 100]),
        (1234, [0, 500, 1000, 1500]),
    ],
)
def test_nice_ticks(peak, expected):
    ticks = charts.nice_ticks(peak)
    assert ticks == expected
    if peak and peak > 0:
        assert ticks[-1] >= peak


def test_label_indices():
    assert charts._label_indices(4) == {0, 1, 2, 3}
    indices = charts._label_indices(30)
    assert 29 in indices and len(indices) <= 6
    steps = sorted(indices)
    assert len({b - a for a, b in zip(steps, steps[1:], strict=False)}) == 1


def test_slot():
    assert charts._slot(0) == 1
    assert charts._slot(8) == 1
    assert charts._slot(0, 20) == 8
    assert charts._slot(0, -3) == 1


def test_line_chart_single_series_has_area_and_no_legend():
    html = charts.line_chart(["a", "b", "c"], [{"name": "Orders", "values": [1, 5, 2]}], title="T")
    assert "pa-area" in html and "pa-line" in html
    assert "pa-legend" not in html
    assert 'data-pulse-chart="' in html
    assert "<table>" in html and "View as table" in html


def test_line_chart_multi_series_legend_and_padding():
    html = charts.line_chart(
        ["a", "b", "c"],
        [{"name": "A", "values": [1]}, {"name": "B", "values": [None, 2, 3], "slot": 3}],
        area=True,
    )
    assert html.count('class="pa-line') == 2
    assert "pa-area" not in html  # area only for a single series
    assert "pa-legend" in html and "pa-series-3" in html


def test_charts_escape_labels():
    html = charts.line_chart(["<b>x</b>"], [{"name": "<script>", "values": [1]}])
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    bars = charts.bar_list([{"label": "<i>", "value": 1}])
    assert "<i>" not in bars


def test_empty_charts():
    assert "No data" in charts.line_chart([], [])
    assert "No data" in charts.column_chart([], [])
    assert "Nothing to show" in charts.bar_list([])
    assert "Nothing to show" in charts.segmented_bar([{"label": "a", "value": 0}])
    assert charts.sparkline([1]) == ""


def test_column_chart_stacks_and_dense():
    html = charts.column_chart(
        ["a", "b"], [{"name": "x", "values": [1, 0]}, {"name": "y", "values": [2, 3]}]
    )
    assert html.count('class="pa-col') == 3  # zero value skipped
    assert "pa-dense" not in html
    dense = charts.column_chart([str(i) for i in range(20)], [{"name": "x", "values": [1] * 20}])
    assert "pa-dense" in dense


def test_sparkline():
    html = charts.sparkline([0, 2, 1, 4], label="Trend")
    assert 'aria-label="Trend"' in html and "pa-spark-dot" in html
    flat = charts.sparkline([0, 0, 0])
    assert "pa-spark-line" in flat


def test_bar_list():
    html = charts.bar_list(
        [{"label": "A", "value": 10, "share": 50.0}, {"label": "Other", "value": 5, "other": True}],
        slot=2,
    )
    assert 'width="100.0"' in html and 'width="50.0"' in html
    assert "pa-bar-other" in html and "50.0%" in html and "pa-series-2" in html
    zero = charts.bar_list([{"label": "A", "value": 0}])
    assert 'width="0.0"' in zero


def test_segmented_bar():
    html = charts.segmented_bar(
        [
            {"label": "A", "value": 3},
            {"label": "B", "value": 0},
            {"label": "C", "value": 1, "slot": 5},
        ]
    )
    assert html.count('class="pa-seg pa-series') == 2
    assert html.count("pa-seg-gap") == 1
    assert "75.0%" in html and "pa-series-5" in html


@pytest.mark.parametrize(
    "delta,kwargs,tone,text",
    [
        (None, {}, "flat", "—"),
        (12.5, {}, "good", "+12.5%"),
        (-3.0, {}, "bad", "-3%"),
        (0, {}, "flat", "0%"),
        (5, {"up_is_good": False}, "bad", "+5%"),
        (-5, {"up_is_good": False}, "good", "-5%"),
    ],
)
def test_delta_badge(delta, kwargs, tone, text):
    html = charts.delta_badge(delta, **kwargs)
    assert f"pa-delta-{tone}" in html
    assert text in html


def test_geometry_is_inside_viewbox():
    html = charts.line_chart(["a", "b"], [{"name": "A", "values": [0, 10]}])
    numbers = [float(n) for n in re.findall(r"M([\d.]+),([\d.]+)", html)[0]]
    assert 0 <= numbers[0] <= charts.VIEW_W and 0 <= numbers[1] <= charts.VIEW_H
