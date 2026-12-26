"""
CPT316 Assignment 2 - Smart Energy Monitoring System
Member 2 Module: Energy Consumption Analysis
Language: Python 3
Paradigm: Procedural Programming (pure functions, no OOP business classes)

Pipeline:
    [Member 1: C++]   cpp/energy_generator.exe -> outputs one JSON reading in watts
    [Member 2: Python] runs C++ via subprocess, analyzes readings, serves HTTP GET API
    [Member 3 & 4: Node-RED (JS)] fetches JSON results via HTTP GET

Recommended repo location:
    CPT316-Smart-Energy-Monitoring/
      cpp/
        energy_generator.cpp
        energy_generator.exe
      python/
        energy_analysis.py
        README.md

Run:
    python python/energy_analysis.py
    (or test once without starting the server: python python/energy_analysis.py --cli)

Node-RED HTTP GET endpoints:
    http://127.0.0.1:8000/api/analysis   (triggers C++ subprocess & returns new analysis)
    http://127.0.0.1:8000/api/latest     (returns most recent analyzed reading)
    http://127.0.0.1:8000/api/alerts     (returns active alerts & alert history)
    http://127.0.0.1:8000/api/history    (returns recent analyzed readings)
    http://127.0.0.1:8000/health         (checks API server & C++ executable status)
"""

import json
import subprocess
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# --- Configuration ---
BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
CPP_DIR = REPO_ROOT / "cpp"

HOST = "127.0.0.1"
PORT = 8000
MAX_HISTORY_ITEMS = 20

# Appliance keys produced by Member 1's energy_generator.cpp
APPLIANCE_KEYS = [
    "refrigerator",
    "television",
    "washing_machine",
    "air_conditioner",
]

# Thresholds and illustrative estimation factors
WARNING_TOTAL_POWER_W = 1500
CRITICAL_TOTAL_POWER_W = 2200
APPLIANCE_HIGH_LIMITS_W = {
    "air_conditioner": 1300,
    "washing_machine": 700,
    "refrigerator": 180,
    "television": 130,
}

TARIFF_RATE_RM_PER_KWH = 0.50   # Illustrative flat rate (RM/kWh)
CO2_FACTOR_KG_PER_KWH = 0.69    # Illustrative grid emission factor (kg CO2/kWh)

# In-memory history for Member 3 & Member 4
reading_history = []
alert_history = []


# =========================================================
# 1. C++ Subprocess Integration Functions
# =========================================================

def find_cpp_executable():
    """Locate the compiled C++ energy_generator binary across OS platforms."""
    candidates = [
        CPP_DIR / "energy_generator.exe",   # Windows
        CPP_DIR / "energy_generator",       # Linux / WSL / macOS
        BASE_DIR / "energy_generator.exe",  # Fallback if placed in same folder
        BASE_DIR / "energy_generator",
    ]
    for path in candidates:
        if path.exists() and path.is_file():
            return path
    return None


def fetch_reading_from_cpp():
    """Execute Member 1's C++ program via subprocess and parse its JSON output."""
    exe_path = find_cpp_executable()
    if exe_path is None:
        raise FileNotFoundError(
            "Compiled C++ executable not found. Compile it first with:\n"
            "  g++ -std=c++11 cpp/energy_generator.cpp -o cpp/energy_generator.exe"
        )

    result = subprocess.run(
        [str(exe_path)],
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )

    raw_output = result.stdout.strip()
    if not raw_output:
        raise ValueError("C++ program returned empty output.")

    data = json.loads(raw_output)
    for key in APPLIANCE_KEYS:
        if key not in data:
            raise ValueError(f"Missing expected appliance key from C++ output: '{key}'")

    return data


# =========================================================
# 2. Procedural Energy Analysis Functions
# =========================================================

def extract_appliance_watts(raw_data):
    """Extract appliance power values (watts) as a clean dictionary."""
    return {key: int(raw_data[key]) for key in APPLIANCE_KEYS}


def calculate_power_summary(appliances):
    """Calculate total, kW equivalent, average, highest, and lowest load."""
    total_w = sum(appliances.values())
    total_kw = total_w / 1000.0
    avg_w = total_w / len(appliances)

    highest_name = max(appliances, key=appliances.get)
    lowest_name = min(appliances, key=appliances.get)

    return {
        "total_power_w": total_w,
        "total_power_kw": round(total_kw, 3),
        "average_appliance_power_w": round(avg_w, 2),
        "highest_appliance": {
            "name": highest_name,
            "power_w": appliances[highest_name],
        },
        "lowest_appliance": {
            "name": lowest_name,
            "power_w": appliances[lowest_name],
        },
    }


def calculate_appliance_breakdown(appliances, total_w):
    """Calculate percentage share of total power for each appliance."""
    breakdown = {}
    for name, watts in appliances.items():
        share = (watts / total_w * 100.0) if total_w > 0 else 0.0
        breakdown[name] = {
            "power_w": watts,
            "share_percent": round(share, 2),
        }
    return breakdown


def calculate_estimates(total_kw):
    """Estimate hourly/daily energy usage, cost (RM), and CO2 emission."""
    hourly_kwh = total_kw
    daily_kwh = hourly_kwh * 24.0
    hourly_cost_rm = hourly_kwh * TARIFF_RATE_RM_PER_KWH
    daily_cost_rm = daily_kwh * TARIFF_RATE_RM_PER_KWH
    hourly_co2_kg = hourly_kwh * CO2_FACTOR_KG_PER_KWH

    return {
        "estimated_hourly_kwh": round(hourly_kwh, 3),
        "estimated_daily_kwh": round(daily_kwh, 2),
        "estimated_hourly_cost_rm": round(hourly_cost_rm, 3),
        "estimated_daily_cost_rm": round(daily_cost_rm, 2),
        "estimated_hourly_co2_kg": round(hourly_co2_kg, 3),
        "assumptions": {
            "tariff_rm_per_kwh": TARIFF_RATE_RM_PER_KWH,
            "co2_kg_per_kwh": CO2_FACTOR_KG_PER_KWH,
            "note": "Illustrative projection assuming current load stays constant.",
        },
    }


def evaluate_alerts(timestamp, total_w, appliances):
    """Determine overall system status and list any threshold alerts."""
    alerts = []

    if total_w >= CRITICAL_TOTAL_POWER_W:
        overall_status = "CRITICAL"
        alerts.append({
            "timestamp": timestamp,
            "level": "CRITICAL",
            "source": "total_load",
            "power_w": total_w,
            "message": f"Critical total power load: {total_w} W (limit: {CRITICAL_TOTAL_POWER_W} W).",
        })
    elif total_w >= WARNING_TOTAL_POWER_W:
        overall_status = "WARNING"
        alerts.append({
            "timestamp": timestamp,
            "level": "WARNING",
            "source": "total_load",
            "power_w": total_w,
            "message": f"High total power load: {total_w} W (warning at: {WARNING_TOTAL_POWER_W} W).",
        })
    else:
        overall_status = "NORMAL"

    for name, watts in appliances.items():
        limit = APPLIANCE_HIGH_LIMITS_W.get(name)
        if limit is not None and watts >= limit:
            alerts.append({
                "timestamp": timestamp,
                "level": "WARNING",
                "source": name,
                "power_w": watts,
                "message": f"{name.replace('_', ' ').title()} usage is high: {watts} W (limit: {limit} W).",
            })

    return overall_status, alerts


def analyze_reading(raw_data):
    """Main procedural pipeline transforming raw C++ JSON into analysis JSON."""
    timestamp = raw_data.get("timestamp", datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"))
    appliances = extract_appliance_watts(raw_data)
    power_summary = calculate_power_summary(appliances)
    breakdown = calculate_appliance_breakdown(appliances, power_summary["total_power_w"])
    estimates = calculate_estimates(power_summary["total_power_kw"])
    overall_status, alerts = evaluate_alerts(timestamp, power_summary["total_power_w"], appliances)

    return {
        "timestamp": timestamp,
        "analyzed_at": datetime.now().isoformat(timespec="seconds"),
        "unit": "W",
        "overall_status": overall_status,
        "raw_readings_w": appliances,
        "summary": power_summary,
        "breakdown": breakdown,
        "estimates": estimates,
        "alerts": alerts,
    }


def record_history(analysis):
    """Store recent readings and alerts in memory (capped to MAX_HISTORY_ITEMS)."""
    reading_history.append({
        "timestamp": analysis["timestamp"],
        "total_power_w": analysis["summary"]["total_power_w"],
        "total_power_kw": analysis["summary"]["total_power_kw"],
        "overall_status": analysis["overall_status"],
        "raw_readings_w": analysis["raw_readings_w"],
    })
    if len(reading_history) > MAX_HISTORY_ITEMS:
        del reading_history[:-MAX_HISTORY_ITEMS]

    for alert in analysis["alerts"]:
        alert_history.append(alert)
    if len(alert_history) > MAX_HISTORY_ITEMS * 2:
        del alert_history[:-(MAX_HISTORY_ITEMS * 2)]


def generate_and_analyze_once():
    """Run C++ subprocess once, analyze the reading, and record it in history."""
    raw_data = fetch_reading_from_cpp()
    analysis = analyze_reading(raw_data)
    record_history(analysis)
    return analysis


# =========================================================
# 3. Lightweight HTTP GET API Server (for Node-RED)
# =========================================================

def send_json_response(handler, status_code, payload):
    """Send a JSON HTTP response with CORS headers enabled."""
    body = json.dumps(payload, indent=2).encode("utf-8")
    handler.send_response(status_code)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(body)


def handle_get_request(handler):
    """Route incoming HTTP GET requests from Node-RED."""
    path = handler.path.split("?")[0]

    if path == "/health":
        exe_path = find_cpp_executable()
        send_json_response(handler, 200, {
            "status": "ok",
            "service": "energy-analysis-api",
            "cpp_executable_found": exe_path is not None,
            "cpp_executable": str(exe_path) if exe_path else None,
        })
        return

    try:
        if path == "/api/analysis":
            analysis = generate_and_analyze_once()
            send_json_response(handler, 200, analysis)
        elif path == "/api/latest":
            if not reading_history:
                analysis = generate_and_analyze_once()
                send_json_response(handler, 200, analysis)
            else:
                send_json_response(handler, 200, reading_history[-1])
        elif path == "/api/alerts":
            if not reading_history:
                generate_and_analyze_once()
            send_json_response(handler, 200, {
                "latest_status": reading_history[-1]["overall_status"],
                "alert_count": len(alert_history),
                "alerts": alert_history,
            })
        elif path == "/api/history":
            send_json_response(handler, 200, {
                "count": len(reading_history),
                "history": reading_history,
            })
        else:
            send_json_response(handler, 404, {
                "error": "Endpoint not found",
                "available_endpoints": [
                    "/health",
                    "/api/analysis",
                    "/api/latest",
                    "/api/alerts",
                    "/api/history",
                ],
            })
    except subprocess.CalledProcessError as error:
        send_json_response(handler, 500, {
            "error": "C++ generator failed to execute.",
            "details": error.stderr.strip() or str(error),
        })
    except Exception as error:
        send_json_response(handler, 500, {"error": str(error)})


class EnergyAPIHandler(BaseHTTPRequestHandler):
    """Minimal HTTP handler that delegates all logic to procedural functions."""

    def do_GET(self):
        handle_get_request(self)

    def log_message(self, format_str, *args):
        print(f"[API] {self.address_string()} - {format_str % args}")


def run_cli_only():
    """Execute one analysis cycle and print the JSON output to the terminal."""
    analysis = generate_and_analyze_once()
    print("=== Energy Consumption Analysis Complete ===")
    print(json.dumps(analysis, indent=2))


def run_server():
    """Start the HTTP GET API server for Node-RED."""
    exe_path = find_cpp_executable()
    print("=== Smart Energy Monitoring - Python Analysis API ===")
    print(f"C++ executable : {exe_path if exe_path else 'NOT FOUND (compile cpp/energy_generator.cpp first)'}")
    print(f"API server     : http://{HOST}:{PORT}")
    print("Endpoints:")
    print(f"  - http://{HOST}:{PORT}/api/analysis   (new C++ reading + analysis)")
    print(f"  - http://{HOST}:{PORT}/api/latest     (latest reading summary)")
    print(f"  - http://{HOST}:{PORT}/api/alerts     (alerts history)")
    print(f"  - http://{HOST}:{PORT}/api/history    (recent readings)")
    print(f"  - http://{HOST}:{PORT}/health         (status check)")
    print("Press Ctrl+C to stop.\n")

    server = HTTPServer((HOST, PORT), EnergyAPIHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping API server...")
        server.server_close()


if __name__ == "__main__":
    if "--cli" in sys.argv:
        run_cli_only()
    else:
        run_server()