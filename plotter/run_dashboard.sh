#!/bin/bash
# 1. Map runtime socket locations for the active local user session
export XDG_RUNTIME_DIR=/run/user/1000
export WAYLAND_DISPLAY=wayland-0

# 2. Map the legacy display token so the Tkinter engine can find XWayland
export DISPLAY=:0

# 3. Fire up the Python dashboard script
/home/user/Desktop/plotter/env/bin/python /home/user/Desktop/plotter/live_ecg_dashboard.py