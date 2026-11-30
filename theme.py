import math

import plotly.graph_objects as go

ACCENT, HIGHLIGHT, GREY, DARK, MUTED = (
    "#0072B2",
    "#D55E00",
    "#BFBFBF",
    "#404040",
    "#7f7f7f",
)


def style(fig, title, height=420):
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


def fmt_units(n):
    try:
        value = float(n)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(value):
        return "—"
    return f"{value:,.0f}"


def fmt_money(n, decimals=0):
    try:
        value = float(n)
    except (TypeError, ValueError):
        return "$—"
    if not math.isfinite(value):
        return "$—"
    return f"${value:,.{decimals}f}"
