#!/bin/bash

# ==========================================
# Configuration
# ==========================================
# pulls gh token from the ./ghp_secret
GITHUB_TOKEN=$(cat /home/user/Desktop/plotter/init_git/ghp_secret | tr -d '[:space:]')
GITHUB_EMAIL="sysc2010cu@outlook.com"

# Create a unique id for pi, so ssh key name is recognisable
PI_HOSTNAME=$(hostname)
PI_SERIAL=$(tr -d '\0' < /sys/firmware/devicetree/base/serial-number)
# Combine them so GitHub sees "raspberrypi-10000000xxxxxx"
KEY_TITLE="${PI_HOSTNAME}-${PI_SERIAL}"
KEY_PATH="$HOME/.ssh/id_ed25519"

# ==========================================
# Execution
# ==========================================
echo "Starting SSH key generation and upload for: $KEY_TITLE"

# 1. Generate the SSH Key (if it doesn't already exist)
if [ ! -f "$KEY_PATH" ]; then
    echo "Generating new Ed25519 SSH key..."
    # -N "" creates an empty passphrase so students aren't prompted
    # -q silences the output
    ssh-keygen -t ed25519 -C "$GITHUB_EMAIL" -f "$KEY_PATH" -N "" -q
else
    echo "SSH key already exists at $KEY_PATH. Using existing key."
fi

# 2. Extract the public key
PUB_KEY=$(cat "${KEY_PATH}.pub")

# 3. Upload to GitHub via REST API
echo "Uploading public key to GitHub under the name '$KEY_TITLE'..."

# We use curl to send the key directly to GitHub's API
HTTP_RESPONSE=$(curl -s -w "%{http_code}" -o /tmp/gh_api_response.json \
  -X POST \
  -H "Accept: application/vnd.github+json" \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/user/keys \
  -d "{\"title\":\"$KEY_TITLE\",\"key\":\"$PUB_KEY\"}")

# 4. Handle the response
if [ "$HTTP_RESPONSE" -eq 201 ]; then
    echo "✅ Success! Key '$KEY_TITLE' added to GitHub."
    
    # 5. Automatically accept the GitHub host key so the first clone doesn't prompt the user
    echo "Adding GitHub to known_hosts..."
    ssh-keyscan -t ed25519 github.com >> ~/.ssh/known_hosts 2>/dev/null
    
elif [ "$HTTP_RESPONSE" -eq 422 ]; then
    echo "⚠️  Key already exists in GitHub or validation failed."
else
    echo "❌ Failed to add key. HTTP Status: $HTTP_RESPONSE"
    cat /tmp/gh_api_response.json
fi

echo "Configuring Git identity..."
git config --global user.email "$GITHUB_EMAIL"
git config --global user.name "$KEY_TITLE"

# Clean up temp file
rm -f /tmp/gh_api_response.json