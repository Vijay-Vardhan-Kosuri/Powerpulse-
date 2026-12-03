"""Rule-Based & Data-Driven Energy-Saving Recommendation Engine."""
import pandas as pd


ESTIMATE_DISCLAIMER = "Estimated potential savings based on historical usage patterns; savings are not guaranteed."


def generate_consumer_recommendations(
    consumer_records_df: pd.DataFrame,
    peer_avg_daily_kwh: float,
    category: str = "RESIDENTIAL",
    has_open_anomaly: bool = False,
) -> list[dict]:
    """
    Analyze a consumer's actual consumption history against peer medians, peak-hour ratios,
    recent trend increases, and seasonal shifts to emit actionable recommendations.
    """
    if consumer_records_df.empty:
        return [
            {
                "title": "Start Logging Daily Meter Consumption",
                "recommendation_text": "Upload or record regular meter readings to unlock personalized, data-driven energy efficiency guidance.",
                "reason": "Insufficient historical consumption records for automated analysis.",
                "category": "USAGE_COMPARISON",
                "priority": "LOW",
                "estimated_savings_kwh": 0.0,
                "estimated_savings_pct": 0.0,
                "estimated_savings_note": ESTIMATE_DISCLAIMER,
                "relevant_period": "Current Period",
            }
        ]

    df = consumer_records_df.copy()
    df["reading_date"] = pd.to_datetime(df["reading_date"])
    df = df.sort_values("reading_date")

    daily = df.groupby("reading_date", as_index=False).agg(
        kwh=("consumption_kwh", "sum"),
        peak_share=("is_peak_hour", "mean"),
        temp=("temperature_c", "mean"),
    )

    avg_daily = float(daily["kwh"].mean())
    monthly_est = avg_daily * 30.0
    latest_date = daily["reading_date"].max()
    recent_30 = daily[daily["reading_date"] > latest_date - pd.Timedelta(days=30)]
    prev_30 = daily[
        (daily["reading_date"] <= latest_date - pd.Timedelta(days=30))
        & (daily["reading_date"] > latest_date - pd.Timedelta(days=60))
    ]
    recent_avg = float(recent_30["kwh"].mean()) if not recent_30.empty else avg_daily
    prev_avg = float(prev_30["kwh"].mean()) if not prev_30.empty else avg_daily

    peak_share = float(daily["peak_share"].mean()) if "peak_share" in daily.columns else 0.0
    period_label = f"{latest_date.strftime('%b %Y')}"
    recs = []

    # 1. Recent usage surge check
    if prev_avg > 0 and recent_avg > prev_avg * 1.15:
        pct_up = ((recent_avg - prev_avg) / prev_avg) * 100.0
        est_save_kwh = round((recent_avg - prev_avg) * 30.0 * 0.6, 1)
        recs.append({
            "title": "Investigate Recent Consumption Increase",
            "recommendation_text": (
                f"Recent 30-day daily average ({recent_avg:.1f} kWh/day) rose by {pct_up:.1f}% over the prior period. "
                "Inspect high-load appliances (water heaters, refrigerators, pumps) for continuous running or thermostat drift."
            ),
            "reason": f"30-day consumption increased by {pct_up:.1f}% compared to prior 30-day baseline ({prev_avg:.1f} kWh/day).",
            "category": "APPLIANCE_CHECK",
            "priority": "HIGH",
            "estimated_savings_kwh": est_save_kwh,
            "estimated_savings_pct": round(min(22.0, pct_up * 0.5), 1),
            "estimated_savings_note": ESTIMATE_DISCLAIMER,
            "relevant_period": period_label,
        })

    # 2. Peer category comparison
    if peer_avg_daily_kwh > 0 and avg_daily > peer_avg_daily_kwh * 1.20:
        excess_pct = ((avg_daily - peer_avg_daily_kwh) / peer_avg_daily_kwh) * 100.0
        est_save_kwh = round((avg_daily - peer_avg_daily_kwh) * 30.0 * 0.45, 1)
        recs.append({
            "title": "Reduce Unnecessary Base Appliance Load",
            "recommendation_text": (
                f"Average daily usage ({avg_daily:.1f} kWh/day) exceeds the {category.lower()} peer benchmark "
                f"({peer_avg_daily_kwh:.1f} kWh/day). Switch off standby electronics, replace older lighting with LEDs, "
                "and audit continuous idle loads."
            ),
            "reason": f"Consumption is {excess_pct:.1f}% above the aggregated {category.lower()} area benchmark.",
            "category": "USAGE_COMPARISON",
            "priority": "HIGH" if excess_pct >= 40 else "MEDIUM",
            "estimated_savings_kwh": est_save_kwh,
            "estimated_savings_pct": round(min(18.0, excess_pct * 0.35), 1),
            "estimated_savings_note": ESTIMATE_DISCLAIMER,
            "relevant_period": period_label,
        })

    # 3. Peak-hour shifting
    if peak_share >= 0.40:
        est_save_kwh = round(monthly_est * 0.08, 1)
        recs.append({
            "title": "Shift Flexible Loads Away from Peak Demand Hours",
            "recommendation_text": (
                "Over 40% of recorded consumption occurs during peak utility hours (08:00-11:00 and 18:00-22:00). "
                "Shift washing machines, EV/battery charging, and water pumping to off-peak hours."
            ),
            "reason": f"Peak-period share measured at {peak_share * 100:.1f}% of recorded consumption.",
            "category": "PEAK_SHIFT",
            "priority": "MEDIUM",
            "estimated_savings_kwh": est_save_kwh,
            "estimated_savings_pct": 8.0,
            "estimated_savings_note": ESTIMATE_DISCLAIMER,
            "relevant_period": period_label,
        })

    # 4. Temperature / HVAC sensitivity
    if daily["temp"].notna().sum() >= 5:
        corr = daily["kwh"].corr(daily["temp"])
        if pd.notnull(corr) and corr >= 0.45:
            est_save_kwh = round(monthly_est * 0.11, 1)
            recs.append({
                "title": "Monitor Air-Conditioning & Cooling Efficiency",
                "recommendation_text": (
                    "Usage rises strongly with ambient temperature. Maintain AC setpoints at 24-26 C, "
                    "clean condenser/air filters monthly, and use ceiling fans to reduce compressor duty cycle."
                ),
                "reason": f"Positive temperature-consumption correlation (r = {corr:.2f}) detected in historical usage.",
                "category": "HVAC_OPTIMIZATION",
                "priority": "MEDIUM",
                "estimated_savings_kwh": est_save_kwh,
                "estimated_savings_pct": 11.0,
                "estimated_savings_note": ESTIMATE_DISCLAIMER,
                "relevant_period": period_label,
            })

    # 5. Open anomaly advisory
    if has_open_anomaly:
        recs.append({
            "title": "Verify Meter & High-Load Circuits for Flagged Anomaly",
            "recommendation_text": (
                "An abnormal consumption deviation was flagged on your connection. Review recent billing period usage "
                "and verify household wiring/sub-meters or request an inspection."
            ),
            "reason": "Active unverified anomaly detected in recent consumption history.",
            "category": "APPLIANCE_CHECK",
            "priority": "HIGH",
            "estimated_savings_kwh": round(monthly_est * 0.10, 1),
            "estimated_savings_pct": 10.0,
            "estimated_savings_note": ESTIMATE_DISCLAIMER,
            "relevant_period": period_label,
        })

    # Default efficiency confirmation if all metrics are healthy
    if not recs:
        recs.append({
            "title": "Maintain Current Efficient Consumption Schedule",
            "recommendation_text": (
                f"Your average daily consumption ({avg_daily:.1f} kWh/day) aligns well with peer benchmarks. "
                "Continue comparing monthly billing periods and monitoring seasonal cooling loads."
            ),
            "reason": "No abnormal increases or excessive peak load concentrations detected.",
            "category": "USAGE_COMPARISON",
            "priority": "LOW",
            "estimated_savings_kwh": round(monthly_est * 0.04, 1),
            "estimated_savings_pct": 4.0,
            "estimated_savings_note": ESTIMATE_DISCLAIMER,
            "relevant_period": period_label,
        })

    return recs

PRIORITY_RANK = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


def prioritize_recommendations(recs: list[dict]) -> list[dict]:
    """Sort recommendations by priority severity then descending estimated kWh savings."""
    return sorted(
        recs,
        key=lambda r: (PRIORITY_RANK.get(str(r.get("priority", "LOW")).upper(), 9), -float(r.get("estimated_savings_kwh", 0.0))),
    )
