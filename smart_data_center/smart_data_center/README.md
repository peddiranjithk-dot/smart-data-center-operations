# Smart Data Center Operations

A simple base project that monitors a simulated data center: it collects rack telemetry
(temperature, humidity, CPU load, power), raises alerts, tracks energy efficiency (PUE),
forecasts temperature, and recommends operational actions on a live web dashboard.

## Features

- **Sensor simulator** - 6 racks with drifting temperature, humidity, CPU load and power,
  plus occasional random cooling faults to demonstrate alerts.
- **Alert engine** - warning/critical rules for temperature, humidity, CPU load and PUE;
  duplicate alerts are suppressed and cleared conditions auto-resolve.
- **Energy analytics** - per-rack and facility-wide PUE (Power Usage Effectiveness).
- **Prediction** - linear-regression forecast of each rack's temperature 5 readings ahead.
- **Recommendations** - plain-language action per rack (raise cooling, consolidate idle rack, ...).
- **Dashboard** - live KPIs, rack cards, temperature chart with thresholds, alert table.
- **REST API** - JSON endpoints, SQLite storage (no external DB needed).

## Project structure

```
smart_data_center/
  app.py              Flask app + REST API
  database.py         SQLite storage layer
  simulator.py        Sensor data simulator
  analyzer.py         Alert rules, PUE, forecast, recommendations
  templates/
    dashboard.html    Live dashboard (plain HTML/JS, no CDN needed)
  tests/
    test_core.py      Unit tests
  requirements.txt
```

## Setup and run

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 - the dashboard triggers a new simulated sensor cycle every 3 seconds.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## API

| Method | Endpoint                        | Description                                  |
|--------|---------------------------------|----------------------------------------------|
| POST   | `/api/tick`                     | Simulate one sensor cycle for all racks      |
| GET    | `/api/racks`                    | Latest readings + PUE, forecast, advice      |
| GET    | `/api/summary`                  | Facility KPIs (power, PUE, temps, alerts)    |
| GET    | `/api/history/<rack_id>?limit=` | Reading history for a rack                   |
| GET    | `/api/alerts[?all=1]`           | Open alerts (or all)                         |
| POST   | `/api/alerts/<id>/resolve`      | Manually resolve an alert                    |

## Customising

- Change alert limits in `analyzer.py` (`THRESHOLDS`).
- Add or rename racks in `database.py` (`RACKS`) before the first run (delete `datacenter.db` to re-seed).
- Replace `simulator.py` with real sensor/IPMI/SNMP data by posting readings through
  `database.save_reading()`.

## Ideas for extension

Authentication, email/SMS notifications, real hardware integration, workload migration
suggestions, machine-learning anomaly detection, Docker deployment.
