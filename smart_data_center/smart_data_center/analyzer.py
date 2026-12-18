"""Analytics: alert rules, PUE, temperature forecast and cooling recommendations."""

THRESHOLDS = {
    "temp_warning": 27.0,
    "temp_critical": 32.0,
    "humidity_low": 20.0,
    "humidity_high": 60.0,
    "cpu_warning": 85.0,
    "pue_warning": 1.8,
}

# Non-IT overhead (lighting, UPS losses, etc.) as a fraction of IT power
OVERHEAD_FACTOR = 0.08


def calc_pue(it_power_kw, cooling_power_kw):
    """Power Usage Effectiveness = total facility power / IT power (ideal ~1.0)."""
    if not it_power_kw or it_power_kw <= 0:
        return None
    total = it_power_kw + cooling_power_kw + it_power_kw * OVERHEAD_FACTOR
    return round(total / it_power_kw, 3)


def evaluate_reading(reading, t=THRESHOLDS):
    """Return a list of (severity, message) tuples for the given reading."""
    alerts = []
    temp = reading["temperature"]
    if temp >= t["temp_critical"]:
        alerts.append(("critical", f"Critical temperature {temp:.1f} C"))
    elif temp >= t["temp_warning"]:
        alerts.append(("warning", "High temperature detected"))

    hum = reading["humidity"]
    if hum < t["humidity_low"]:
        alerts.append(("warning", "Humidity too low (static risk)"))
    elif hum > t["humidity_high"]:
        alerts.append(("warning", "Humidity too high (condensation risk)"))

    if reading["cpu_load"] >= t["cpu_warning"]:
        alerts.append(("warning", "CPU load above 85%"))

    pue = calc_pue(reading["it_power_kw"], reading["cooling_power_kw"])
    if pue is not None and pue >= t["pue_warning"]:
        alerts.append(("warning", "Poor energy efficiency (high PUE)"))
    return alerts


def predict_next_temperature(temps, horizon=5):
    """Linear-regression forecast of temperature `horizon` readings ahead.

    Returns None when there are fewer than 3 samples.
    """
    n = len(temps)
    if n < 3:
        return None
    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(temps) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, temps)) / denom
    intercept = mean_y - slope * mean_x
    return round(intercept + slope * (n - 1 + horizon), 2)


def recommend_action(reading, forecast=None):
    """Plain-language operations recommendation for a rack."""
    temp = reading["temperature"]
    if temp >= THRESHOLDS["temp_critical"]:
        return "Inspect cooling unit immediately; consider migrating workloads."
    if temp >= THRESHOLDS["temp_warning"]:
        return "Increase cooling output or rebalance load to cooler racks."
    if forecast is not None and forecast >= THRESHOLDS["temp_warning"]:
        return "Temperature trending up; pre-emptively raise cooling."
    pue = calc_pue(reading["it_power_kw"], reading["cooling_power_kw"])
    if pue is not None and pue >= THRESHOLDS["pue_warning"]:
        return "Cooling is over-working; check airflow and set-points."
    if reading["cpu_load"] < 15:
        return "Rack is nearly idle; candidate for consolidation / power saving."
    return "Operating normally."


def summarize(latest):
    """Aggregate facility-level KPIs from the latest per-rack readings."""
    rows = [r for r in latest if r.get("temperature") is not None]
    if not rows:
        return {"total_it_kw": 0, "total_cooling_kw": 0, "pue": None,
                "avg_temp": None, "max_temp": None, "racks_reporting": 0}
    it = sum(r["it_power_kw"] for r in rows)
    cool = sum(r["cooling_power_kw"] for r in rows)
    temps = [r["temperature"] for r in rows]
    return {
        "total_it_kw": round(it, 2),
        "total_cooling_kw": round(cool, 2),
        "pue": calc_pue(it, cool),
        "avg_temp": round(sum(temps) / len(temps), 2),
        "max_temp": round(max(temps), 2),
        "racks_reporting": len(rows),
    }
