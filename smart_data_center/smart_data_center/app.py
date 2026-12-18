"""Smart Data Center Operations - Flask application.

Run:  python app.py   then open http://127.0.0.1:5000
"""
from flask import Flask, jsonify, render_template, request

import analyzer
import database
import simulator

app = Flask(__name__)
database.init_db()


@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/api/tick", methods=["POST"])
def tick():
    """Simulate one sensor cycle for every rack, store it and evaluate alerts."""
    for rack in database.list_racks():
        reading = simulator.generate_reading(rack["id"])
        database.save_reading(rack["id"], reading)
        found = analyzer.evaluate_reading(reading)
        for severity, message in found:
            database.add_alert(rack["id"], severity, message)
        database.resolve_cleared(rack["id"], {m for _, m in found})
    return jsonify({"status": "ok"})


@app.route("/api/racks")
def racks():
    latest = database.latest_readings()
    for r in latest:
        if r["temperature"] is None:
            r["pue"], r["forecast_temp"], r["recommendation"] = None, None, "No data yet."
            continue
        temps = [h["temperature"] for h in database.history(r["rack_id"], 15)]
        r["pue"] = analyzer.calc_pue(r["it_power_kw"], r["cooling_power_kw"])
        r["forecast_temp"] = analyzer.predict_next_temperature(temps)
        r["recommendation"] = analyzer.recommend_action(r, r["forecast_temp"])
    return jsonify(latest)


@app.route("/api/summary")
def summary():
    data = analyzer.summarize(database.latest_readings())
    data["open_alerts"] = len(database.list_alerts(only_open=True))
    return jsonify(data)


@app.route("/api/history/<int:rack_id>")
def history(rack_id):
    limit = min(int(request.args.get("limit", 60)), 500)
    return jsonify(database.history(rack_id, limit))


@app.route("/api/alerts")
def alerts():
    only_open = request.args.get("all") != "1"
    return jsonify(database.list_alerts(only_open=only_open))


@app.route("/api/alerts/<int:alert_id>/resolve", methods=["POST"])
def resolve(alert_id):
    if database.resolve_alert(alert_id):
        return jsonify({"status": "resolved"})
    return jsonify({"error": "alert not found"}), 404


if __name__ == "__main__":
    app.run(debug=True)
