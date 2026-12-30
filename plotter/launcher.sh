#!/bin/bash
LOG_FILE="/home/user/launcher_log.txt"

# Avoid re-running inside the virtual VNC desktop (:1) autostart
if [ -n "$DISPLAY" ] && [ "$DISPLAY" != ":0" ] && [ "$DISPLAY" != ":0.0" ]; then
    exit 0
fi

echo "$(date): --- Starting Launcher (DISPLAY=${DISPLAY:-unset}) ---" >> "$LOG_FILE"

# ==========================================
# 1. Run Git Initialization
# ==========================================
if [ -f "/home/user/Desktop/plotter/init_git/initialiser.sh" ]; then
    bash /home/user/Desktop/plotter/init_git/initialiser.sh >> "$LOG_FILE" 2>&1
else
    echo "$(date): WARNING - git_init/initialiser.sh not found. Skipping." >> "$LOG_FILE"
fi

# ==========================================
# 2. The VNC Loop Killer
# ==========================================
if ss -tln | grep -q ":5901 "; then
    echo "$(date): VNC (:1 / 5901) is already running. Skipping startup." >> "$LOG_FILE"
else
    echo "$(date): Starting VNC Server..." >> "$LOG_FILE"
    vncserver-virtual -RandR=1920x1080 >> "$LOG_FILE" 2>&1
fi

# ==========================================
# 3. Wait for Physical Display (:0)
# ==========================================
for i in $(seq 1 30); do
    if [ -S /tmp/.X11-unix/X0 ]; then
        break
    fi
    sleep 1
done

# ==========================================
# 4. Dashboard Lock & Launch
# ==========================================
if pgrep -f "[l]ive_ecg_dashboard.py" > /dev/null; then
    echo "$(date): Dashboard already running. Exiting." >> "$LOG_FILE"
    exit 0
fi

echo "$(date): Launching Python dashboard..." >> "$LOG_FILE"

export XDG_RUNTIME_DIR=/run/user/1000
export WAYLAND_DISPLAY=wayland-0
export DISPLAY=:0

exec /home/user/Desktop/plotter/env/bin/python /home/user/Desktop/plotter/live_ecg_dashboard.py >> "$LOG_FILE" 2>&1