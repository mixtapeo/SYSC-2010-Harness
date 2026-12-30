import os
import time
import math
import pandas as pd

CSV_FILE_PATH = "/home/user/Desktop/shared_lab_data/ecg_live.csv"
COLUMNS = ['timestamp', 'value1', 'value2']

# Ensure the shared data directory exists
os.makedirs(os.path.dirname(CSV_FILE_PATH), exist_ok=True)

print("Starting simulated 2-channel data stream (ECG + Sine)...")
print(f"Writing to: {CSV_FILE_PATH}")
print("Press Ctrl+C to stop the stream.\n")

# Initialize (or reset if header changed from legacy 2-column format)
needs_init = not os.path.exists(CSV_FILE_PATH)
if not needs_init:
    try:
        existing_cols = list(pd.read_csv(CSV_FILE_PATH, nrows=0).columns)
        if existing_cols != COLUMNS:
            needs_init = True
    except Exception:
        needs_init = True

if needs_init:
    df_init = pd.DataFrame(columns=COLUMNS)
    df_init.to_csv(CSV_FILE_PATH, index=False)

frame = 0
while True:
    current_time = time.time()

    # Graph 1: Simulated heartbeat waveform (P-wave, QRS spike, T-wave)
    t = frame * 0.05
    heartbeat_phase = t % 0.8  # Roughly 75 beats per minute

    ecg_signal = 0.0

    # P-Wave (Small initial bump)
    if 0.1 <= heartbeat_phase < 0.2:
        ecg_signal += 0.15 * math.sin(math.pi * (heartbeat_phase - 0.1) / 0.1)

    # QRS Complex (The massive sharp cardiac spike)
    elif 0.25 <= heartbeat_phase < 0.28:  # Sharp drop (Q)
        ecg_signal -= 0.2 * math.sin(math.pi * (heartbeat_phase - 0.25) / 0.03)
    elif 0.28 <= heartbeat_phase < 0.32:  # Huge R spike
        ecg_signal += 1.5 * math.sin(math.pi * (heartbeat_phase - 0.28) / 0.04)
    elif 0.32 <= heartbeat_phase < 0.35:  # Sharp S drop
        ecg_signal -= 0.35 * math.sin(math.pi * (heartbeat_phase - 0.32) / 0.03)

    # T-Wave (Medium recovery bump)
    elif 0.45 <= heartbeat_phase < 0.6:
        ecg_signal += 0.25 * math.sin(math.pi * (heartbeat_phase - 0.45) / 0.15)

    # Add a tiny bit of random high-frequency channel noise
    channel_noise = (frame % 3 - 1) * 0.01
    ecg_signal += channel_noise

    # Graph 2: Simulated 0.5 Hz sine wave (0V..3.3V style signal)
    sine_signal = 1.65 + 1.5 * math.sin(2.0 * math.pi * 0.5 * t)

    # Structure data entry row
    new_data = pd.DataFrame([[current_time, ecg_signal, sine_signal]], columns=COLUMNS)

    # Append cleanly to the CSV without locking up the file system
    new_data.to_csv(CSV_FILE_PATH, mode='a', header=False, index=False)

    frame += 1

    # Match your dashboard's 50ms sampling refresh window
    time.sleep(0.05)
