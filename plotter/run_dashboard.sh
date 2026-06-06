#!/bin/bash
# 1. Map runtime socket locations for the active local user session
export XDG_RUNTIME_DIR=/run/user/1000
export WAYLAND_DISPLAY=wayland-0
ENV_PYTHON="/home/user/Desktop/plotter/env/bin/python"
DASHBOARD_SCRIPT="/home/user/Desktop/plotter/live_ecg_dashboard.py"

# Check if the virtual environment Python executable actually exists
if [ ! -f "$ENV_PYTHON" ]; then
    echo "$(date): ERROR - Virtual environment Python not found at $ENV_PYTHON. Did you forget to run python -m venv?" >> "$LOG_FILE"
    exit 1
fi

# 2. Map the legacy display token so the Tkinter engine can find XWayland
export DISPLAY=:0

# 3. Fire up the Python dashboard script
/home/user/Desktop/plotter/env/bin/python /home/user/Desktop/plotter/live_ecg_dashboard.py