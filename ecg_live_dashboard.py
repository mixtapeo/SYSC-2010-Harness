import os
import time
import pandas as pd

# 1. CORE IMPORT FIRST
import matplotlib

# 2. CONFIG SETTING SECOND
matplotlib.use('TkAgg')  

# 3. SUBMODULE IMPORTS THIRD
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

# Clean up toolbars for the kiosk look
matplotlib.rcParams['toolbar'] = 'None'

# Clean path mapping directly within your project folder
CSV_FILE_PATH = "/home/user/Desktop/plotter/shared_lab_data/ecg_live.csv"

# Set up the Matplotlib plot window using dark mode styles
plt.style.use('dark_background')
fig, ax = plt.subplots()

# Force the outer container to be bright red to track alignment leakage
fig.patch.set_facecolor('red') 
# Keep the inside plot tracking section completely black
ax.set_facecolor('black')

def animate(i):
    if not os.path.exists(CSV_FILE_PATH):
        ax.clear()
        ax.axis('off')
        return

    try:
        ax.axis('on')
        df = pd.read_csv(CSV_FILE_PATH)
        if df.empty or len(df) < 2:
            return

        recent_data = df.tail(200)

        ax.clear()
        ax.plot(recent_data['timestamp'], recent_data['ecg_value'], color='#00ffcc', linewidth=2)

        ax.set_title("Real-Time Student ECG Signal Input", fontsize=14, color='white', pad=15)
        ax.set_ylabel("Voltage (mV)", fontsize=12)
        ax.set_xlabel("Time Stream", fontsize=12)
        ax.grid(True, linestyle='--', alpha=0.3, color='gray')

    except Exception:
        pass

ani = FuncAnimation(fig, animate, cache_frame_data=False, interval=50)
plt.tight_layout()

manager = plt.get_current_fig_manager()
manager.full_screen_toggle()

plt.show()