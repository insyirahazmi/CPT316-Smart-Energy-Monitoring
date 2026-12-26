Energy Consumption Analysis Module

Language: Python 3

Paradigm: Procedural Programming

Description

This module executes Member 1's compiled C++ energy generator using subprocess, parses its JSON output (power readings in watts for four household appliances), performs energy consumption analysis, and exposes the analyzed results through a lightweight HTTP GET API for Node-RED.

Requirements

Python 3.8 or later (no external libraries required)

Compiled C++ generator from Member 1 (cpp/energy_generator.exe on Windows or cpp/energy_generator on Linux/macOS)

Compile Member 1's C++ Generator (if not compiled yet)

g++ -std=c++11 cpp/energy_generator.cpp -o cpp/energy_generator.exe

Run

Start the API server:

python python/energy_analysis.py


Or run a single analysis cycle in the terminal without starting the server:

python python/energy_analysis.py --cli

HTTP GET Endpoints (for Node-RED)

GET http://127.0.0.1:8000/api/analysis — runs C++ generator via subprocess, analyzes the new reading, records history, and returns the full JSON result.

GET http://127.0.0.1:8000/api/latest — returns the latest analyzed reading.

GET http://127.0.0.1:8000/api/alerts — returns the latest status and recorded alerts.

GET http://127.0.0.1:8000/api/history — returns the last 20 readings.

GET http://127.0.0.1:8000/health — checks server health and C++ executable detection.

Analysis Output Summary

Total power load (W and kW) and average power per appliance (W)

Highest and lowest consuming appliances

Percentage share of each appliance

Estimated hourly/daily energy (kWh), cost (RM), and CO₂ emissions (kg) using configurable illustrative rates

Alert classification (NORMAL, WARNING, CRITICAL) for total load and individual appliances