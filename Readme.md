# setup the image
if you dont have a master image already, flash piOS, load it onto a pi, configure as needed. Then:
1. Copied the whole master image (base pi image but configured with wifi, ssh and vnc on)
   `sudo dd if=/dev/mmcblk0 of=/media/mix/'Local Disk'/master.img bs=4M status=progress`
2. Use pshrink to shrink image
   `sudo ./pishrink.sh /media/mix/'Local Disk'/master.img`
3. Flash to new sd / or the old one
   `sudo dd if=/media/mix/Local\ Disk/master.img of=/dev/mmcblk0 bs=4M status=progress conv=fsync`

# Explaination of files in this repo (part of the master image at link)
1. ecg_live_dashboard.py: monitors the CSV at CSV_FILE_PATH and creates a matplotlib graph.
2. ~/.config/autostart/plotter.desktop (for X11, not wayland): the autostart will launch the vnc server and also launch the ecg_live_dashboard.py with right environment.
3. Enable ssh and vnc with sudo raspi-config. For previous step to work also change to ui backend to x11 instead of wayland

# Notes
1. pi gets really hot (90degC) when plotter and VNC connected. Maybe get a cooler each?