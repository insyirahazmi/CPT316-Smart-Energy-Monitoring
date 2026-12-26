# Data Collection and Generation Module

Language: C++
Paradigm: Procedural Programming

## Description

This module generates simulated power readings for four
household appliances and outputs the readings in JSON format.

## Requirements

- G++ compiler (C++11 or later)

## Compile

```powershell
g++ -std=c++11 cpp/energy_generator.cpp -o cpp/energy_generator.exe
```

## Run

```powershell
.\cpp\energy_generator.exe
```

## Integration

The Python module executes the compiled C++ program using
subprocess and retrieves the JSON output for energy analysis.
Each execution generates one new set of readings in watts.