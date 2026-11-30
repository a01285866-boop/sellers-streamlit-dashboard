import pandas as pd
import pytest

from data_loader import load_sellers
from metrics import by_region, by_vendor, kpis, vendor_rank


def test_vendor_totals_match_kpis():
    sellers = load_sellers()

    vendor_totals = by_vendor(sellers)
    overall = kpis(sellers)

    assert vendor_totals["units"].sum() == overall["total_units"]
    assert vendor_totals["total_sales"].sum() == overall["total_sales"]


def test_region_totals_match_vendor_totals():
    sellers = load_sellers()

    vendor_totals = by_vendor(sellers)
    region_totals = by_region(sellers)

    assert region_totals["units"].sum() == vendor_totals["units"].sum()
    assert region_totals["total_sales"].sum() == vendor_totals["total_sales"].sum()


def test_empty_dataframe_is_safe():
    empty = pd.DataFrame()

    assert list(by_vendor(empty).columns) == [
        "vendor",
        "units",
        "total_sales",
        "avg_sales",
    ]
    assert list(by_region(empty).columns) == [
        "region",
        "units",
        "total_sales",
        "avg_sales",
    ]
    assert kpis(empty) == {
        "total_units": 0,
        "total_sales": 0,
        "average_sales": 0.0,
        "vendor_count": 0,
    }
    assert vendor_rank(empty, "unknown", "units")["rank"] is None


def test_vendor_rank_reports_rank_and_percentile():
    sellers = pd.DataFrame(
        {
            "vendor": ["A", "B", "C"],
            "units": [30, 20, 10],
            "total_sales": [300, 200, 100],
            "avg_sales": [10, 10, 10],
        }
    )

    result = vendor_rank(sellers, "A", "units")

    assert result["rank"] == 1
    assert result["percentile"] == pytest.approx(100)
