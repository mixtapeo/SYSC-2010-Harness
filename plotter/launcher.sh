#!/bin/bash
# Making a VNC server will create a new desktop, so autostart script will run again creating mu>
# This script will only create 1.

# Wait 5 seconds to ensure the Pi desktop is fully loaded
sleep 5

# Safety Lock
if pgrep -f "live_ecg_dashboard.py" > /dev/null; then
    echo "Dashboard already running." >> /home/user/launcher_log.txt
    exit 0
fi

# Log that we are starting
echo "Starting VNC and Python..." > /home/user/launcher_log.txt

# Start VNC
vncserver-virtual -RandR=1920x1080 >> /home/user/launcher_log.txt 2>&1

sleep 2

# Launch Python and log any errors
env DISPLAY=:0 /home/user/Desktop/plotter/env/bin/python /home/user/Desktop/plotter/live_ecg_dashboard.py >> /home/user/launcher_log.txt 2>&1