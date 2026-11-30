import pandas as pd
import pytest

from data_loader import load_sellers


def test_sellers_file_loads_with_inspected_row_count():
    sellers = load_sellers()

    assert isinstance(sellers, pd.DataFrame)
    assert len(sellers) == 52


def test_units_and_total_sales_have_no_null_or_negative_values():
    sellers = load_sellers()

    for column in ("units", "total_sales"):
        invalid = sellers.loc[
            sellers[column].isna() | sellers[column].lt(0),
            ["vendor", column],
        ]
        assert invalid.empty, (
            f"Null or negative {column} values found: "
            f"{invalid.to_dict(orient='records')}"
        )


def test_each_vendor_belongs_to_exactly_one_region():
    sellers = load_sellers()
    invalid_vendors = []

    for vendor, rows in sellers.groupby("vendor", dropna=False):
        regions = rows["region"]
        unique_regions = regions.dropna().unique().tolist()
        if pd.isna(vendor) or regions.isna().any() or len(unique_regions) != 1:
            invalid_vendors.append(
                {
                    "vendor": None if pd.isna(vendor) else vendor,
                    "regions": regions.tolist(),
                }
            )

    assert not invalid_vendors, (
        f"Vendors assigned to zero or multiple regions: {invalid_vendors}"
    )


def test_missing_workbook_error_has_placement_instruction(tmp_path, monkeypatch):
    import data_loader

    data_loader.load_sellers.clear()
    monkeypatch.setattr(data_loader, "DATA_PATH", tmp_path / "missing.xlsx")

    with pytest.raises(
        FileNotFoundError, match="Place sellers.xlsx in the data/ folder"
    ):
        data_loader.load_sellers()
