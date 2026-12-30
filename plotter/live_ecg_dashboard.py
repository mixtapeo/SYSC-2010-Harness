import os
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
CSV_FILE_PATH = "/home/user/Desktop/shared_lab_data/ecg_live.csv"

# Colors for the two overlaid signals
SIGNAL_1_COLOR = '#00ffcc'  # Cyan-green
SIGNAL_2_COLOR = '#ffaa00'  # Amber-orange
WINDOW_POINTS = 200

# Set up the Matplotlib plot window using dark mode styles (single shared axes)
plt.style.use('dark_background')
fig, ax = plt.subplots()

# Force the outer container to be bright red to track alignment leakage
fig.patch.set_facecolor('red')
# Keep the inside plot tracking section completely black
ax.set_facecolor('black')


def extract_series(df):
    """Extract up to two (x, y, x_label, y_label) series from the CSV DataFrame.

    Supported CSV layouts:
      - 4+ columns: (col0, col1) -> Signal 1, (col2, col3) -> Signal 2
      - 3 columns:  (col0, col1) -> Signal 1, (col0, col2) -> Signal 2  (shared timestamp)
      - 2 columns:  (col0, col1) -> Signal 1 only (backwards compatible)
    """
    cols = list(df.columns)
    num_cols = len(cols)
    if num_cols < 2:
        return None, None

    s1_df = df.iloc[:, [0, 1]].apply(pd.to_numeric, errors='coerce').dropna()
    series1 = (s1_df.iloc[:, 0], s1_df.iloc[:, 1], str(cols[0]), str(cols[1]))

    series2 = None
    if num_cols >= 4:
        s2_df = df.iloc[:, [2, 3]].apply(pd.to_numeric, errors='coerce').dropna()
        series2 = (s2_df.iloc[:, 0], s2_df.iloc[:, 1], str(cols[2]), str(cols[3]))
    elif num_cols == 3:
        s2_df = df.iloc[:, [0, 2]].apply(pd.to_numeric, errors='coerce').dropna()
        series2 = (s2_df.iloc[:, 0], s2_df.iloc[:, 1], str(cols[0]), str(cols[2]))

    return series1, series2


def animate(i):
    if not os.path.exists(CSV_FILE_PATH):
        ax.clear()
        ax.set_facecolor('black')
        ax.axis('off')
        return

    try:
        ax.axis('on')
        df = pd.read_csv(CSV_FILE_PATH, on_bad_lines='skip')
        if df.empty or len(df) < 2:
            return

        recent_data = df.tail(WINDOW_POINTS)
        series1, series2 = extract_series(recent_data)

        ax.clear()
        ax.set_facecolor('black')

        plotted = False
        if series1 is not None and len(series1[0]) >= 2:
            ax.plot(
                series1[0],
                series1[1],
                color=SIGNAL_1_COLOR,
                linewidth=2,
                label=series1[3] or "Signal 1",
            )
            plotted = True

        if series2 is not None and len(series2[0]) >= 2:
            ax.plot(
                series2[0],
                series2[1],
                color=SIGNAL_2_COLOR,
                linewidth=2,
                label=series2[3] or "Signal 2",
            )
            plotted = True

        ax.set_ylabel("Voltage (V / mV)", fontsize=12)
        ax.set_xlabel("Time Stream", fontsize=12)
        ax.grid(True, linestyle='--', alpha=0.3, color='gray')
        if plotted:
            ax.legend(loc='upper right', frameon=True, facecolor='black', edgecolor='gray')

    except Exception:
        pass


if __name__ == "__main__":
    ani = FuncAnimation(fig, animate, cache_frame_data=False, interval=200)
    plt.tight_layout()

    manager = plt.get_current_fig_manager()
    manager.full_screen_toggle()

    plt.show()
