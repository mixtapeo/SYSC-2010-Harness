#!/bin/bash
# Making a VNC server will create a new desktop, so autostart script will run again creating mu>
# This script will only create 1.

#-- git stuff
# This checks the .created file inside the initialiser script. 
# It runs instantly and exits if already set up.
bash /home/user/initialiser.sh >> /home/user/launcher_log.txt 2>&1

#-- vnc and grapher on screen + checks
# Log that we are starting
echo "Starting VNC and Python..." > /home/user/launcher_log.txt

# -- vnc check
# Check if display already exists
if [ "$DISPLAY" != ":0" ] && [ "$DISPLAY" != ":0.0" ]; then
    echo "$(date): Running in virtual desktop ($DISPLAY). Skipping VNC and Dashboard startup." >> /home/user/launcher_log.txt
    exit 0
fi

# ==========================================
# 3. Main Display Setup
# ==========================================
echo "$(date): Main display (:0) detected. Starting VNC and Dashboard..." >> /home/user/launcher_log.txt

# Start the virtual VNC server for the students to connect to
vncserver-virtual -RandR=1920x1080 >> /home/user/launcher_log.txt 2>&1

# Wait a few seconds to ensure the desktop and VNC are stable
sleep 5

# Safety Lock: Prevent multiple dashboard instances just in case
if pgrep -f "live_ecg_dashboard.py" > /dev/null; then
    echo "$(date): Dashboard already running. Exiting." >> /home/user/launcher_log.txt
    exit 0
fi

# grapher script
env DISPLAY=:0 /home/user/Desktop/plotter/env/bin/python /home/user/Desktop/plotter/live_ecg_dashboard.py >> /home/user/launcher_log.txt 2>&1