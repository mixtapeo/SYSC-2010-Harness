#!/bin/bash
LOG_FILE="/home/user/launcher_log.txt"
echo "$(date): --- Starting Launcher ---" >> "$LOG_FILE"

# ==========================================
# 1. Run Git Initialization
# ==========================================
# Added a safety check to ensure the file exists before trying to run it
if [ -f "/home/user/Desktop/plotter/init_git/initialiser.sh" ]; then
    bash /home/user/Desktop/plotter/init_git/initialiser.sh >> "$LOG_FILE" 2>&1
else
    echo "$(date): WARNING - git_init/initialiser.sh not found. Skipping." >> "$LOG_FILE"
fi

# ==========================================
# 2. The VNC Loop Killer
# ==========================================
# Instead of guessing the display, we just check if VNC is already running.
if pgrep -f "vncserver-virtual" > /dev/null; then
    echo "$(date): VNC is already running. Skipping startup to prevent loop." >> "$LOG_FILE"
else
    echo "$(date): Starting VNC Server..." >> "$LOG_FILE"
    vncserver-virtual -RandR=1920x1080 >> "$LOG_FILE" 2>&1
fi

# Wait to ensure background services spin up
sleep 5

# ==========================================
# 3. Dashboard Lock & Launch
# ==========================================
if pgrep -f "live_ecg_dashboard.py" > /dev/null; then
    echo "$(date): Dashboard already running. Exiting." >> "$LOG_FILE"
    exit 0
fi

echo "$(date): Launching Python dashboard..." >> "$LOG_FILE"

# Map the Wayland environments explicitly so the script knows where to draw the graph
export XDG_RUNTIME_DIR=/run/user/1000
export WAYLAND_DISPLAY=wayland-0
export DISPLAY=:0

/home/user/Desktop/plotter/env/bin/python /home/user/Desktop/plotter/live_ecg_dashboard.py >> "$LOG_FILE" 2>&1