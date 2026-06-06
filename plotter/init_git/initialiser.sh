#!/bin/bash

# ==========================================
# Absolute Paths Configuration
# ==========================================
MARKER_FILE="/home/user/Desktop/plotter/init_git/created"
SETUP_SCRIPT="/home/user/Desktop/plotter/init_git/setup_git.sh"
SECRET_FILE="/home/user/Desktop/plotter/init_git/ghp_secret"

# ==========================================
# Execution Logic
# ==========================================

# 1. Check if the marker file already exists
if [ -f "$MARKER_FILE" ]; then
    echo "Setup already completed previously. Exiting."
    exit 0
fi

echo "First boot detected. Running initial setup..."

# 2. Verify the setup script actually exists before trying to run it
if [ ! -f "$SETUP_SCRIPT" ]; then
    echo "Error: $SETUP_SCRIPT not found!"
    exit 1
fi

# 3. Make sure the setup script is executable, then run it
chmod +x "$SETUP_SCRIPT"
bash "$SETUP_SCRIPT"

# 4. Clean up the secret token file
if [ -f "$SECRET_FILE" ]; then
    rm "$SECRET_FILE"
    echo "✅ Secret file successfully deleted."
else
    echo "⚠️ Secret file not found. It may have already been deleted."
fi

# 5. Create the marker file so this script never runs the setup again
touch "$MARKER_FILE"
echo "✅ Initialization complete. Marker file created."