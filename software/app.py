"""
Smart Waste Management System – Dehradun
Flask backend providing RESTful endpoints for bins, schedules, complaints, and analytics
for the Dehradun Municipal Corporation (DMC) waste management network.
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
from datetime import datetime, timedelta
import random, uuid, copy

app = Flask(__name__)
CORS(app)

# ─── Seed Data ──────────────────────────────────────────────────────────────────

ZONES = ["Rajpur Zone", "Clock Tower Zone", "Dalanwala Zone", "Nehru Colony Zone", "Raipur Zone"]
BIN_TYPES = ["General", "Recyclable", "Organic", "Hazardous"]
LOCATIONS = [
    "Rajpur Road", "Paltan Bazaar", "Clock Tower", "ISBT Dehradun",
    "Saharanpur Road", "Ballupur Chowk", "Doon Hospital Road", "Robber's Cave",
    "Selaqui Industrial Area", "Dalanwala", "Race Course", "Astley Hall",
    "Pacific Mall", "Survey Chowk", "FRI Campus", "Clement Town",
]

def _make_bins(n=16):
    bins = []
    # Seed with a realistic spread: some bins are already filling up
    initial_levels = [35, 62, 15, 78, 42, 8, 88, 55, 20, 71, 45, 93, 30, 67, 12, 50]
    for i in range(n):
        level = initial_levels[i % len(initial_levels)]
        status = "Critical" if level >= 85 else ("Warning" if level >= 60 else "Normal")
        bins.append({
            "id": str(uuid.uuid4())[:8],
            "location": LOCATIONS[i % len(LOCATIONS)],
            "zone": ZONES[i % len(ZONES)],
            "type": BIN_TYPES[i % len(BIN_TYPES)],
            "level": level,
            "status": status,
            "lastCollected": (datetime.now() - timedelta(hours=random.randint(1, 72))).isoformat(),
            "lat": round(30.3165 + random.uniform(-0.04, 0.04), 6),
            "lng": round(78.0322 + random.uniform(-0.04, 0.04), 6),
            "capacity": random.choice([120, 240, 360, 660]),
        })
    return bins

BINS = _make_bins()
_last_sim = datetime.now()

def _simulate_fill():
    """Gradually increase bin fill levels over time (1-4% per ~10s interval)."""
    global _last_sim
    now = datetime.now()
    elapsed = (now - _last_sim).total_seconds()
    if elapsed < 10:          # only bump every 10 seconds
        return
    _last_sim = now
    for b in BINS:
        if b["status"] == "Normal" or b["status"] == "Warning":
            b["level"] = min(100, b["level"] + random.randint(1, 4))
        elif b["status"] == "Critical":
            b["level"] = min(100, b["level"] + random.randint(0, 1))
        # update status based on new level
        b["status"] = "Critical" if b["level"] >= 85 else ("Warning" if b["level"] >= 60 else "Normal")

SCHEDULES = [
    {"id": "s1", "zone": "Rajpur Zone",       "day": "Monday",    "time": "06:00 AM", "truck": "DMC-101", "driver": "Rajesh K.",  "status": "Completed",   "bins": 8},
    {"id": "s2", "zone": "Clock Tower Zone",  "day": "Monday",    "time": "07:30 AM", "truck": "DMC-102", "driver": "Sunita D.",  "status": "Completed",   "bins": 6},
    {"id": "s3", "zone": "Dalanwala Zone",    "day": "Tuesday",   "time": "06:00 AM", "truck": "DMC-103", "driver": "Naveen R.",  "status": "In Progress", "bins": 10},
    {"id": "s4", "zone": "Nehru Colony Zone", "day": "Tuesday",   "time": "08:00 AM", "truck": "DMC-104", "driver": "Meena S.",   "status": "Scheduled",   "bins": 7},
    {"id": "s5", "zone": "Raipur Zone",       "day": "Wednesday", "time": "05:30 AM", "truck": "DMC-105", "driver": "Prakash J.", "status": "Scheduled",   "bins": 12},
    {"id": "s6", "zone": "Rajpur Zone",       "day": "Thursday",  "time": "06:00 AM", "truck": "DMC-101", "driver": "Rajesh K.",  "status": "Scheduled",   "bins": 8},
    {"id": "s7", "zone": "Clock Tower Zone",  "day": "Thursday",  "time": "07:30 AM", "truck": "DMC-102", "driver": "Sunita D.",  "status": "Scheduled",   "bins": 6},
    {"id": "s8", "zone": "Dalanwala Zone",    "day": "Friday",    "time": "06:00 AM", "truck": "DMC-103", "driver": "Naveen R.",  "status": "Scheduled",   "bins": 10},
]

COMPLAINTS = [
    {"id": "c1", "title": "Overflowing bin at Paltan Bazaar",       "location": "Paltan Bazaar",    "zone": "Clock Tower Zone",  "status": "Open",        "priority": "High",   "date": "2026-04-25", "description": "The bin near the main entrance of Paltan Bazaar has been overflowing for two days. Causing bad smell and attracting stray animals in the busy market area."},
    {"id": "c2", "title": "Missed collection on Rajpur Road",      "location": "Rajpur Road",      "zone": "Rajpur Zone",       "status": "In Progress", "priority": "Medium", "date": "2026-04-24", "description": "Scheduled collection was missed last Tuesday near Rajpur Road. Bins are now 90% full during peak tourist season."},
    {"id": "c3", "title": "Broken bin lid at FRI Campus",          "location": "FRI Campus",       "zone": "Dalanwala Zone",    "status": "Open",        "priority": "Low",    "date": "2026-04-23", "description": "The lid of the recyclable bin near the FRI library is broken. Rainwater is getting in and contaminating recyclables."},
    {"id": "c4", "title": "Medical waste in general bin",          "location": "Doon Hospital Road","zone": "Nehru Colony Zone", "status": "Resolved",    "priority": "High",   "date": "2026-04-20", "description": "Found medical waste disposed in a general waste bin near Doon Hospital. Syringes and bandages found. Immediate action was taken by DMC."},
    {"id": "c5", "title": "Illegal dumping near Rispana River",    "location": "Robber's Cave",    "zone": "Raipur Zone",       "status": "Open",        "priority": "High",   "date": "2026-04-26", "description": "Construction debris being dumped near the Rispana river bed every night. Causing environmental hazard and water pollution."},
]

# ─── Dashboard ──────────────────────────────────────────────────────────────────

@app.route("/api/dashboard")
def dashboard():
    _simulate_fill()
    total = len(BINS)
    critical = sum(1 for b in BINS if b["status"] == "Critical")
    warning  = sum(1 for b in BINS if b["status"] == "Warning")
    avg_level = round(sum(b["level"] for b in BINS) / total) if total else 0
    collections_today = sum(1 for s in SCHEDULES if s["status"] == "Completed")
    pending_complaints = sum(1 for c in COMPLAINTS if c["status"] in ("Open", "In Progress"))

    weekly_data = []
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for d in days:
        collected = random.randint(8, 22)
        weekly_data.append({"day": d, "collected": collected, "recycled": round(collected * random.uniform(0.25, 0.45))})

    recent_alerts = sorted([b for b in BINS if b["status"] in ("Critical", "Warning")], key=lambda x: -x["level"])[:6]

    return jsonify({
        "stats": {
            "total": total,
            "critical": critical,
            "warning": warning,
            "avgLevel": avg_level,
            "collectionsToday": collections_today,
            "pendingComplaints": pending_complaints,
        },
        "weeklyData": weekly_data,
        "recentAlerts": recent_alerts,
    })

# ─── Bins ───────────────────────────────────────────────────────────────────────

@app.route("/api/bins")
def get_bins():
    _simulate_fill()
    zone = request.args.get("zone")
    status = request.args.get("status")
    bin_type = request.args.get("type")
    result = BINS
    if zone:
        result = [b for b in result if b["zone"] == zone]
    if status:
        result = [b for b in result if b["status"] == status]
    if bin_type:
        result = [b for b in result if b["type"] == bin_type]
    return jsonify(result)

@app.route("/api/bins/<bin_id>")
def get_bin(bin_id):
    b = next((b for b in BINS if b["id"] == bin_id), None)
    if not b:
        return jsonify({"error": "Bin not found"}), 404
    return jsonify(b)

@app.route("/api/bins/<bin_id>/collect", methods=["POST"])
def collect_bin(bin_id):
    b = next((b for b in BINS if b["id"] == bin_id), None)
    if not b:
        return jsonify({"error": "Bin not found"}), 404
    b["level"] = random.randint(0, 10)
    b["status"] = "Normal"
    b["lastCollected"] = datetime.now().isoformat()
    return jsonify(b)

# ─── Schedules ──────────────────────────────────────────────────────────────────

@app.route("/api/schedules")
def get_schedules():
    return jsonify(SCHEDULES)

@app.route("/api/schedules", methods=["POST"])
def add_schedule():
    data = request.json
    new = {
        "id": f"s{len(SCHEDULES)+1}",
        "zone": data.get("zone", ""),
        "day": data.get("day", ""),
        "time": data.get("time", ""),
        "truck": data.get("truck", ""),
        "driver": data.get("driver", ""),
        "status": "Scheduled",
        "bins": data.get("bins", 0),
    }
    SCHEDULES.append(new)
    return jsonify(new), 201

# ─── Complaints ─────────────────────────────────────────────────────────────────

@app.route("/api/complaints")
def get_complaints():
    return jsonify(COMPLAINTS)

@app.route("/api/complaints", methods=["POST"])
def add_complaint():
    data = request.json
    new = {
        "id": f"c{len(COMPLAINTS)+1}",
        "title": data.get("title", ""),
        "location": data.get("location", ""),
        "zone": data.get("zone", ""),
        "status": "Open",
        "priority": data.get("priority", "Medium"),
        "date": datetime.now().strftime("%Y-%m-%d"),
        "description": data.get("description", ""),
    }
    COMPLAINTS.append(new)
    return jsonify(new), 201

@app.route("/api/complaints/<complaint_id>/resolve", methods=["POST"])
def resolve_complaint(complaint_id):
    c = next((c for c in COMPLAINTS if c["id"] == complaint_id), None)
    if not c:
        return jsonify({"error": "Complaint not found"}), 404
    c["status"] = "Resolved"
    return jsonify(c)

# ─── Analytics ──────────────────────────────────────────────────────────────────

@app.route("/api/analytics")
def analytics():
    # Monthly collection trend
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    monthly = [{"month": m, "collected": random.randint(120, 300), "recycled": random.randint(40, 120)} for m in months]

    # Zone-wise distribution
    zone_dist = [{"zone": z, "bins": sum(1 for b in BINS if b["zone"] == z),
                  "avgLevel": round(sum(b["level"] for b in BINS if b["zone"] == z) / max(1, sum(1 for b in BINS if b["zone"] == z)))}
                 for z in ZONES]

    # Waste type breakdown
    type_dist = [{"type": t, "count": sum(1 for b in BINS if b["type"] == t),
                  "percentage": round(sum(1 for b in BINS if b["type"] == t) / len(BINS) * 100)}
                 for t in BIN_TYPES]

    # Hourly fill pattern
    hourly = [{"hour": f"{h}:00", "level": random.randint(20, 95)} for h in range(0, 24)]

    # Efficiency metrics
    efficiency = {
        "collectionRate": round(random.uniform(85, 98), 1),
        "recyclingRate": round(random.uniform(30, 55), 1),
        "avgResponseTime": round(random.uniform(1.5, 4.5), 1),
        "customerSatisfaction": round(random.uniform(3.5, 4.8), 1),
        "costPerCollection": round(random.uniform(120, 250), 0),
        "fuelEfficiency": round(random.uniform(6, 12), 1),
    }

    return jsonify({
        "monthly": monthly,
        "zoneDistribution": zone_dist,
        "typeDistribution": type_dist,
        "hourlyPattern": hourly,
        "efficiency": efficiency,
    })

# ─── Zones (utility) ───────────────────────────────────────────────────────────

@app.route("/api/zones")
def get_zones():
    return jsonify(ZONES)

# ────────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app.run(debug=True, port=5000)
