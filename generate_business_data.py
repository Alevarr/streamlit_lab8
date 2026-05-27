import pandas as pd
import numpy as np


def generate_business_data(start_date: str = "2023-01-01", end_date: str = "2024-12-31", seed: int = 42) -> pd.DataFrame:
    """Generate synthetic business data for dashboard storytelling."""
    np.random.seed(seed)

    dates = pd.date_range(start=start_date, end=end_date, freq="D")
    categories = ["Electronics", "Clothing", "Home", "Books", "Sports"]
    regions = ["North", "South", "East", "West"]
    segments = ["Premium", "Standard", "Budget"]

    base_revenue = {
        "Electronics": 5000,
        "Clothing": 3000,
        "Home": 4000,
        "Books": 1500,
        "Sports": 2500,
    }
    regional_factor = {"North": 1.2, "South": 0.9, "East": 1.0, "West": 1.1}
    segment_factor = {"Premium": 2.0, "Standard": 1.0, "Budget": 0.6}
    avg_price = {"Electronics": 200, "Clothing": 50, "Home": 80, "Books": 25, "Sports": 60}
    base_satisfaction = {"Premium": 4.5, "Standard": 3.8, "Budget": 3.2}
    category_satisfaction_delta = {
        "Electronics": -0.3,
        "Clothing": 0.1,
        "Home": 0.0,
        "Books": 0.2,
        "Sports": 0.1,
    }

    trend_factor = 0.0003
    seasonality_amplitude = 0.25

    rows = []
    for date in dates:
        month = date.month
        seasonality = 1 + seasonality_amplitude * np.sin(2 * np.pi * (month - 1) / 12)
        day_index = (date - dates[0]).days
        trend = 1 + trend_factor * day_index

        for category in categories:
            for region in regions:
                for segment in segments:
                    revenue_base = base_revenue[category] * seasonality * trend
                    noise = np.random.lognormal(mean=0, sigma=0.2)
                    revenue = revenue_base * regional_factor[region] * segment_factor[segment] * noise

                    cost = revenue * np.random.uniform(0.55, 0.65)
                    profit = revenue - cost

                    units_sold = int(revenue / avg_price[category] * np.random.uniform(0.8, 1.2))

                    satisfaction = (
                        base_satisfaction[segment]
                        + category_satisfaction_delta[category]
                        + np.random.normal(0, 0.3)
                    )
                    satisfaction = float(np.clip(satisfaction, 1, 5))

                    rows.append(
                        [
                            date,
                            category,
                            region,
                            segment,
                            revenue,
                            cost,
                            profit,
                            units_sold,
                            satisfaction,
                        ]
                    )

    return pd.DataFrame(
        rows,
        columns=[
            "date",
            "category",
            "region",
            "segment",
            "revenue",
            "cost",
            "profit",
            "units_sold",
            "customer_satisfaction",
        ],
    )


if __name__ == "__main__":
    generated_df = generate_business_data()
    generated_df.to_csv("business_data.csv", index=False)
    print("business_data.csv created successfully.")
