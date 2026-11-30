"""Pure aggregation and ranking helpers for seller data."""

import pandas as pd

METRIC_COLUMNS = ("units", "total_sales", "avg_sales")


def _empty_grouped(group_column: str) -> pd.DataFrame:
    return pd.DataFrame(columns=[group_column, *METRIC_COLUMNS])


def _group_metrics(df: pd.DataFrame, group_column: str) -> pd.DataFrame:
    if df.empty:
        return _empty_grouped(group_column)

    required = {group_column, "units", "total_sales"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"DataFrame is missing required columns: {sorted(missing)}")

    grouped = df.groupby(group_column, dropna=False, sort=False)
    result = grouped[["units", "total_sales"]].sum().reset_index()
    if "avg_sales" in df.columns:
        averages = grouped["avg_sales"].mean().rename("avg_sales").reset_index()
        result = result.merge(averages, on=group_column, how="left")
    else:
        result["avg_sales"] = result["total_sales"].div(result["units"]).where(
            result["units"].ne(0), 0
        )
    return result[[group_column, *METRIC_COLUMNS]]


def by_vendor(df: pd.DataFrame) -> pd.DataFrame:
    """Return units, sales, and average sales grouped by vendor."""
    return _group_metrics(df, "vendor")


def by_region(df: pd.DataFrame) -> pd.DataFrame:
    """Return units, sales, and average sales grouped by region."""
    return _group_metrics(df, "region")


def kpis(df: pd.DataFrame) -> dict[str, int | float]:
    """Return overall totals, average sales, and distinct vendor count."""
    if df.empty:
        return {
            "total_units": 0,
            "total_sales": 0,
            "average_sales": 0.0,
            "vendor_count": 0,
        }

    required = {"units", "total_sales", "vendor"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"DataFrame is missing required columns: {sorted(missing)}")

    total_units = df["units"].sum()
    total_sales = df["total_sales"].sum()
    if "avg_sales" in df.columns:
        average_sales = df["avg_sales"].mean()
    else:
        average_sales = total_sales / total_units if total_units else 0.0
    return {
        "total_units": total_units,
        "total_sales": total_sales,
        "average_sales": average_sales,
        "vendor_count": int(df["vendor"].nunique(dropna=True)),
    }


def vendor_rank(
    df: pd.DataFrame, vendor: str, metric: str
) -> dict[str, str | int | float | None]:
    """Rank a vendor within this dataset; percentile runs from 0 to 100."""
    if metric not in METRIC_COLUMNS:
        raise ValueError(f"metric must be one of {METRIC_COLUMNS}")

    grouped = by_vendor(df)
    matching = grouped.loc[grouped["vendor"].eq(vendor)]
    if matching.empty:
        return {
            "vendor": vendor,
            "metric": metric,
            "value": None,
            "rank": None,
            "percentile": None,
        }

    values = pd.to_numeric(grouped[metric], errors="coerce")
    rank = values.rank(method="min", ascending=False)
    percentile = values.rank(method="average", ascending=True, pct=True) * 100
    index = matching.index[0]
    return {
        "vendor": vendor,
        "metric": metric,
        "value": values.loc[index],
        "rank": int(rank.loc[index]),
        "percentile": float(percentile.loc[index]),
    }
