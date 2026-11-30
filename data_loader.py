from pathlib import Path

import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).parent / "data" / "sellers.xlsx"

COLUMNS: dict[str, str | tuple[str, str]] = {
    "region": "REGION",
    "vendor": ("NAME", "LASTNAME"),
    "units": "SOLD UNITS",
    "total_sales": "TOTAL SALES",
    "avg_sales": "SALES AVERAGE",
}


@st.cache_data
def load_sellers() -> pd.DataFrame:
    if not DATA_PATH.is_file():
        raise FileNotFoundError(
            f"Seller workbook not found at {DATA_PATH}. "
            "Place sellers.xlsx in the data/ folder."
        )

    frame = pd.read_excel(DATA_PATH, engine="openpyxl")
    frame.columns = frame.columns.astype(str).str.strip()

    for column in frame.select_dtypes(include=["object", "string"]).columns:
        frame[column] = (
            frame[column]
            .map(lambda value: value.strip() if isinstance(value, str) else value)
            .replace("", pd.NA)
        )

    frame = frame.dropna(how="all").copy()

    source_columns = [
        column
        for source in COLUMNS.values()
        for column in (source if isinstance(source, tuple) else (source,))
    ]
    missing_columns = [column for column in source_columns if column not in frame.columns]
    if missing_columns:
        raise ValueError(
            "Seller workbook is missing required columns: "
            + ", ".join(missing_columns)
        )

    renamed_columns = {
        source: logical
        for logical, source in COLUMNS.items()
        if isinstance(source, str)
    }
    sellers = frame.rename(columns=renamed_columns).copy()

    first_name, last_name = COLUMNS["vendor"]
    sellers["vendor"] = (
        sellers[first_name]
        .astype("string")
        .fillna("")
        .str.cat(sellers[last_name].astype("string").fillna(""), sep=" ")
        .str.strip()
        .replace("", pd.NA)
    )
    sellers["region"] = sellers["region"].astype("string")

    for column in ("units", "total_sales", "avg_sales"):
        sellers[column] = pd.to_numeric(sellers[column], errors="raise")

    return sellers
