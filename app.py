import streamlit as st

from charts import (
    chart_avg_sales,
    chart_total_sales,
    chart_units,
    chart_vendor_vs_peers,
)
from data_loader import COLUMNS, load_sellers
from metrics import by_region, by_vendor, kpis, vendor_rank
from theme import fmt_money, fmt_units

st.set_page_config(layout="wide", page_title="Sellers dashboard")


def _loaded_column(logical_name):
    source_name = COLUMNS[logical_name]
    if logical_name in sellers.columns:
        return logical_name
    if isinstance(source_name, str) and source_name in sellers.columns:
        return source_name
    raise ValueError(
        f"Loaded seller data does not contain the mapped column for {logical_name!r}."
    )


st.title("Sellers dashboard")
st.write("Explore seller performance by region and review the underlying data.")

try:
    sellers = load_sellers()
except FileNotFoundError as error:
    st.error(str(error))
    st.stop()

region_column = _loaded_column("region")
regions = sorted(sellers[region_column].dropna().unique().tolist())
selected_regions = st.sidebar.multiselect(
    "Region",
    options=regions,
    default=regions,
)

# This filtered frame is shared by the KPI cards and every tab.
filtered_sellers = sellers.loc[
    sellers[region_column].isin(selected_regions)
].copy()
summary = kpis(filtered_sellers)

kpi_columns = st.columns([1.1, 1.5, 1.2, 0.8])
kpi_columns[0].metric("Total units", fmt_units(summary["total_units"]))
kpi_columns[1].metric("Total sales", fmt_money(summary["total_sales"]))
kpi_columns[2].metric("Average sales", fmt_money(summary["average_sales"], 2))
kpi_columns[3].metric("Vendors", fmt_units(summary["vendor_count"]))

table_tab, graphs_tab, vendor_tab = st.tabs(["Table", "Graphs", "Vendor"])

vendor_column = next(
    logical
    for logical, source in COLUMNS.items()
    if isinstance(source, tuple)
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
                COLUMNS["units"]: st.column_config.NumberColumn(
                    format="localized"
                ),
                COLUMNS["total_sales"]: st.column_config.NumberColumn(
                    format="dollar",
                    step=1,
                ),
                COLUMNS["avg_sales"]: st.column_config.NumberColumn(
                    format="dollar",
                    step=0.01,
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
            "Vendor",
            options=vendor_options,
            key="selected_vendor",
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

        def _delta_from_average(value, average):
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
                COLUMNS["units"]: st.column_config.NumberColumn(
                    format="localized"
                ),
                COLUMNS["total_sales"]: st.column_config.NumberColumn(
                    format="dollar",
                    step=1,
                ),
                COLUMNS["avg_sales"]: st.column_config.NumberColumn(
                    format="dollar",
                    step=0.01,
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
            "Group by:",
            options=["Vendor", "Region"],
            horizontal=True,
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
