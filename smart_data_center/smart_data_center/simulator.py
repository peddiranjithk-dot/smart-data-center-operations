"""Sensor simulator: produces realistic rack telemetry using a bounded random walk."""
import random

_state = {}


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def generate_reading(rack_id):
    """Return the next simulated reading for a rack.

    Each rack keeps its own state so values drift smoothly instead of jumping.
    Occasionally a cooling fault is injected so alerts can be demonstrated.
    """
    s = _state.setdefault(
        rack_id,
        {
            "cpu": random.uniform(30, 60),
            "temp": random.uniform(22, 26),
            "hum": random.uniform(40, 50),
            "fault": 0,
        },
    )

    # CPU load random walk
    s["cpu"] = _clamp(s["cpu"] + random.uniform(-8, 8), 5, 100)

    # Rare cooling fault lasting a few ticks
    if s["fault"] > 0:
        s["fault"] -= 1
    elif random.random() < 0.03:
        s["fault"] = random.randint(4, 8)

    # IT power scales with CPU (idle 2 kW, full load 8 kW)
    it_power = 2.0 + (s["cpu"] / 100.0) * 6.0 + random.uniform(-0.1, 0.1)

    # Cooling tries to hold ~24 C; it works harder under load, and fails during a fault
    cooling_effort = 0.35 + (s["cpu"] / 100.0) * 0.45
    cooling_power = it_power * (0.1 if s["fault"] else cooling_effort)

    # Temperature: target rises with load, drifts toward it; faults add heat
    target = 22 + (s["cpu"] / 100.0) * 6 + (9 if s["fault"] else 0)
    s["temp"] += (target - s["temp"]) * 0.35 + random.uniform(-0.3, 0.3)
    s["temp"] = _clamp(s["temp"], 15, 50)

    s["hum"] = _clamp(s["hum"] + random.uniform(-1.2, 1.2), 15, 80)

    return {
        "temperature": round(s["temp"], 2),
        "humidity": round(s["hum"], 2),
        "cpu_load": round(s["cpu"], 2),
        "it_power_kw": round(it_power, 3),
        "cooling_power_kw": round(cooling_power, 3),
    }
