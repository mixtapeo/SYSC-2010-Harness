# MCP4725 Signal Generator (Raspberry Pi 5)

A simple, configurable waveform generator for the **MCP4725 12-bit I2C DAC** using Adafruit's CircuitPython library (`adafruit-circuitpython-mcp4725`).

Students can use it either directly from the **command line** or **import it in Python** to generate and reconfigure signals on the fly.

---

## 1. Wiring (Raspberry Pi 5)

| MCP4725 Pin | Raspberry Pi 5 (I2C Bus 1 — default) | Raspberry Pi 5 (I2C Bus 2 — `dtoverlay=i2c2`) |
| --- | --- | --- |
| **VDD / VCC** | Pin 1 (`3.3V`) | Pin 1 (`3.3V`) |
| **GND** | Pin 6 (`GND`) | Pin 6 (`GND`) |
| **SDA** | Pin 3 (`GPIO 2`) | Pin 7 (`GPIO 4`) + pull-up resistor (~4.7k–5.1kΩ to 3.3V) |
| **SCL** | Pin 5 (`GPIO 3`) | Pin 29 (`GPIO 5`) + pull-up resistor (~4.7k–5.1kΩ to 3.3V) |
| **VOUT** | Analog output (to oscilloscope / ADC) | Analog output (to oscilloscope / ADC) |

Verify the DAC is detected (typically `0x62` on Adafruit boards or `0x60` on generic boards):

```bash
i2cdetect -y 1
# or for Bus 2:
i2cdetect -y 2
```

---

## 2. Installation

Inside your virtual environment on the Raspberry Pi 5:

```bash
pip install -r requirements.txt
```

This installs `adafruit-circuitpython-mcp4725` (and `adafruit-blinka`) plus `adafruit-extended-bus` for selecting any `/dev/i2c-*` bus.

*(Tip for higher frequencies)*: To increase the I2C bus clock from 100 kHz to 400 kHz, add to `/boot/firmware/config.txt` and reboot:

```ini
dtparam=i2c_arm=on,i2c_arm_baudrate=400000
```

---

## 3. Command-Line Usage

```bash
# Default 1 Hz full-scale (0V..3.3V) sine wave on I2C bus 1 (auto-detects 0x62 or 0x60)
python3 signal_generator.py

# 5 Hz sine wave, 1.0 V peak amplitude centered at 1.65 V (0.65V..2.65V)
python3 signal_generator.py --wave sine --freq 5 --amp 1.0 --offset 1.65

# 10 Hz square wave with 25% duty cycle
python3 signal_generator.py --wave square --freq 10 --duty 0.25

# 2 Hz triangle wave for 10 seconds on I2C Bus 2 at address 0x60
python3 signal_generator.py --wave triangle --freq 2 --duration 10 --bus 2 --address 0x60

# 4 Hz sawtooth wave
python3 signal_generator.py --wave sawtooth --freq 4

# Constant 2.0 V DC output (useful for calibrating an ADC)
python3 signal_generator.py --wave dc --offset 2.0

# Test any command without hardware connected
python3 signal_generator.py --dry-run --wave sine --freq 5 --duration 2
```

Run `python3 signal_generator.py --help` to see all options.

---

## 4. Using from Student Python Scripts

### One-liner (blocking)

```python
from signal_generator import generate_signal

# Output a 5 Hz sine wave for 10 seconds
generate_signal(wave="sine", frequency=5.0, amplitude=1.5, offset=1.65, duration=10.0)
```

### Live reconfiguration (non-blocking)

```python
import time
from signal_generator import SignalGenerator

with SignalGenerator(bus=1) as gen:
    gen.start(wave="sine", frequency=2.0, amplitude=1.65, offset=1.65)
    time.sleep(5)

    # Switch shape and frequency while running
    gen.configure(wave="square", frequency=10.0, duty=0.5)
    time.sleep(5)

    # Set a steady DC test voltage
    gen.configure(wave="dc", offset=2.5)
    time.sleep(3)
# Automatically stops and resets DAC output to 0V on exit
```

---

## 5. Practical Frequency Limits

Because the MCP4725 updates one sample per I2C transaction:

- At **100 kHz I2C** (default): ~1,000–2,500 samples/sec → smooth waveforms up to roughly **50–100 Hz**.
- At **400 kHz I2C**: ~3,000–6,000 samples/sec → smooth waveforms up to roughly **150–250 Hz**.

The generator tracks real wall-clock time (`time.perf_counter()`), so output frequency remains accurate regardless of I2C timing jitter.
