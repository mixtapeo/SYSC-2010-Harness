#!/usr/bin/env python3
"""Loopback test: send a waveform to the MCP4725 DAC, read it back on the ADS1x15 ADC,
and stream both signals to the live dashboard CSV so both plot on shared axes.

Wiring (Raspberry Pi 5, I2C Bus 2):
  - Pi Pin 7  (GPIO 4, SDA) -> ADC SDA + DAC SDA (+ 5.1k pull-up to 3.3V)
  - Pi Pin 29 (GPIO 5, SCL) -> ADC SCL + DAC SCL (+ 5.1k pull-up to 3.3V)
  - 3.3V / GND shared across Pi, ADC, and DAC
  - DAC VOUT -> ADC A0 (default channel 0)

Usage:
  python3 test_dac_adc_loopback.py
  python3 test_dac_adc_loopback.py --wave sine --freq 1 --amp 1.0 --offset 1.65 --bus 2
  python3 test_dac_adc_loopback.py --dry-run --duration 2
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import sys
import time
from typing import Any, Optional, Tuple

from signal_generator import (
    DEFAULT_VDD,
    SUPPORTED_WAVES,
    _open_i2c_bus,
    evaluate_waveform,
    voltage_to_raw,
)

DEFAULT_CSV_PATH = "/home/user/Desktop/shared_lab_data/ecg_live.csv"
CSV_COLUMNS = ("timestamp", "dac_voltage", "adc_voltage")
DEFAULT_DAC_ADDRESSES: Tuple[int, ...] = (0x62, 0x60)


def _open_hardware(
    bus: int,
    dac_addr: Optional[int],
    adc_addr: int,
    adc_channel: int,
    adc_model: str,
    adc_data_rate: int,
) -> Tuple[Any, int, Any]:
    """Open both MCP4725 DAC and ADS1x15 ADC on the same shared I2C bus."""
    try:
        import adafruit_mcp4725
    except ImportError as exc:
        raise RuntimeError(
            "adafruit-circuitpython-mcp4725 is not installed. "
            "Install with: pip install adafruit-circuitpython-mcp4725"
        ) from exc

    try:
        from adafruit_ads1x15.analog_in import AnalogIn
        if adc_model == "ads1015":
            import adafruit_ads1x15.ads1015 as ads_mod
            ads_cls = ads_mod.ADS1015
        else:
            import adafruit_ads1x15.ads1115 as ads_mod
            ads_cls = ads_mod.ADS1115
    except ImportError as exc:
        raise RuntimeError(
            "adafruit-circuitpython-ads1x15 is not installed. "
            "Install with: pip install adafruit-circuitpython-ads1x15"
        ) from exc

    i2c = _open_i2c_bus(bus)

    # 1. Initialize MCP4725 DAC
    dac = None
    found_dac_addr = None
    candidates = (dac_addr,) if dac_addr is not None else DEFAULT_DAC_ADDRESSES
    last_err: Optional[Exception] = None
    for addr in candidates:
        try:
            dac = adafruit_mcp4725.MCP4725(i2c, address=addr)
            found_dac_addr = addr
            break
        except (ValueError, OSError) as exc:
            last_err = exc

    if dac is None or found_dac_addr is None:
        tried = ", ".join(f"0x{a:02x}" for a in candidates)
        raise RuntimeError(
            f"Could not find MCP4725 DAC on /dev/i2c-{bus} at {tried}. "
            f"Verify with 'i2cdetect -y {bus}'."
        ) from last_err

    # 2. Initialize ADS1x15 ADC on the same I2C bus object
    try:
        ads = ads_cls(i2c, address=adc_addr)
        ads.gain = 1  # +/- 4.096V range (safe for 0..3.3V signals)
        if adc_data_rate:
            try:
                ads.data_rate = adc_data_rate
            except ValueError:
                pass
        try:
            # adafruit-circuitpython-ads1x15 v3+
            from adafruit_ads1x15.ads1x15 import Pin
            chan_pin = getattr(Pin, f"A{adc_channel}")
        except (ImportError, AttributeError):
            # adafruit-circuitpython-ads1x15 v2
            chan_pin = getattr(ads_mod, f"P{adc_channel}")
        adc_in = AnalogIn(ads, chan_pin)
    except Exception as exc:
        raise RuntimeError(
            f"Could not initialize {adc_model.upper()} ADC on /dev/i2c-{bus} at 0x{adc_addr:02x}: {exc}"
        ) from exc

    return dac, found_dac_addr, adc_in


def _parse_int_auto(value: str) -> int:
    try:
        return int(value, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid integer/hex value '{value}'.") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="MCP4725 DAC -> ADS1x15 ADC loopback test with live dashboard CSV output.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("-w", "--wave", choices=SUPPORTED_WAVES, default="sine", help="Waveform shape.")
    parser.add_argument("-f", "--freq", type=float, default=0.5, help="Waveform frequency in Hz.")
    parser.add_argument("-a", "--amp", type=float, default=1.0, help="Peak amplitude in Volts.")
    parser.add_argument("-o", "--offset", type=float, default=1.65, help="DC offset in Volts.")
    parser.add_argument("--duty", type=float, default=0.5, help="Duty cycle for square wave (0..1).")
    parser.add_argument("--vdd", type=float, default=DEFAULT_VDD, help="DAC supply voltage in Volts.")
    parser.add_argument("-d", "--duration", type=float, default=None, help="Run duration in seconds (omit for Ctrl+C).")
    parser.add_argument("-r", "--sample-rate", type=float, default=40.0, help="Target loop rate in Hz.")
    parser.add_argument("--bus", type=int, default=2, help="Linux I2C bus number.")
    parser.add_argument("--dac-addr", type=_parse_int_auto, default=None, help="MCP4725 address (auto: 0x62, 0x60).")
    parser.add_argument("--adc-addr", type=_parse_int_auto, default=0x48, help="ADS1x15 address.")
    parser.add_argument("--channel", type=int, choices=(0, 1, 2, 3), default=0, help="ADS1x15 analog input channel (A0..A3).")
    parser.add_argument("--adc", choices=("ads1115", "ads1015"), default="ads1115", help="ADS1x15 chip model.")
    parser.add_argument("--adc-rate", type=int, default=250, help="ADC internal SPS (e.g. 128, 250, 475, 860 for ADS1115).")
    parser.add_argument("--csv", dest="csv_path", default=DEFAULT_CSV_PATH, help="Output CSV path for live_ecg_dashboard.py.")
    parser.add_argument("--no-reset-csv", action="store_true", help="Append to existing CSV instead of resetting header.")
    parser.add_argument("--dry-run", action="store_true", help="Simulate DAC/ADC without I2C hardware.")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    if args.wave != "dc" and args.freq <= 0:
        print("Error: --freq must be > 0.", file=sys.stderr)
        return 1
    if args.sample_rate <= 0:
        print("Error: --sample-rate must be > 0.", file=sys.stderr)
        return 1

    dac = None
    adc_in = None
    if args.dry_run:
        target = "dry-run"
    else:
        try:
            dac, found_dac_addr, adc_in = _open_hardware(
                bus=args.bus,
                dac_addr=args.dac_addr,
                adc_addr=args.adc_addr,
                adc_channel=args.channel,
                adc_model=args.adc,
                adc_data_rate=args.adc_rate,
            )
            target = (
                f"/dev/i2c-{args.bus} | DAC @ 0x{found_dac_addr:02x} -> "
                f"{args.adc.upper()} @ 0x{args.adc_addr:02x} (A{args.channel})"
            )
        except RuntimeError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    csv_dir = os.path.dirname(os.path.abspath(args.csv_path))
    os.makedirs(csv_dir, exist_ok=True)
    mode = "a" if args.no_reset_csv and os.path.exists(args.csv_path) else "w"

    print(f"DAC -> ADC Loopback Test ({target})")
    print(f"  Wave: {args.wave} | Freq: {args.freq} Hz | Amp: {args.amp:.2f}V | Offset: {args.offset:.2f}V")
    print(f"  Rate: {args.sample_rate:.1f} Hz | CSV: {args.csv_path}")
    print("Press Ctrl+C to stop.\n")

    period = 1.0 / args.sample_rate
    start_time = time.perf_counter()
    next_tick = start_time
    samples = 0
    dac_min, dac_max = float("inf"), float("-inf")
    adc_min, adc_max = float("inf"), float("-inf")
    sq_err_sum = 0.0

    try:
        with open(args.csv_path, mode, newline="") as f:
            writer = csv.writer(f)
            if mode == "w":
                writer.writerow(CSV_COLUMNS)
                f.flush()

            while True:
                now = time.perf_counter()
                elapsed = now - start_time
                if args.duration is not None and elapsed >= args.duration:
                    break

                # 1. Compute and write DAC voltage
                if args.wave == "dc":
                    target_v = args.offset
                else:
                    phase = (args.freq * elapsed) % 1.0
                    target_v = args.offset + args.amp * evaluate_waveform(
                        args.wave, phase, duty=args.duty
                    )
                raw = voltage_to_raw(target_v, args.vdd)
                actual_dac_v = (raw / 4095.0) * args.vdd

                if args.dry_run:
                    # Simulate slight gain/noise difference so both curves are visible
                    measured_v = actual_dac_v + 0.02 * math.sin(2.0 * math.pi * 7.0 * elapsed)
                else:
                    dac.raw_value = raw
                    measured_v = float(adc_in.voltage)

                # 2. Log both signals for live_ecg_dashboard.py (shared axes)
                writer.writerow([f"{time.time():.6f}", f"{actual_dac_v:.5f}", f"{measured_v:.5f}"])
                f.flush()

                samples += 1
                dac_min, dac_max = min(dac_min, actual_dac_v), max(dac_max, actual_dac_v)
                adc_min, adc_max = min(adc_min, measured_v), max(adc_max, measured_v)
                diff = measured_v - actual_dac_v
                sq_err_sum += diff * diff

                if samples % max(1, int(args.sample_rate)) == 0:
                    print(
                        f"  t={elapsed:6.2f}s | DAC={actual_dac_v:.3f}V | "
                        f"ADC={measured_v:.3f}V | err={diff:+.3f}V"
                    )

                next_tick += period
                sleep_s = next_tick - time.perf_counter()
                if sleep_s > 0:
                    time.sleep(sleep_s)
                else:
                    next_tick = time.perf_counter()
    except KeyboardInterrupt:
        pass
    finally:
        if dac is not None:
            try:
                dac.raw_value = 0
            except Exception:
                pass

    total_time = max(1e-9, time.perf_counter() - start_time)
    print(f"\nStopped after {total_time:.2f}s ({samples} samples, ~{samples / total_time:.1f} Hz).")
    if samples > 0:
        rms_err = math.sqrt(sq_err_sum / samples)
        print(f"  DAC range: {dac_min:.3f}V .. {dac_max:.3f}V")
        print(f"  ADC range: {adc_min:.3f}V .. {adc_max:.3f}V")
        print(f"  RMS error: {rms_err:.4f}V")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
