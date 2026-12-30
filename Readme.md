# setup the image
if you dont have a master image already, flash piOS, load it onto a pi, configure as needed. 
Tip: Before cloning, make sure to run the delete_key script before making a clone, because we don't want each pi to have the github ssh key we created on the master pi (if we created one by running initaliser.sh). 
To clone:
1. Copied the whole master image (base pi image but configured with wifi, ssh and vnc on)
   `sudo dd if=/dev/mmcblk0 of=/media/mix/'Local Disk'/master.img bs=4M status=progress`
2. Use pshrink to shrink image
   `sudo ./pishrink.sh /media/mix/'Local Disk'/master.img`
3. Flash to new sd / or the old one
   `sudo dd if=/media/mix/Local\ Disk/master.img of=/dev/mmcblk0 bs=4M status=progress conv=fsync`

# Explaination of files in this repo (part of the master image at link)
1. [ecg_live_dashboard.py](ecg_live_dashboard.py): monitors the CSV at CSV_FILE_PATH and creates a matplotlib graph.
2. ~/.config/autostart/plotter.desktop (for X11, not wayland): the autostart exec launcher.sh which will create 1 vnc server and launch [ecg_live_dashboard.py](ecg_live_dashboard.py) with right environment.
3. Enable ssh and vnc with sudo raspi-config. For previous step to work also change to ui backend to x11 instead of wayland
4. Generator.py wil create random values to test the display
5. Need to update imgflasher.py to automate bulk creation of pis. Probably dont need since only need to map dchp to mac on carleton's wifi.
6. [run_dashboard_from_ssh.py](run_dashboard_from_ssh.sh) is for local debugging of the ecg script. Will launch a new ecg live and connect to main display. Useful for running the script from ssh where there is no screen attached.

On the pi:
- copy the plotter/ to Desktop/
- Desktop/plotter:
    - [ecg_live_dashboard.py](ecg_live_dashboard.py) [run_dashboard_from_ssh.py](run_dashboard_from_ssh.sh), [generator.py](generator.py), [launcher.sh](launcher.sh)
- Desktop/plotter/init_git:
   - Ghp token will be in plaintext in this folder, and should be flashed on image that all pis use. Script will run and give an ssh key for each pi upon first startup and then remove the ghp key. Thus, all pi's will be logged in as soon as image is booted. Each key will have the hwid of the pi appended to the name.
- imgflasher.py, pishrink.sh are for your own linux machine to make master images.

# Setting up the ssh keys for github shared account (sysc2010cu@outlook.com)
1. On the github account, go to Settings > Developer Settings > Personal access tokens > Tokens (classic).
2. Generate a new token and give it only the admin:public_key scope (or write:public_key).
3. Copy the token to ghp_secret within init_git and put that key in there.
4. Make a new image with this key in it. The script will delete the token once its used on first startup and make a new file .created to mark the deletion of key and creation of ssh key.

# logs
there are logs at /home/user/launcher_logs.txt

# misc
- enabled spi, vnc, ssh, i2c.
- Disabling policykit x11 error popup on vnc screen:
1. Ensure the local autostart folder exists
mkdir -p ~/.config/autostart

2. Copy the global polkit launcher to your local user folder
cp /etc/xdg/autostart/lxpolkit.desktop ~/.config/autostart/

3. Add a rule telling the VNC desktop to keep it hidden/disabled
echo "Hidden=true" >> ~/.config/autostart/lxpolkit.desktop

- keys will be at https://github.com/settings/keys

# for lab1:
pin 16 goes to button and so does any gnd pin.

# Lab 2
apt installed swig and sudo apt install -y liblgpio-dev python3-lgpio to install pip install adafruit-circuitpython-ads1x15

sudo nano /boot/firmware/config.txt 
add dtoverlay=i2c2 at the end. This will allow Physical Pin 7 (GPIO 4) and Physical Pin 29 (GPIO 5) to be mapped to I2C Bus 2

verify with i2cdetect -y 2, will see a 48 in the grid

also need pull up resistors. i used 5.1kohm ones

features wanted:
signal generator.
Two graphs (generated signal and incoming signal)