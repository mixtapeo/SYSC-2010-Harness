#!/bin/bash
# Make sure this runs as root on the Pi or target card mount point

TARGET_DIR=$1
if [ -z "$TARGET_DIR" ]; then
    echo "Usage: sudo ./setup.sh /path/to/mounted/rootfs"
    exit 1
fi

echo "[*] Configuring headless settings on $TARGET_DIR..."

# 1. Force HDMI Hotplug and Headless Resolution (for older X11/classic desktop if used)
echo "hdmi_force_hotplug=1" >> "$TARGET_DIR/boot/firmware/config.txt"
echo "hdmi_group=2" >> "$TARGET_DIR/boot/firmware/config.txt"
echo "hdmi_mode=82" >> "$TARGET_DIR/boot/firmware/config.txt" # Forces 1080p 60Hz

# 2. For modern Wayland (Bookworm OS and newer), set the virtual desktop resolution
# We inject this into the environment variables or the lab configuration
mkdir -p "$TARGET_DIR/etc/wayvnc"
cat << EOF > "$TARGET_DIR/etc/wayvnc/config"
address=0.0.0.0
enable_auth=true
EOF

echo "[*] System configurations injected successfully."
