import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

STEPS = [
    "1. Обзор unit economics",
    "2. Дорого vs много",
    "3. Динамика юнит-метрик",
    "4. Региональные различия",
    "5. What-if перераспределения",
    "6. Рекомендации",
]


@st.cache_data
def load_data(path: str = "business_data.csv") -> pd.DataFrame:
    """Load and cache dataset once per unique path."""
    df = pd.read_csv(path, parse_dates=["date"])
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    return df


def apply_filters(df: pd.DataFrame, categories: list[str], regions: list[str]) -> pd.DataFrame:
    """Apply common sidebar filters to all story steps."""
    return df[df["category"].isin(categories) & df["region"].isin(regions)].copy()


def category_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate category-level unit economics metrics."""
    metrics = df.groupby("category", as_index=False).agg(
        revenue=("revenue", "sum"),
        profit=("profit", "sum"),
        units_sold=("units_sold", "sum"),
        customer_satisfaction=("customer_satisfaction", "mean"),
    )
    metrics["revenue_per_unit"] = metrics["revenue"] / metrics["units_sold"]
    metrics["profit_per_unit"] = metrics["profit"] / metrics["units_sold"]
    metrics["margin_pct"] = metrics["profit"] / metrics["revenue"] * 100
    return metrics


def monthly_category_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate category-level monthly metrics used in dynamics charts."""
    monthly = df.groupby(["month", "category"], as_index=False).agg(
        revenue=("revenue", "sum"),
        profit=("profit", "sum"),
        units_sold=("units_sold", "sum"),
    )
    monthly["revenue_per_unit"] = monthly["revenue"] / monthly["units_sold"]
    monthly["profit_per_unit"] = monthly["profit"] / monthly["units_sold"]
    return monthly


def render_overview(df: pd.DataFrame) -> None:
    st.subheader("Шаг 1. Общая картина unit economics по категориям")

    metrics = category_metrics(df)
    total_units = metrics["units_sold"].sum()
    avg_revenue_per_unit = df["revenue"].sum() / total_units
    avg_profit_per_unit = df["profit"].sum() / total_units

    col1, col2, col3 = st.columns(3)
    col1.metric("Всего продано единиц", f"{total_units:,.0f}")
    col2.metric("Средняя выручка на единицу", f"${avg_revenue_per_unit:,.2f}")
    col3.metric("Средняя прибыль на единицу", f"${avg_profit_per_unit:,.2f}")

    top_row = metrics.loc[metrics["revenue_per_unit"].idxmax()]
    low_row = metrics.loc[metrics["revenue_per_unit"].idxmin()]

    left_col, right_col = st.columns(2)
    with left_col:
        fig_value = px.bar(
            metrics.sort_values("revenue_per_unit", ascending=False),
            x="category",
            y="revenue_per_unit",
            color="category",
            title="Выручка на единицу по категориям",
            hover_data={
                "category": True,
                "revenue_per_unit": ":,.2f",
                "profit_per_unit": ":,.2f",
                "units_sold": ":,.0f",
            },
        )
        fig_value.update_layout(showlegend=False, xaxis_title="Категория", yaxis_title="$/ед.")
        fig_value.add_annotation(
            x=top_row["category"],
            y=top_row["revenue_per_unit"],
            text="Максимальная ценность единицы",
            showarrow=True,
            arrowhead=2,
            ax=45,
            ay=-45,
        )
        fig_value.add_annotation(
            x=low_row["category"],
            y=low_row["revenue_per_unit"],
            text="Минимальная ценность единицы",
            showarrow=True,
            arrowhead=2,
            ax=-45,
            ay=-45,
        )
        st.plotly_chart(fig_value, width="stretch")

    with right_col:
        fig_profit_unit = px.bar(
            metrics.sort_values("profit_per_unit", ascending=False),
            x="category",
            y="profit_per_unit",
            color="category",
            title="Прибыль на единицу по категориям",
            hover_data={"profit_per_unit": ":,.2f", "margin_pct": ":.2f"},
        )
        fig_profit_unit.update_layout(showlegend=False, xaxis_title="Категория", yaxis_title="$/ед.")
        st.plotly_chart(fig_profit_unit, width="stretch")

    st.info("Инсайт: категории различаются по ценности единицы намного сильнее, чем по маржинальности.")


def render_value_vs_volume(df: pd.DataFrame) -> None:
    st.subheader("Шаг 2. Дорого vs много: где продаем объем, а где зарабатываем ценность")

    metrics = category_metrics(df)
    metrics["units_share_pct"] = metrics["units_sold"] / metrics["units_sold"].sum() * 100
    metrics["revenue_share_pct"] = metrics["revenue"] / metrics["revenue"].sum() * 100
    metrics["value_gap_pp"] = metrics["revenue_share_pct"] - metrics["units_share_pct"]

    left_col, right_col = st.columns(2)

    with left_col:
        fig_scatter = px.scatter(
            metrics,
            x="units_sold",
            y="profit_per_unit",
            size="revenue",
            color="category",
            title="Позиционирование категорий: объем vs прибыль на единицу",
            hover_data={
                "category": True,
                "units_sold": ":,.0f",
                "revenue": ":,.0f",
                "profit_per_unit": ":,.2f",
            },
        )
        fig_scatter.update_layout(xaxis_title="Продано единиц", yaxis_title="Прибыль на единицу, $")
        st.plotly_chart(fig_scatter, width="stretch")

    with right_col:
        compare = metrics.melt(
            id_vars=["category"],
            value_vars=["units_share_pct", "revenue_share_pct"],
            var_name="metric",
            value_name="share_pct",
        )
        fig_compare = px.bar(
            compare,
            x="category",
            y="share_pct",
            color="metric",
            barmode="group",
            title="Сравнение долей: по штукам vs по выручке",
            labels={"share_pct": "Доля, %", "metric": "Тип доли"},
            hover_data={"share_pct": ":.2f"},
        )
        fig_compare.update_layout(xaxis_title="Категория", yaxis_title="Доля, %")
        st.plotly_chart(fig_compare, width="stretch")

    biggest_gap = metrics.loc[metrics["value_gap_pp"].idxmax()]
    st.warning(
        "Сильнейший перекос ценности: "
        f"{biggest_gap['category']} (+{biggest_gap['value_gap_pp']:.2f} п.п. доли выручки к доле объема)."
    )


def render_dynamics(df: pd.DataFrame) -> None:
    st.subheader("Шаг 3. Как меняются юнит-метрики во времени")

    monthly = monthly_category_metrics(df)

    left_col, right_col = st.columns(2)

    with left_col:
        fig_rev_unit = px.line(
            monthly,
            x="month",
            y="revenue_per_unit",
            color="category",
            markers=True,
            title="Динамика выручки на единицу",
            hover_data={"month": "|%Y-%m", "revenue_per_unit": ":,.2f", "units_sold": ":,.0f"},
        )
        fig_rev_unit.update_layout(xaxis_title="Месяц", yaxis_title="$/ед.")
        st.plotly_chart(fig_rev_unit, width="stretch")

    with right_col:
        fig_units = px.area(
            monthly,
            x="month",
            y="units_sold",
            color="category",
            title="Динамика объемов продаж по категориям",
            hover_data={"month": "|%Y-%m", "units_sold": ":,.0f"},
        )
        fig_units.update_layout(xaxis_title="Месяц", yaxis_title="Единиц")
        st.plotly_chart(fig_units, width="stretch")

    st.info("Инсайт: на дистанции важно смотреть сразу две оси - сколько продаем и сколько зарабатываем с единицы.")


def render_regional(df: pd.DataFrame) -> None:
    st.subheader("Шаг 4. Региональные различия unit economics")

    reg_cat = df.groupby(["region", "category"], as_index=False).agg(
        revenue=("revenue", "sum"),
        profit=("profit", "sum"),
        units_sold=("units_sold", "sum"),
    )
    reg_cat["revenue_per_unit"] = reg_cat["revenue"] / reg_cat["units_sold"]
    reg_cat["profit_per_unit"] = reg_cat["profit"] / reg_cat["units_sold"]

    left_col, right_col = st.columns(2)

    with left_col:
        pivot = reg_cat.pivot(index="region", columns="category", values="revenue_per_unit")
        fig_heatmap = px.imshow(
            pivot,
            aspect="auto",
            color_continuous_scale="YlGnBu",
            labels={"x": "Категория", "y": "Регион", "color": "$/ед."},
            title="Heatmap: выручка на единицу (регион × категория)",
        )
        st.plotly_chart(fig_heatmap, width="stretch")

    with right_col:
        region_totals = df.groupby("region", as_index=False).agg(
            revenue=("revenue", "sum"),
            profit=("profit", "sum"),
            units_sold=("units_sold", "sum"),
        )
        region_totals["profit_per_unit"] = region_totals["profit"] / region_totals["units_sold"]
        fig_region = px.bar(
            region_totals.sort_values("profit_per_unit", ascending=False),
            x="region",
            y="profit_per_unit",
            color="region",
            title="Прибыль на единицу по регионам",
            hover_data={"profit_per_unit": ":,.2f", "units_sold": ":,.0f"},
        )
        fig_region.update_layout(showlegend=False, xaxis_title="Регион", yaxis_title="$/ед.")
        st.plotly_chart(fig_region, width="stretch")

    best = reg_cat.loc[reg_cat["revenue_per_unit"].idxmax()]
    worst = reg_cat.loc[reg_cat["revenue_per_unit"].idxmin()]
    st.warning(
        f"Контраст: лучший регион-категория {best['region']} / {best['category']} "
        f"(${best['revenue_per_unit']:.2f}/ед.) против "
        f"{worst['region']} / {worst['category']} (${worst['revenue_per_unit']:.2f}/ед.)."
    )


def render_what_if(df: pd.DataFrame) -> None:
    st.subheader("Шаг 5. What-if: перераспределение объема в более ценную категорию")

    metrics = category_metrics(df).sort_values("profit_per_unit").reset_index(drop=True)
    if len(metrics) < 2:
        st.info("Для сценария нужны минимум две категории в фильтре.")
        return

    low = metrics.iloc[0]
    high = metrics.iloc[-1]

    st.caption(
        "Сценарий: перераспределяем часть объема из категории с минимальной прибылью на единицу "
        f"(`{low['category']}`) в категорию с максимальной (`{high['category']}`)."
    )

    shift_pct = st.slider("Доля перераспределяемого объема, %", min_value=0, max_value=30, value=10, step=1)
    moved_units = low["units_sold"] * shift_pct / 100

    scenario = metrics.copy()
    # Keep scenario units in float to support fractional reallocation without dtype errors.
    scenario["units_sold_scenario"] = scenario["units_sold"].astype(float)
    scenario.loc[scenario["category"] == low["category"], "units_sold_scenario"] -= float(moved_units)
    scenario.loc[scenario["category"] == high["category"], "units_sold_scenario"] += float(moved_units)

    # Предполагаем, что unit economics категории сохраняются при умеренном перераспределении объема.
    scenario["profit_base"] = scenario["units_sold"] * scenario["profit_per_unit"]
    scenario["profit_scenario"] = scenario["units_sold_scenario"] * scenario["profit_per_unit"]
    scenario["delta_profit"] = scenario["profit_scenario"] - scenario["profit_base"]

    fig_compare = px.bar(
        scenario,
        x="category",
        y=["profit_base", "profit_scenario"],
        barmode="group",
        title="Сравнение прибыли до и после перераспределения объема",
        labels={"value": "Прибыль, $", "variable": "Сценарий", "category": "Категория"},
        hover_data={"value": ":,.0f"},
    )
    st.plotly_chart(fig_compare, width="stretch")

    total_delta = scenario["delta_profit"].sum()
    base_total_profit = scenario["profit_base"].sum()
    st.success(f"Эффект сценария: ${total_delta:,.0f} ({(total_delta / base_total_profit) * 100:+.2f}%).")

    st.dataframe(
        scenario[
            [
                "category",
                "units_sold",
                "units_sold_scenario",
                "profit_per_unit",
                "profit_base",
                "profit_scenario",
                "delta_profit",
            ]
        ].sort_values("delta_profit", ascending=False),
        hide_index=True,
        width="stretch",
    )


def render_recommendations(df: pd.DataFrame) -> None:
    st.subheader("Шаг 6. Приоритеты по категориям: где растить объем, где растить эффективность")

    metrics = category_metrics(df)
    median_ppu = metrics["profit_per_unit"].median()
    median_units = metrics["units_sold"].median()

    def classify(row: pd.Series) -> str:
        high_ppu = row["profit_per_unit"] >= median_ppu
        high_units = row["units_sold"] >= median_units
        if high_ppu and high_units:
            return "Core Driver"
        if high_ppu and not high_units:
            return "Scale Potential"
        if not high_ppu and high_units:
            return "Efficiency Risk"
        return "Long Tail"

    metrics["strategy_zone"] = metrics.apply(classify, axis=1)

    fig_matrix = px.scatter(
        metrics,
        x="profit_per_unit",
        y="units_sold",
        size="profit",
        color="strategy_zone",
        hover_data={
            "category": True,
            "profit_per_unit": ":,.2f",
            "units_sold": ":,.0f",
            "profit": ":,.0f",
        },
        title="Матрица приоритетов: прибыль на единицу vs объем",
    )
    fig_matrix.update_layout(xaxis_title="Прибыль на единицу, $", yaxis_title="Объем, ед.")
    st.plotly_chart(fig_matrix, width="stretch")

    st.markdown(
        """
        **Рекомендации по unit economics:**\n
        1. Ускорять категории из зоны `Scale Potential` - у них высокий доход с единицы, но недоиспользованный объем.\n
        2. Для `Efficiency Risk` фокус на снижении себестоимости и пересборке ассортимента.\n
        3. `Core Driver` держать как стабильное ядро портфеля и контролировать сервисные KPI.\n
        """
    )

    st.dataframe(
        metrics.sort_values(["strategy_zone", "profit_per_unit"], ascending=[True, False]),
        hide_index=True,
        width="stretch",
    )


def main() -> None:
    st.title("Интерактивная Data Story: unit economics категорий")

    try:
        df = load_data()
    except FileNotFoundError:
        st.error("Файл business_data.csv не найден. Сначала запустите generate_business_data.py")
        st.stop()

    if "step" not in st.session_state:
        st.session_state.step = 0

    with st.sidebar:
        st.header("Навигация")

        step_choice = st.radio("Шаги истории", STEPS, index=st.session_state.step)
        st.session_state.step = STEPS.index(step_choice)

        left, right = st.columns(2)
        if left.button("⬅ Назад", use_container_width=True, disabled=st.session_state.step == 0):
            st.session_state.step -= 1
            st.rerun()
        if right.button("Вперед ➡", use_container_width=True, disabled=st.session_state.step == len(STEPS) - 1):
            st.session_state.step += 1
            st.rerun()

        st.divider()
        st.subheader("Фильтры")
        all_categories = sorted(df["category"].unique())
        all_regions = sorted(df["region"].unique())
        selected_categories = st.multiselect("Категории", all_categories, default=all_categories)
        selected_regions = st.multiselect("Регионы", all_regions, default=all_regions)

    if not selected_categories or not selected_regions:
        st.warning("Выберите хотя бы одну категорию и один регион.")
        st.stop()

    filtered_df = apply_filters(df, selected_categories, selected_regions)
    if filtered_df.empty:
        st.warning("По выбранным фильтрам нет данных.")
        st.stop()

    current_step = st.session_state.step
    if current_step == 0:
        render_overview(filtered_df)
    elif current_step == 1:
        render_value_vs_volume(filtered_df)
    elif current_step == 2:
        render_dynamics(filtered_df)
    elif current_step == 3:
        render_regional(filtered_df)
    elif current_step == 4:
        render_what_if(filtered_df)
    else:
        render_recommendations(filtered_df)
