# Sellers Dashboard

This Streamlit app loads seller records from Excel, filters the records by
Region, summarizes the filtered set, and displays seller and regional
performance. It uses pandas with the `openpyxl` engine to read the workbook.

## Setup on Windows

Use Python 3.11 or newer. From the `sellers_app` directory:

```cmd
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Data

Place the course workbook at `data/sellers.xlsx`, next to `app.py`. It contains
seller names and sales figures; public sharing was confirmed with the
instructor.

## Run and test

Run these commands from the `sellers_app` directory:

```cmd
pytest
streamlit run app.py
```

## Project structure

```text
sellers_app/
├── .gitignore
├── .streamlit/
│   └── config.toml
├── app.py
├── charts.py
├── data/
│   └── sellers.xlsx
├── data_loader.py
├── metrics.py
├── README.md
├── requirements.txt
├── sellers_dashboard.py
├── tests/
│   ├── test_charts.py
│   ├── test_data_loader.py
│   └── test_metrics.py
└── theme.py
```

## Screenshots

<!-- Add screenshots of the Units Sold, Total Sales, and Average Sales charts here. -->

## Average Sales definition

The workbook already supplies an Average Sales measure. The app uses that value
as provided for each vendor; it does not recalculate it as total sales divided
by units sold. This preserves the source measure and avoids redefining it. The
dashboard formats the measure as currency with two decimal places.

## Region filter

Use the Region selector in the sidebar to choose one or more regions. The
filtered selection is shared across the dashboard, so the KPI cards, table,
graphs, and available vendors all update together. If no regions are selected,
the app shows a message instead of an empty dashboard.

## Dashboard tabs

**Table:** View the seller records for the selected Regions, check how many
rows are shown, sort the columns, and download the filtered table as CSV.

**Graphs:** Compare Units Sold, Total Sales, and Average Sales across vendors or
Regions. The charts rank the results, highlight the leader (and selected vendor
when viewing vendors), and show the overall average on the Average Sales chart.

**Vendor:** Select a vendor from the currently filtered Regions to see their
Region, sales metrics, rank, source record, and a normalized comparison with
the filtered-set average. The workbook contains no date or product columns, so
this tab has no trend or product breakdown.

## Data mapping

`data_loader.py` defines the source-header mapping in `COLUMNS`, including the
combination of the workbook's vendor-name fields into one display name.

The loader trims whitespace, normalizes logical field types, and drops fully
empty rows. If the workbook is missing, the app asks you to place
`sellers.xlsx` in the `data/` folder.
