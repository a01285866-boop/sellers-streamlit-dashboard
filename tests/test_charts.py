import pandas as pd
import plotly.graph_objects as go
import pytest

from charts import (
    chart_avg_sales,
    chart_total_sales,
    chart_units,
    chart_vendor_vs_peers,
)
from metrics import by_vendor, vendor_rank
from theme import HIGHLIGHT


@pytest.fixture
def sellers():
    return pd.DataFrame(
        {
            "vendor": ["A", "B", "C"],
            "region": ["North", "South", "North"],
            "units": [30, 20, 10],
            "total_sales": [300, 200, 100],
            "avg_sales": [14.0, 10.0, 8.0],
        }
    )


@pytest.mark.parametrize(
    ("chart_function", "metric"),
    [
        (chart_units, "units"),
        (chart_total_sales, "total_sales"),
        (chart_avg_sales, "avg_sales"),
    ],
)
def test_vendor_charts_match_by_vendor(sellers, chart_function, metric):
    fig = chart_function(sellers)
    expected = by_vendor(sellers).sort_values(metric, ascending=False)

    assert isinstance(fig, go.Figure)
    assert len(fig.data[0].x) == len(expected)
    assert list(fig.data[0].x) == expected[metric].tolist()
    assert list(fig.data[0].y) == expected["vendor"].tolist()


def test_average_sales_chart_includes_overall_average_line(sellers):
    fig = chart_avg_sales(sellers)

    assert fig.layout.shapes
    assert fig.layout.shapes[0].line.dash == "dash"
    assert fig.layout.title.text.startswith("1 vendor is above the overall average")


def test_charts_support_region_grouping(sellers):
    fig = chart_units(sellers, group_by="region")

    assert len(fig.data[0].x) == 2
    assert list(fig.data[0].y) == ["North", "South"]


def test_chart_limit_keeps_only_requested_number_of_top_vendors(sellers):
    many_sellers = pd.concat(
        [
            sellers.assign(vendor=lambda frame: frame["vendor"] + str(index))
            for index in range(7)
        ],
        ignore_index=True,
    )

    fig = chart_units(many_sellers, limit=15)
    full_fig = chart_units(many_sellers)

    assert len(fig.data[0].x) == 15
    assert len(full_fig.data[0].x) == len(by_vendor(many_sellers))
    assert full_fig.layout.height > fig.layout.height


def test_selected_vendor_is_highlighted_in_vendor_charts(sellers):
    fig = chart_units(sellers, selected_vendor="B")

    assert list(fig.data[0].y) == ["A", "B", "C"]
    assert list(fig.data[0].marker.color) == ["#0072B2", HIGHLIGHT, "#BFBFBF"]


def test_selected_vendor_is_added_to_top_15_for_highlighting(sellers):
    many_sellers = pd.concat(
        [
            sellers.assign(vendor=lambda frame: frame["vendor"] + str(index))
            for index in range(7)
        ],
        ignore_index=True,
    )
    selected_vendor = "C6"

    fig = chart_units(many_sellers, limit=15, selected_vendor=selected_vendor)

    assert selected_vendor in fig.data[0].y
    assert HIGHLIGHT in fig.data[0].marker.color


def test_vendor_comparison_normalizes_filtered_average_to_100_percent():
    sellers = pd.DataFrame(
        {
            "vendor": ["A", "B", "C"],
            "units": [10, 20, 30],
            "total_sales": [100, 200, 300],
            "avg_sales": [1.0, 2.0, 3.0],
        }
    )

    fig = chart_vendor_vs_peers(sellers, "B")

    assert list(fig.data[0].y) == [100.0, 100.0, 100.0]
    assert list(fig.data[1].y) == [100.0, 100.0, 100.0]
    assert fig.data[0].marker.color == HIGHLIGHT


def test_vendor_rank_reports_selected_vendor_position():
    sellers = pd.DataFrame(
        {
            "vendor": ["A", "B", "C"],
            "units": [10, 20, 30],
            "total_sales": [100, 300, 200],
            "avg_sales": [1.0, 2.0, 3.0],
        }
    )

    result = vendor_rank(sellers, "B", "total_sales")

    assert result["rank"] == 1
    assert result["value"] == 300


def test_single_zero_units_vendor_and_long_name_are_safe():
    vendor = "A vendor name that is intentionally long " * 3
    sellers = pd.DataFrame(
        {
            "vendor": [vendor],
            "units": [0],
            "total_sales": [0],
            "avg_sales": [0.0],
        }
    )

    units_fig = chart_units(sellers, selected_vendor=vendor)
    comparison_fig = chart_vendor_vs_peers(sellers, vendor)

    assert list(units_fig.data[0].x) == [0]
    assert "<br>" in units_fig.layout.title.text
    assert list(comparison_fig.data[0].y) == [100.0, 100.0, 100.0]
    assert "<br>" in comparison_fig.layout.title.text
