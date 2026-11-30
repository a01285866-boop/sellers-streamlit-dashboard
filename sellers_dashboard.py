"""Single-file Streamlit dashboard for the sellers workbook."""

from __future__ import annotations

import math
import textwrap
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA_PATH = Path(__file__).parent / "data" / "sellers.xlsx"

COLUMNS: dict[str, str | tuple[str, str]] = {
    "region": "REGION",
    "vendor": ("NAME", "LASTNAME"),
    "units": "SOLD UNITS",
    "total_sales": "TOTAL SALES",
    "avg_sales": "SALES AVERAGE",
}

ACCENT, HIGHLIGHT, GREY, DARK, MUTED = (
    "#0072B2",
    "#D55E00",
    "#BFBFBF",
    "#404040",
    "#7f7f7f",
)
METRIC_COLUMNS = ("units", "total_sales", "avg_sales")
_METRICS = {
    "units": ("units", "units sold"),
    "total_sales": ("total_sales", "total sales"),
    "avg_sales": ("avg_sales", "average sales"),
}


@st.cache_data
def load_sellers() -> pd.DataFrame:
    """Read, clean, and normalize the workbook's seller data."""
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
    """Aggregate units, sales, and average sales by vendor."""
    return _group_metrics(df, "vendor")


def by_region(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate units, sales, and average sales by Region."""
    return _group_metrics(df, "region")


def kpis(df: pd.DataFrame) -> dict[str, int | float]:
    """Calculate totals and vendor count for the provided data."""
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
    """Return a vendor's rank and percentile within the supplied data."""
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


def style(fig: go.Figure, title: str, height: int = 420) -> go.Figure:
    fig.update_layout(
        template="simple_white",
        height=height,
        showlegend=False,
        title=dict(text=title, x=0, xanchor="left", font=dict(size=18, color=DARK)),
        margin=dict(l=10, r=40, t=70, b=30),
        font=dict(family="Inter, Arial, sans-serif", color=DARK),
    )
    fig.update_xaxes(showgrid=False, linecolor=GREY, tickfont=dict(color=MUTED))
    fig.update_yaxes(showgrid=False, linecolor=GREY, tickfont=dict(color=MUTED))
    return fig


def fmt_units(n: float | int) -> str:
    try:
        value = float(n)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(value):
        return "—"
    return f"{value:,.0f}"


def fmt_money(n: float | int, decimals: int = 0) -> str:
    try:
        value = float(n)
    except (TypeError, ValueError):
        return "$—"
    if not math.isfinite(value):
        return "$—"
    return f"${value:,.{decimals}f}"


def _wrapped_title(title: str) -> str:
    return "<br>".join(
        textwrap.wrap(title, width=72, break_long_words=True, break_on_hyphens=False)
    )


def _chart(
    df: pd.DataFrame,
    metric: str,
    *,
    group_by: str = "vendor",
    limit: int | None = None,
    selected_vendor: str | None = None,
) -> go.Figure:
    if group_by not in ("vendor", "region"):
        raise ValueError("group_by must be 'vendor' or 'region'")

    entity_column = group_by
    grouped = by_region(df) if group_by == "region" else by_vendor(df)
    metric_column, metric_label = _METRICS[metric]
    grouped = grouped.sort_values(
        metric_column, ascending=False, kind="stable"
    ).reset_index(drop=True)

    overall_average = kpis(df)["average_sales"]
    average_entity = "vendor" if group_by == "vendor" else "region"
    average_entities = f"{average_entity}s"
    above_average_count = int(grouped["avg_sales"].gt(overall_average).sum())
    title_entity = average_entity if above_average_count == 1 else average_entities
    plural = "is" if above_average_count == 1 else "are"

    if grouped.empty:
        title = f"No {average_entities} have data for {metric_label}"
        return style(go.Figure(), _wrapped_title(title))

    top = grouped.iloc[0]
    if metric == "avg_sales":
        title = (
            f"{above_average_count} {title_entity} {plural} above the "
            f"overall average of {fmt_money(overall_average, 2)}"
        )
    else:
        total = grouped[metric_column].sum()
        share = top[metric_column] / total * 100 if total else 0
        value = (
            fmt_units(top[metric_column])
            if metric == "units"
            else fmt_money(top[metric_column])
        )
        leader = (
            f"{top[entity_column]} leads in {metric_label}"
            if group_by == "vendor"
            else f"{top[entity_column]} leads regions in {metric_label}"
        )
        title = f"{leader} with {value} ({share:.1f}% of the total)"

    chart_data = grouped if limit is None else grouped.head(limit)
    if (
        limit is not None
        and group_by == "vendor"
        and selected_vendor is not None
        and selected_vendor not in chart_data[entity_column].tolist()
    ):
        # Keep the selected vendor visible even when outside the top-15 slice.
        selected_row = grouped.loc[grouped[entity_column].eq(selected_vendor)]
        if not selected_row.empty:
            chart_data = (
                pd.concat([chart_data, selected_row], ignore_index=True)
                .sort_values(metric_column, ascending=False, kind="stable")
                .reset_index(drop=True)
            )

    labels = chart_data[entity_column].astype(str).tolist()
    values = chart_data[metric_column].tolist()
    label_values = [
        fmt_units(value)
        if metric == "units"
        else fmt_money(value, 2 if metric == "avg_sales" else 0)
        for value in values
    ]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker_color=[
                HIGHLIGHT
                if group_by == "vendor" and label == selected_vendor
                else ACCENT
                if index == 0
                else GREY
                for index, label in enumerate(labels)
            ],
            text=label_values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>%{x:,.2f}<extra></extra>",
        )
    )
    style(fig, _wrapped_title(title), height=max(420, 90 + len(labels) * 32))
    fig.update_xaxes(rangemode="tozero", automargin=True)
    fig.update_yaxes(autorange="reversed", automargin=True)

    if metric == "avg_sales":
        fig.add_vline(
            x=overall_average,
            line_dash="dash",
            line_color=GREY,
            annotation_text=f"Overall average {fmt_money(overall_average, 2)}",
            annotation_position="top",
            annotation_font=dict(color=MUTED, size=11),
        )
    return fig


def chart_units(
    df: pd.DataFrame,
    *,
    group_by: str = "vendor",
    limit: int | None = None,
    selected_vendor: str | None = None,
) -> go.Figure:
    return _chart(
        df,
        "units",
        group_by=group_by,
        limit=limit,
        selected_vendor=selected_vendor,
    )


def chart_total_sales(
    df: pd.DataFrame,
    *,
    group_by: str = "vendor",
    limit: int | None = None,
    selected_vendor: str | None = None,
) -> go.Figure:
    return _chart(
        df,
        "total_sales",
        group_by=group_by,
        limit=limit,
        selected_vendor=selected_vendor,
    )


def chart_avg_sales(
    df: pd.DataFrame,
    *,
    group_by: str = "vendor",
    limit: int | None = None,
    selected_vendor: str | None = None,
) -> go.Figure:
    return _chart(
        df,
        "avg_sales",
        group_by=group_by,
        limit=limit,
        selected_vendor=selected_vendor,
    )


def chart_vendor_vs_peers(df: pd.DataFrame, vendor: str) -> go.Figure:
    grouped = by_vendor(df)
    match = grouped.loc[grouped["vendor"].eq(vendor)]
    if match.empty:
        raise ValueError(f"Vendor {vendor!r} is not present in the filtered data.")

    averages = grouped[["units", "total_sales", "avg_sales"]].mean()
    vendor_values = match.iloc[0][["units", "total_sales", "avg_sales"]]

    # Normalize each measure so 100% represents the filtered-set average.
    def percentage_of_average(value: float, average: float) -> float:
        if average == 0:
            return 100.0 if value == 0 else 0.0
        return float(value / average * 100)

    normalized = [
        percentage_of_average(vendor_values[metric], averages[metric])
        for metric in ("units", "total_sales", "avg_sales")
    ]
    unit_delta = normalized[0] - 100
    average_sales_delta = normalized[2] - 100

    if abs(unit_delta) < 0.05:
        units_summary = "sells the average number of units"
    else:
        comparison = "more" if unit_delta > 0 else "fewer"
        units_summary = (
            f"sells {abs(unit_delta):.1f}% {comparison} units than the average vendor"
        )

    if abs(average_sales_delta) < 0.05:
        sales_summary = "average sales match the filtered-set average"
    else:
        comparison = "higher" if average_sales_delta > 0 else "lower"
        sales_summary = (
            f"average sales are {abs(average_sales_delta):.1f}% {comparison} "
            "than the filtered-set average"
        )

    title = f"{vendor} {units_summary}; {sales_summary}."
    labels = ["Units sold", "Total sales", "Average sales"]
    fig = go.Figure(
        [
            go.Bar(
                name=vendor,
                x=labels,
                y=normalized,
                marker_color=HIGHLIGHT,
                text=[f"{value:.1f}% selected" for value in normalized],
                textposition="outside",
                hovertemplate="%{x}<br>%{y:.1f}% of average<extra></extra>",
            ),
            go.Bar(
                name="Filtered-set average",
                x=labels,
                y=[100.0, 100.0, 100.0],
                marker_color=GREY,
                text=["100% average"] * len(labels),
                textposition="outside",
                hovertemplate="%{x}<br>100% of average<extra></extra>",
            ),
        ]
    )
    style(fig, _wrapped_title(title))
    fig.update_layout(barmode="group")
    fig.update_yaxes(rangemode="tozero", ticksuffix="%")
    return fig


def _loaded_column(logical_name: str, sellers: pd.DataFrame) -> str:
    source_name = COLUMNS[logical_name]
    if logical_name in sellers.columns:
        return logical_name
    if isinstance(source_name, str) and source_name in sellers.columns:
        return source_name
    raise ValueError(
        f"Loaded seller data does not contain the mapped column for {logical_name!r}."
    )


st.set_page_config(layout="wide", page_title="Sellers dashboard")
st.title("Sellers dashboard")
st.write("Explore seller performance by region and review the underlying data.")

try:
    sellers = load_sellers()
except FileNotFoundError as error:
    st.error(str(error))
    st.stop()

region_column = _loaded_column("region", sellers)
regions = sorted(sellers[region_column].dropna().unique().tolist())
selected_regions = st.sidebar.multiselect("Region", options=regions, default=regions)

# The same filtered rows drive the KPIs, table, charts, and vendor detail.
filtered_sellers = sellers.loc[sellers[region_column].isin(selected_regions)].copy()
summary = kpis(filtered_sellers)

kpi_columns = st.columns([1.1, 1.5, 1.2, 0.8])
kpi_columns[0].metric("Total units", fmt_units(summary["total_units"]))
kpi_columns[1].metric("Total sales", fmt_money(summary["total_sales"]))
kpi_columns[2].metric("Average sales", fmt_money(summary["average_sales"], 2))
kpi_columns[3].metric("Vendors", fmt_units(summary["vendor_count"]))

table_tab, graphs_tab, vendor_tab = st.tabs(["Table", "Graphs", "Vendor"])

vendor_column = next(
    logical for logical, source in COLUMNS.items() if isinstance(source, tuple)
)
table_data = filtered_sellers.drop(columns=list(COLUMNS[vendor_column]))
table_data = table_data.rename(
    columns={
        logical: source
        for logical, source in COLUMNS.items()
        if isinstance(source, str) and logical in table_data.columns
    }
)
display_vendor_column = vendor_column.title()
table_data = table_data.rename(columns={vendor_column: display_vendor_column})
display_region_column = COLUMNS["region"]
table_data = table_data[
    [display_region_column, display_vendor_column]
    + [
        column
        for column in table_data.columns
        if column not in (display_region_column, display_vendor_column)
    ]
]

with table_tab:
    st.caption(f"Showing {len(filtered_sellers)} of {len(sellers)} rows")
    if not selected_regions:
        st.info("Select at least one Region in the sidebar to display seller data.")
    else:
        st.dataframe(
            table_data,
            column_config={
                COLUMNS["units"]: st.column_config.NumberColumn(format="localized"),
                COLUMNS["total_sales"]: st.column_config.NumberColumn(
                    format="dollar", step=1
                ),
                COLUMNS["avg_sales"]: st.column_config.NumberColumn(
                    format="dollar", step=0.01
                ),
            },
            hide_index=True,
            use_container_width=True,
        )
    st.download_button(
        "Download filtered table as CSV",
        data=table_data.to_csv(index=False),
        file_name="sellers_filtered.csv",
        mime="text/csv",
        disabled=filtered_sellers.empty,
    )

vendor_options = sorted(
    filtered_sellers[vendor_column].dropna().unique().tolist(),
    key=str.casefold,
)
selected_vendor = None
with vendor_tab:
    if not vendor_options:
        st.info("No vendors are available for the selected Region filter.")
    else:
        if st.session_state.get("selected_vendor") not in vendor_options:
            st.session_state["selected_vendor"] = vendor_options[0]
        selected_vendor = st.selectbox(
            "Vendor", options=vendor_options, key="selected_vendor"
        )
        vendor_rows = filtered_sellers.loc[
            filtered_sellers[vendor_column].eq(selected_vendor)
        ]
        vendor_summary = by_vendor(vendor_rows).iloc[0]
        filtered_vendor_summary = by_vendor(filtered_sellers)
        filtered_averages = filtered_vendor_summary[
            ["units", "total_sales", "avg_sales"]
        ].mean()
        vendor_count = len(filtered_vendor_summary)
        rank_summary = vendor_rank(filtered_sellers, selected_vendor, "total_sales")
        rank_position = rank_summary["rank"]
        if rank_position is None:
            st.error(f"Could not rank {selected_vendor!r} in the filtered data.")
            st.stop()

        def _delta_from_average(value: float, average: float) -> str:
            if average == 0:
                return "+0.0% vs avg" if value == 0 else "N/A vs avg"
            return f"{(value / average - 1) * 100:+.1f}% vs avg"

        st.header(selected_vendor)
        vendor_regions = vendor_rows[region_column].dropna().unique().tolist()
        st.write(f"Region: {', '.join(vendor_regions)}")

        vendor_kpis = st.columns(4)
        vendor_kpis[0].metric(
            "Units sold",
            fmt_units(vendor_summary["units"]),
            delta=_delta_from_average(
                vendor_summary["units"], filtered_averages["units"]
            ),
        )
        vendor_kpis[1].metric(
            "Total sales",
            fmt_money(vendor_summary["total_sales"]),
            delta=_delta_from_average(
                vendor_summary["total_sales"], filtered_averages["total_sales"]
            ),
        )
        vendor_kpis[2].metric(
            "Average sales",
            fmt_money(vendor_summary["avg_sales"], 2),
            delta=_delta_from_average(
                vendor_summary["avg_sales"], filtered_averages["avg_sales"]
            ),
        )
        average_rank = (vendor_count + 1) / 2
        vendor_kpis[3].metric(
            "Rank by total sales",
            f"#{rank_position} of {vendor_count}",
            delta=f"{rank_position - average_rank:+.1f} positions vs avg rank",
            delta_color="inverse",
        )

        vendor_raw_data = vendor_rows.drop(columns=[vendor_column]).rename(
            columns={
                logical: source
                for logical, source in COLUMNS.items()
                if isinstance(source, str) and logical in vendor_rows.columns
            }
        )
        st.dataframe(
            vendor_raw_data,
            column_config={
                COLUMNS["units"]: st.column_config.NumberColumn(format="localized"),
                COLUMNS["total_sales"]: st.column_config.NumberColumn(
                    format="dollar", step=1
                ),
                COLUMNS["avg_sales"]: st.column_config.NumberColumn(
                    format="dollar", step=0.01
                ),
            },
            hide_index=True,
            use_container_width=True,
        )
        st.plotly_chart(
            chart_vendor_vs_peers(filtered_sellers, selected_vendor),
            use_container_width=True,
            key="vendor_comparison_chart",
        )
        st.caption(
            f"Orange bars show {selected_vendor}; grey bars show the filtered-set "
            "average (100%)."
        )
        st.caption(
            "The workbook has no date or product columns, so no trend or product "
            "breakdown is available."
        )

with graphs_tab:
    if filtered_sellers.empty:
        st.info("No seller data matches the selected Region filter.")
    else:
        group_label = st.radio(
            "Group by:", options=["Vendor", "Region"], horizontal=True
        )
        group_by = group_label.lower()
        grouped_sellers = (
            by_region(filtered_sellers)
            if group_by == "region"
            else by_vendor(filtered_sellers)
        )
        chart_limit = None
        if group_by == "vendor" and len(grouped_sellers) > 15:
            show_all_vendors = st.checkbox("Show all vendors", value=False)
            if not show_all_vendors:
                chart_limit = 15

        st.plotly_chart(
            chart_units(
                filtered_sellers,
                group_by=group_by,
                limit=chart_limit,
                selected_vendor=selected_vendor,
            ),
            use_container_width=True,
            key="units_chart",
        )
        st.plotly_chart(
            chart_total_sales(
                filtered_sellers,
                group_by=group_by,
                limit=chart_limit,
                selected_vendor=selected_vendor,
            ),
            use_container_width=True,
            key="total_sales_chart",
        )
        st.plotly_chart(
            chart_avg_sales(
                filtered_sellers,
                group_by=group_by,
                limit=chart_limit,
                selected_vendor=selected_vendor,
            ),
            use_container_width=True,
            key="avg_sales_chart",
        )
