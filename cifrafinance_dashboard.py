
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(
    page_title="ЦифраФинанс — кредитный портфель",
    layout="wide"
)

# -------------------------
# Загрузка данных
# -------------------------
df = pd.read_csv("cifrafinance_dashboard_data.csv")
df["issue_date"] = pd.to_datetime(df["issue_date"])

st.title("ЦифраФинанс — мониторинг кредитного портфеля")

# -------------------------
# Фильтры
# -------------------------
st.sidebar.header("Фильтры")

selected_regions = st.sidebar.multiselect(
    "Регион",
    options=sorted(df["region"].unique()),
    default=sorted(df["region"].unique())
)

selected_channels = st.sidebar.multiselect(
    "Канал",
    options=sorted(df["channel"].unique()),
    default=sorted(df["channel"].unique())
)

selected_products = st.sidebar.multiselect(
    "Продукт",
    options=sorted(df["loan_product"].unique()),
    default=sorted(df["loan_product"].unique())
)

min_date = df["issue_date"].min().date()
max_date = df["issue_date"].max().date()

date_range = st.sidebar.date_input(
    "Период выдачи",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

# -------------------------
# Применение фильтров
# -------------------------
filtered_df = df[
    df["region"].isin(selected_regions)
    & df["channel"].isin(selected_channels)
    & df["loan_product"].isin(selected_products)
].copy()

if len(date_range) == 2:
    start_date, end_date = date_range

    filtered_df = filtered_df[
        (filtered_df["issue_date"].dt.date >= start_date)
        & (filtered_df["issue_date"].dt.date <= end_date)
    ]

# -------------------------
# KPI
# -------------------------
LGD = 0.60

portfolio_volume = filtered_df["loan_amount"].sum()
current_dr = filtered_df["is_default"].mean()
avg_dti = filtered_df["dti_ratio"].mean()

expected_loss = current_dr * portfolio_volume * LGD

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Объём портфеля",
    f"{portfolio_volume / 1_000_000:,.1f} млн ₽"
)

col2.metric(
    "Default rate",
    f"{current_dr:.2%}",
    delta=f"{(current_dr - 0.10) * 100:.2f} п.п. к цели",
    delta_color="inverse"
)

col3.metric(
    "Expected Loss",
    f"{expected_loss / 1_000_000:,.1f} млн ₽"
)

col4.metric(
    "Средний DTI",
    f"{avg_dti:.1f}%"
)

st.caption(
    f"Кредитов в текущей выборке: {len(filtered_df):,} | "
    "Целевой default rate: 10% | LGD: 60%"
)

# -------------------------
# Динамика по кварталам
# -------------------------
quarterly = (
    filtered_df
    .assign(
        quarter=filtered_df["issue_date"]
        .dt.to_period("Q")
        .astype(str)
    )
    .groupby("quarter")
    .agg(
        loans=("loan_id", "count"),
        default_rate=("is_default", "mean")
    )
    .reset_index()
)

quarterly["default_rate"] = quarterly["default_rate"] * 100

fig_quarter = make_subplots(
    specs=[[{"secondary_y": True}]]
)

fig_quarter.add_trace(
    go.Bar(
        x=quarterly["quarter"],
        y=quarterly["loans"],
        name="Выдано кредитов"
    ),
    secondary_y=False
)

fig_quarter.add_trace(
    go.Scatter(
        x=quarterly["quarter"],
        y=quarterly["default_rate"],
        name="Default rate",
        mode="lines+markers"
    ),
    secondary_y=True
)

fig_quarter.add_trace(
    go.Scatter(
        x=quarterly["quarter"],
        y=[10] * len(quarterly),
        name="Цель DR = 10%",
        mode="lines",
        line=dict(dash="dash")
    ),
    secondary_y=True
)

fig_quarter.update_layout(
    title="Динамика выдач и дефолтов по кварталам",
    hovermode="x unified",
    height=430
)

fig_quarter.update_xaxes(
    title_text="Квартал выдачи"
)

fig_quarter.update_yaxes(
    title_text="Количество кредитов",
    secondary_y=False
)

fig_quarter.update_yaxes(
    title_text="Default rate, %",
    secondary_y=True
)

st.plotly_chart(
    fig_quarter,
    width="stretch"
)

# -------------------------
# Heatmap: канал × тип занятости
# -------------------------
st.subheader("Default rate: канал × тип занятости")

heatmap_data = (
    filtered_df
    .pivot_table(
        index="employment_type",
        columns="channel",
        values="is_default",
        aggfunc="mean"
    )
    * 100
)

fig_heatmap = go.Figure(
    data=go.Heatmap(
        z=heatmap_data.values,
        x=heatmap_data.columns,
        y=heatmap_data.index,
        text=heatmap_data.values,
        texttemplate="%{text:.1f}%",
        colorscale="Reds",
        colorbar=dict(title="DR, %")
    )
)

fig_heatmap.update_layout(
    xaxis_title="Канал",
    yaxis_title="Тип занятости",
    height=430
)

st.plotly_chart(
    fig_heatmap,
    width="stretch"
)

# -------------------------
# Scatter: credit_score × DTI
# -------------------------
st.subheader("Credit score × DTI")

non_default = filtered_df[
    filtered_df["is_default"] == 0
]

default = filtered_df[
    filtered_df["is_default"] == 1
]

fig_scatter = go.Figure()

fig_scatter.add_trace(
    go.Scatter(
        x=non_default["credit_score"],
        y=non_default["dti_ratio"],
        mode="markers",
        name="Нет дефолта",
        marker=dict(
            size=6,
            opacity=0.45
        ),
        customdata=non_default[
            ["loan_id", "loan_product", "region", "channel"]
        ].to_numpy(),
        hovertemplate=(
            "Score: %{x}<br>"
            "DTI: %{y:.1f}%<br>"
            "Loan ID: %{customdata[0]}<br>"
            "Продукт: %{customdata[1]}<br>"
            "Регион: %{customdata[2]}<br>"
            "Канал: %{customdata[3]}"
            "<extra></extra>"
        )
    )
)

fig_scatter.add_trace(
    go.Scatter(
        x=default["credit_score"],
        y=default["dti_ratio"],
        mode="markers",
        name="Дефолт",
        marker=dict(
            size=7,
            opacity=0.65
        ),
        customdata=default[
            ["loan_id", "loan_product", "region", "channel"]
        ].to_numpy(),
        hovertemplate=(
            "Score: %{x}<br>"
            "DTI: %{y:.1f}%<br>"
            "Loan ID: %{customdata[0]}<br>"
            "Продукт: %{customdata[1]}<br>"
            "Регион: %{customdata[2]}<br>"
            "Канал: %{customdata[3]}"
            "<extra></extra>"
        )
    )
)

fig_scatter.update_layout(
    xaxis_title="Credit score",
    yaxis_title="DTI, %",
    height=500,
    legend_title="Статус кредита"
)

st.plotly_chart(
    fig_scatter,
    width="stretch"
)

# -------------------------
# План-факт по region × channel
# -------------------------
st.subheader("План-факт: регион × канал")

plan_fact_dashboard = (
    filtered_df
    .groupby(["region", "channel"])
    .agg(
        loans=("loan_id", "count"),
        actual_dr=("is_default", "mean"),
        actual_score=("credit_score", "mean"),
        actual_dti=("dti_ratio", "mean"),
        target_dr=("target_default_rate", "first"),
        target_score=("target_avg_credit_score", "first"),
        target_dti=("target_avg_dti", "first")
    )
    .reset_index()
)

# Перевод DR в проценты
plan_fact_dashboard["actual_dr"] *= 100
plan_fact_dashboard["target_dr"] *= 100

# Отклонения факт - план
plan_fact_dashboard["dr_gap"] = (
    plan_fact_dashboard["actual_dr"]
    - plan_fact_dashboard["target_dr"]
)

plan_fact_dashboard["score_gap"] = (
    plan_fact_dashboard["actual_score"]
    - plan_fact_dashboard["target_score"]
)

plan_fact_dashboard["dti_gap"] = (
    plan_fact_dashboard["actual_dti"]
    - plan_fact_dashboard["target_dti"]
)

# Переименуем для отображения
plan_fact_display = plan_fact_dashboard.rename(
    columns={
        "region": "Регион",
        "channel": "Канал",
        "loans": "Кредитов",
        "actual_dr": "DR факт, %",
        "target_dr": "DR план, %",
        "dr_gap": "Отклонение DR, п.п.",
        "actual_score": "Score факт",
        "target_score": "Score план",
        "score_gap": "Отклонение Score",
        "actual_dti": "DTI факт, %",
        "target_dti": "DTI план, %",
        "dti_gap": "Отклонение DTI, п.п."
    }
)

def highlight_positive_bad(value):
    if pd.isna(value):
        return ""
    return (
        "background-color: #ffd6d6"
        if value > 0
        else "background-color: #d9f2d9"
    )

def highlight_score(value):
    if pd.isna(value):
        return ""
    return (
        "background-color: #d9f2d9"
        if value >= 0
        else "background-color: #ffd6d6"
    )

numeric_plan_cols = [
    "DR план, %",
    "Score план",
    "DTI план, %",
    "Отклонение DR, п.п.",
    "Отклонение Score",
    "Отклонение DTI, п.п."
]

for col in numeric_plan_cols:
    plan_fact_display[col] = pd.to_numeric(
        plan_fact_display[col],
        errors="coerce"
    )

def fmt_2(value):
    if value is None or pd.isna(value):
        return "—"
    return f"{value:.2f}"

def fmt_1(value):
    if value is None or pd.isna(value):
        return "—"
    return f"{value:.1f}"

styled_plan_fact = (
    plan_fact_display.style
    .format({
        "DR факт, %": fmt_2,
        "DR план, %": fmt_2,
        "Отклонение DR, п.п.": fmt_2,
        "Score факт": fmt_1,
        "Score план": fmt_1,
        "Отклонение Score": fmt_1,
        "DTI факт, %": fmt_1,
        "DTI план, %": fmt_1,
        "Отклонение DTI, п.п.": fmt_1
    })
    .map(
        highlight_positive_bad,
        subset=["Отклонение DR, п.п.", "Отклонение DTI, п.п."]
    )
    .map(
        highlight_score,
        subset=["Отклонение Score"]
    )
)

st.dataframe(
    styled_plan_fact,
    width="stretch",
    hide_index=True
)

st.caption(
    "Красный — показатель хуже плана; зелёный — лучше плана. "
    "«—» означает, что для комбинации регион × канал "
    "плановый KPI отсутствует в branch_reference."
)
