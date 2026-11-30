"""Plotly charts for the filtered sellers dashboard data."""

import textwrap

import pandas as pd
import plotly.graph_objects as go

from metrics import by_region, by_vendor, kpis
from theme import ACCENT, GREY, HIGHLIGHT, MUTED, fmt_money, fmt_units, style

_METRICS = {
    "units": ("units", "units sold"),
    "total_sales": ("total_sales", "total sales"),
    "avg_sales": ("avg_sales", "average sales"),
}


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
        fig = go.Figure()
        return style(fig, _wrapped_title(title))

    top = grouped.iloc[0]
    if metric == "avg_sales":
        title = (
            f"{above_average_count} {title_entity} {plural} above the "
            f"overall average of {fmt_money(overall_average, 2)}"
        )
    else:
        total = grouped[metric_column].sum()
        share = top[metric_column] / total * 100 if total else 0
        if group_by == "vendor":
            title = (
                f"{top[entity_column]} leads in {metric_label} with "
                f"{fmt_units(top[metric_column]) if metric == 'units' else fmt_money(top[metric_column])} "
                f"({share:.1f}% of the total)"
            )
        else:
            title = (
                f"{top[entity_column]} leads regions in {metric_label} with "
                f"{fmt_units(top[metric_column]) if metric == 'units' else fmt_money(top[metric_column])} "
                f"({share:.1f}% of the total)"
            )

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
        fmt_units(value) if metric == "units" else fmt_money(
            value, 2 if metric == "avg_sales" else 0
        )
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
    """Return a ranked horizontal bar chart of units sold."""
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
    """Return a ranked horizontal bar chart of total sales."""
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
    """Return average sales bars with a line for the overall average."""
    return _chart(
        df,
        "avg_sales",
        group_by=group_by,
        limit=limit,
        selected_vendor=selected_vendor,
    )


def chart_vendor_vs_peers(df: pd.DataFrame, vendor: str) -> go.Figure:
    """Compare one vendor with the filtered-set average on a percent scale."""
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
